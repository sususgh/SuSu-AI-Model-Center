from __future__ import annotations

from pathlib import Path
from typing import Callable

from huggingface_hub import snapshot_download


ProgressCallback = Callable[[str], None]


def deploy_model(
    model_id: str,
    destination_root: Path,
    token: str | None = None,
    progress: ProgressCallback | None = None,
) -> Path:
    """Download a model snapshot into the selected drive using HF's cache/resume support."""
    if not model_id or "/" not in model_id:
        raise ValueError("Enter a valid model repository ID, for example organization/model.")
    destination_root.mkdir(parents=True, exist_ok=True)
    target = destination_root / model_id.replace("/", "--")
    target.mkdir(parents=True, exist_ok=True)
    if progress:
        progress(f"Downloading {model_id}. Large models may take a long time.")
    snapshot_download(
        repo_id=model_id,
        local_dir=str(target),
        token=token or None,
        resume_download=True,
    )
    if progress:
        progress(f"Download completed: {target}")
    return target
