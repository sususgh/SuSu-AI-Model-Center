import json

import pytest

from susu_model_center.installed import (
    MANIFEST_NAME,
    list_installed_models,
    uninstall_model,
    write_model_manifest,
)


def test_manifest_registers_downloaded_model(tmp_path):
    model_dir = tmp_path / "org--model"
    model_dir.mkdir()
    write_model_manifest(model_dir, "org/model")

    models = list_installed_models(tmp_path)

    assert len(models) == 1
    assert models[0].model_id == "org/model"
    assert models[0].path == model_dir


def test_invalid_manifest_is_ignored(tmp_path):
    model_dir = tmp_path / "broken"
    model_dir.mkdir()
    (model_dir / MANIFEST_NAME).write_text("{invalid", encoding="utf-8")

    assert list_installed_models(tmp_path) == []


def test_uninstall_removes_only_registered_model(tmp_path):
    model_dir = tmp_path / "org--model"
    model_dir.mkdir()
    write_model_manifest(model_dir, "org/model")
    (model_dir / "weights.bin").write_bytes(b"weights")

    uninstall_model(tmp_path, model_dir)

    assert not model_dir.exists()


def test_uninstall_refuses_unregistered_or_outside_paths(tmp_path):
    outside = tmp_path.parent / "outside-model"
    outside.mkdir(exist_ok=True)
    with pytest.raises(ValueError):
        uninstall_model(tmp_path, outside)

    unregistered = tmp_path / "not-registered"
    unregistered.mkdir()
    with pytest.raises(ValueError):
        uninstall_model(tmp_path, unregistered)
