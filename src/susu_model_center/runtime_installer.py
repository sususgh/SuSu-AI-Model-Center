from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

import requests

RELEASE_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases/latest"
USER_AGENT = "SuSu-AI-Model-Center/0.1"
CHUNK_SIZE = 1024 * 1024


def _safe_extract(zip_path: Path, destination: Path) -> None:
    root = destination.resolve()
    with zipfile.ZipFile(zip_path) as archive:
        for member in archive.infolist():
            normalized = PurePosixPath(member.filename)
            if normalized.is_absolute() or ".." in normalized.parts or "\\" in member.filename:
                raise ValueError(f"Unsafe path in runtime archive: {member.filename}")
            if normalized.parts and ":" in normalized.parts[0]:
                raise ValueError(f"Drive-qualified path in runtime archive: {member.filename}")
            target = (destination / Path(*normalized.parts)).resolve()
            if target != root and root not in target.parents:
                raise ValueError(f"Runtime archive path escapes destination: {member.filename}")
        archive.extractall(destination)


def install_llama_cpp_cpu(
    runtime_root: Path,
    progress=None,
    session: requests.Session | None = None,
) -> Path:
    """Install the official latest Windows x64 CPU release into a user-selected drive."""
    if os.name != "nt":
        raise OSError("Automatic llama.cpp binary installation currently supports Windows only.")
    if __import__("platform").machine().lower() not in ("amd64", "x86_64"):
        raise OSError("The CPU runtime installer currently supports Windows x64 only.")

    http = session or requests.Session()
    headers = {"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"}
    if progress:
        progress("Checking the latest official llama.cpp Windows release...")
    response = http.get(RELEASE_API, headers=headers, timeout=(15, 45))
    response.raise_for_status()
    release = response.json()
    tag = release.get("tag_name")
    assets = release.get("assets", [])
    candidates = [
        item for item in assets
        if item.get("name", "").lower().endswith("-bin-win-cpu-x64.zip")
    ]
    if not candidates:
        raise RuntimeError(
            f"Release {tag or 'unknown'} has no Windows x64 CPU ZIP asset. "
            "No unverified alternative build was selected."
        )
    asset = candidates[0]
    download_url = asset.get("browser_download_url")
    if not download_url or not download_url.startswith(
        "https://github.com/ggml-org/llama.cpp/releases/download/"
    ):
        raise RuntimeError("The official release asset URL failed validation.")

    runtime_root.mkdir(parents=True, exist_ok=True)
    target = runtime_root / "llama.cpp" / str(tag)
    executable = target / "llama-server.exe"
    if executable.is_file():
        if progress:
            progress(f"llama.cpp runtime already installed: {executable}")
        return executable

    with tempfile.TemporaryDirectory(prefix="susu-llama-") as temp_dir:
        archive_path = Path(temp_dir) / asset["name"]
        digest = hashlib.sha256()
        if progress:
            size = asset.get("size", 0)
            progress(f"Downloading official CPU runtime ({size / 1024**2:.1f} MB)...")
        with http.get(download_url, headers={"User-Agent": USER_AGENT}, stream=True, timeout=(20, 120)) as download:
            download.raise_for_status()
            with archive_path.open("wb") as output:
                for chunk in download.iter_content(chunk_size=CHUNK_SIZE):
                    if chunk:
                        output.write(chunk)
                        digest.update(chunk)

        expected = asset.get("digest")
        actual = "sha256:" + digest.hexdigest()
        if expected and expected.lower() != actual.lower():
            raise RuntimeError(
                f"Runtime archive checksum mismatch. Expected {expected}, received {actual}."
            )
        if progress:
            progress(
                "Archive SHA-256 verified against GitHub release metadata."
                if expected else
                f"Archive downloaded over HTTPS; SHA-256 recorded locally ({actual}). "
                "GitHub did not publish an asset digest for this release."
            )

        staging = Path(temp_dir) / "extracted"
        staging.mkdir()
        _safe_extract(archive_path, staging)
        binaries = list(staging.rglob("llama-server.exe"))
        if len(binaries) != 1:
            raise RuntimeError("The release archive did not contain exactly one llama-server.exe.")

        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(binaries[0].parent, target)
        installed_exe = target / "llama-server.exe"
        if not installed_exe.is_file():
            raise RuntimeError("Runtime installation verification failed: executable is missing.")

        manifest = {
            "provider": "ggml-org/llama.cpp",
            "release_tag": tag,
            "asset": asset["name"],
            "sha256": digest.hexdigest(),
            "github_digest_verified": bool(expected),
            "installed_at_utc": __import__("datetime").datetime.now(
                __import__("datetime").timezone.utc
            ).isoformat(),
        }
        (target / "susu-runtime.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )
        if progress:
            progress(f"Runtime installed and verified: {installed_exe}")
        return installed_exe
