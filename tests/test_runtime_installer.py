import zipfile

import pytest

from susu_model_center.runtime_installer import _safe_extract


def test_safe_extract_unpacks_runtime_files(tmp_path):
    archive = tmp_path / "runtime.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("bin/llama-server.exe", b"test-binary")
        bundle.writestr("bin/runtime.dll", b"test-dll")

    target = tmp_path / "out"
    target.mkdir()
    _safe_extract(archive, target)

    assert (target / "bin" / "llama-server.exe").read_bytes() == b"test-binary"
    assert (target / "bin" / "runtime.dll").read_bytes() == b"test-dll"


def test_safe_extract_rejects_path_traversal(tmp_path):
    archive = tmp_path / "malicious.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("../outside.txt", b"not allowed")

    target = tmp_path / "out"
    target.mkdir()
    with pytest.raises(ValueError):
        _safe_extract(archive, target)

    assert not (tmp_path / "outside.txt").exists()



def test_safe_extract_rejects_windows_style_traversal(tmp_path):
    archive = tmp_path / "windows-malicious.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr(r"..\\outside.txt", b"not allowed")
        bundle.writestr("C:/outside.txt", b"not allowed")

    target = tmp_path / "out"
    target.mkdir()
    with pytest.raises(ValueError):
        _safe_extract(archive, target)

    assert not (tmp_path / "outside.txt").exists()
