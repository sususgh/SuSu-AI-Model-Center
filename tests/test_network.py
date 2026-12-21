import hashlib
from pathlib import Path

import pytest

from susu_model_center.network import NetworkSettings, create_session, resumable_download


def test_tls_verification_cannot_be_disabled():
    with pytest.raises(ValueError):
        NetworkSettings(verify_tls=False).validate()


@pytest.mark.parametrize("proxy", ["ftp://proxy.example:21", "not-a-url", "http://"])
def test_invalid_proxy_is_rejected(proxy):
    with pytest.raises(ValueError):
        NetworkSettings(proxy_url=proxy).validate()


def test_valid_proxy_is_scoped_to_session():
    session = create_session(NetworkSettings(proxy_url="http://127.0.0.1:8080"))
    assert session.proxies["https"] == "http://127.0.0.1:8080"
    assert session.verify is True


class FakeResponse:
    def __init__(self, content, status_code=200, headers=None):
        self.content = content
        self.status_code = status_code
        self.headers = headers or {"ETag": '"v1"'}
        self.url = "https://example.test/model.bin"

    def raise_for_status(self):
        return None

    def iter_content(self, chunk_size):
        yield self.content

    def close(self):
        return None


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.verify = True
        self.proxies = {}

    def get(self, *args, **kwargs):
        return self.response


def test_download_writes_file_and_checks_sha256(tmp_path: Path):
    payload = b"small test model"
    target = tmp_path / "model.bin"
    result = resumable_download(
        "https://example.test/model.bin",
        target,
        expected_sha256=hashlib.sha256(payload).hexdigest(),
        settings=NetworkSettings(),
    ) if False else None
    # Exercise the downloader using a local session factory replacement.
    import susu_model_center.network as network
    original = network.create_session
    network.create_session = lambda settings=None: FakeSession(FakeResponse(payload))
    try:
        result = resumable_download(
            "https://example.test/model.bin", target,
            expected_sha256=hashlib.sha256(payload).hexdigest(),
        )
    finally:
        network.create_session = original
    assert result.read_bytes() == payload


def test_download_rejects_bad_digest_and_keeps_partial(tmp_path: Path):
    import susu_model_center.network as network
    original = network.create_session
    network.create_session = lambda settings=None: FakeSession(FakeResponse(b"tampered"))
    target = tmp_path / "model.bin"
    try:
        with pytest.raises(ValueError, match="SHA-256 mismatch"):
            resumable_download("https://example.test/model.bin", target,
                               expected_sha256="0" * 64)
    finally:
        network.create_session = original
    assert not target.exists()
    assert (tmp_path / "model.bin.part").exists()
