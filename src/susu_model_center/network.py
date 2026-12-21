from __future__ import annotations

import hashlib
import json
import os
import socket
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


@dataclass(frozen=True)
class NetworkSettings:
    proxy_url: str = ""
    connect_timeout: float = 10.0
    read_timeout: float = 60.0
    retries: int = 3
    backoff_factor: float = 0.8
    verify_tls: bool = True

    def validate(self) -> None:
        if not self.verify_tls:
            raise ValueError("TLS certificate verification cannot be disabled.")
        if self.retries < 0 or self.retries > 10:
            raise ValueError("Retries must be between 0 and 10.")
        if self.connect_timeout <= 0 or self.read_timeout <= 0:
            raise ValueError("Network timeouts must be positive.")
        if self.proxy_url:
            parsed = urlparse(self.proxy_url)
            if parsed.scheme not in ("http", "https", "socks5", "socks5h") or not parsed.hostname:
                raise ValueError("Proxy must be a valid HTTP(S) or SOCKS5 URL.")

    def to_json(self) -> dict:
        return asdict(self)


def create_session(settings: NetworkSettings | None = None) -> requests.Session:
    cfg = settings or NetworkSettings()
    cfg.validate()
    session = requests.Session()
    retry = Retry(
        total=cfg.retries,
        connect=cfg.retries,
        read=cfg.retries,
        status=cfg.retries,
        backoff_factor=cfg.backoff_factor,
        status_forcelist=(408, 429, 500, 502, 503, 504),
        allowed_methods=frozenset(("GET", "HEAD")),
        respect_retry_after_header=True,
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    if cfg.proxy_url:
        session.proxies.update({"http": cfg.proxy_url, "https": cfg.proxy_url})
    session.verify = True
    session.headers.update({"User-Agent": "SuSu-AI-Model-Center/0.1"})
    return session


def diagnose_endpoint(url: str, settings: NetworkSettings | None = None) -> dict:
    cfg = settings or NetworkSettings()
    cfg.validate()
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Diagnostics currently require a valid HTTPS URL.")
    result = {"host": parsed.hostname, "dns": None, "tls_https": None, "http_status": None,
              "elapsed_seconds": None, "error": None}
    try:
        started = time.monotonic()
        addresses = sorted({item[4][0] for item in socket.getaddrinfo(
            parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM
        )})
        result["dns"] = {"ok": True, "addresses": addresses}
    except socket.gaierror as exc:
        result["dns"] = {"ok": False, "error": str(exc)}
        result["error"] = "DNS resolution failed."
        return result

    try:
        session = create_session(cfg)
        response = session.get(url, timeout=(cfg.connect_timeout, cfg.read_timeout),
                               allow_redirects=True, stream=True)
        result["tls_https"] = {"ok": True, "verified": True, "final_url": response.url}
        result["http_status"] = response.status_code
        result["elapsed_seconds"] = round(time.monotonic() - started, 3)
        response.close()
    except requests.exceptions.SSLError as exc:
        result["tls_https"] = {"ok": False, "verified": True, "error": str(exc)}
        result["error"] = "TLS certificate or handshake validation failed."
    except requests.exceptions.ProxyError as exc:
        result["error"] = f"Configured proxy connection failed: {exc}"
    except requests.exceptions.ConnectTimeout:
        result["error"] = "Connection timed out."
    except requests.exceptions.ConnectionError as exc:
        result["error"] = f"Connection failed: {exc}"
    except requests.exceptions.RequestException as exc:
        result["error"] = f"HTTP request failed: {exc}"
    return result


def resumable_download(
    url: str,
    destination: Path,
    settings: NetworkSettings | None = None,
    expected_sha256: str | None = None,
    progress=None,
) -> Path:
    """Resume a single HTTPS artifact only when server range and validator metadata agree."""
    cfg = settings or NetworkSettings()
    cfg.validate()
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Downloads require HTTPS.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    metadata = destination.with_name(destination.name + ".part.json")
    session = create_session(cfg)

    saved = {}
    if partial.exists() and metadata.exists():
        try:
            saved = json.loads(metadata.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
    else:
        partial.unlink(missing_ok=True)

    offset = partial.stat().st_size if partial.exists() else 0
    headers = {}
    if offset and saved.get("url") == url and (saved.get("etag") or saved.get("last_modified")):
        headers["Range"] = f"bytes={offset}-"
        headers["If-Range"] = saved.get("etag") or saved.get("last_modified")
    elif offset:
        partial.unlink(missing_ok=True)
        offset = 0

    response = session.get(url, headers=headers, stream=True,
                           timeout=(cfg.connect_timeout, cfg.read_timeout), allow_redirects=True)
    response.raise_for_status()
    resumed = offset > 0 and response.status_code == 206 and response.headers.get("Content-Range", "").startswith(f"bytes {offset}-")
    if offset and not resumed:
        response.close()
        partial.unlink(missing_ok=True)
        offset = 0
        response = session.get(url, stream=True, timeout=(cfg.connect_timeout, cfg.read_timeout),
                               allow_redirects=True)
        response.raise_for_status()
    if response.status_code not in (200, 206):
        response.close()
        raise requests.HTTPError(f"Unexpected download status: {response.status_code}")

    etag = response.headers.get("ETag")
    last_modified = response.headers.get("Last-Modified")
    metadata.write_text(json.dumps({"url": url, "etag": etag, "last_modified": last_modified}),
                        encoding="utf-8")
    mode = "ab" if resumed else "wb"
    digest = hashlib.sha256()
    if resumed:
        with partial.open("rb") as existing:
            for block in iter(lambda: existing.read(1024 * 1024), b""):
                digest.update(block)
    try:
        with partial.open(mode) as output:
            for block in response.iter_content(chunk_size=1024 * 1024):
                if block:
                    output.write(block)
                    digest.update(block)
                    if progress:
                        progress(partial.stat().st_size)
    finally:
        response.close()

    actual = digest.hexdigest()
    if expected_sha256 and actual.lower() != expected_sha256.lower():
        raise ValueError(f"SHA-256 mismatch: expected {expected_sha256}, got {actual}")
    partial.replace(destination)
    metadata.unlink(missing_ok=True)
    return destination



def save_settings(path: Path, settings: NetworkSettings) -> None:
    settings.validate()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(settings.to_json(), indent=2), encoding="utf-8")
    temporary.replace(path)


def load_settings(path: Path) -> NetworkSettings:
    if not path.is_file():
        return NetworkSettings()
    try:
        values = json.loads(path.read_text(encoding="utf-8"))
        allowed = {"proxy_url", "connect_timeout", "read_timeout", "retries", "backoff_factor", "verify_tls"}
        settings = NetworkSettings(**{key: value for key, value in values.items() if key in allowed})
        settings.validate()
        return settings
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return NetworkSettings()
