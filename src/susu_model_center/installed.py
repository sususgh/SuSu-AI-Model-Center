from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

MANIFEST_NAME = ".susu-model.json"


@dataclass(frozen=True)
class InstalledModel:
    model_id: str
    path: Path
    downloaded_at: str


def write_model_manifest(model_dir: Path, model_id: str) -> None:
    manifest = {
        "schema_version": 1,
        "model_id": model_id,
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
    }
    (model_dir / MANIFEST_NAME).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def list_installed_models(model_root: Path) -> list[InstalledModel]:
    if not model_root.exists():
        return []
    models: list[InstalledModel] = []
    for child in model_root.iterdir():
        if not child.is_dir():
            continue
        manifest_path = child / MANIFEST_NAME
        if not manifest_path.is_file():
            continue
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            model_id = data.get("model_id")
            if not isinstance(model_id, str) or "/" not in model_id:
                continue
            models.append(
                InstalledModel(
                    model_id=model_id,
                    path=child,
                    downloaded_at=str(data.get("downloaded_at", "unknown")),
                )
            )
        except (OSError, json.JSONDecodeError):
            continue
    return sorted(models, key=lambda item: item.model_id.casefold())


def uninstall_model(model_root: Path, model_dir: Path) -> None:
    root = model_root.resolve()
    target = model_dir.resolve()
    if target == root or target.parent != root:
        raise ValueError("Refusing to remove a path outside the model storage directory.")
    if not (target / MANIFEST_NAME).is_file():
        raise ValueError("The selected directory is not a registered SuSu AI model.")
    shutil.rmtree(target)
