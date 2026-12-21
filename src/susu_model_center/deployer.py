from __future__ import annotations

from pathlib import Path
import os
from typing import Callable

from huggingface_hub import HfApi, snapshot_download
import psutil

from .hardware import evaluate_model_fit

from .installed import write_model_manifest


ProgressCallback = Callable[[str], None]
SAFETY_MARGIN_BYTES = 2 * 1024**3


def estimate_model_size(model_id: str, token: str | None = None) -> int | None:
    """Return the sum of known artifact sizes, or None if upstream metadata is incomplete."""
    info = HfApi(token=token or None).model_info(
        repo_id=model_id, files_metadata=True
    )
    total = 0
    known = False
    for sibling in info.siblings or []:
        size = getattr(sibling, "size", None)
        lfs = getattr(sibling, "lfs", None)
        if size is None and lfs is not None:
            size = getattr(lfs, "size", None)
        if isinstance(size, int) and size > 0:
            total += size
            known = True
    return total if known else None


def deploy_model(
    model_id: str,
    destination_root: Path,
    token: str | None = None,
    progress: ProgressCallback | None = None,
    proxy_url: str = "",
) -> Path:
    """Download a model snapshot into the selected drive with HF resume support."""
    if not model_id or "/" not in model_id:
        raise ValueError("Enter a valid model repository ID, for example organization/model.")
    destination_root.mkdir(parents=True, exist_ok=True)

    if progress:
        progress(f"Checking repository metadata and available disk space for {model_id}...")
    required = estimate_model_size(model_id, token)
    if required is not None:
        # Keep a 20% safety margin for metadata, temporary files, and filesystem overhead.
        required_with_margin = int(required * 1.20) + SAFETY_MARGIN_BYTES
        free = __import__("shutil").disk_usage(destination_root).free
        memory = psutil.virtual_memory()
        fit = evaluate_model_fit(
            cpu_cores=__import__("psutil").cpu_count(logical=False) or psutil.cpu_count() or 1,
            total_memory_bytes=memory.total,
            available_memory_bytes=memory.available,
            model_size_bytes=required,
            available_disk_bytes=free,
        )
        if not fit.install_allowed:
            raise OSError(
                f"Insufficient disk space. Estimated requirement including safety margin: "
                f"{required_with_margin / 1024**3:.1f} GB; available: {free / 1024**3:.1f} GB."
            )
        if not fit.runtime_recommended:
            details = " ".join(fit.reasons)
            raise OSError(
                "Hardware preflight blocked this deployment because this PC is not "
                "expected to run the selected model safely. " + details +
                " Choose a smaller/quantized model or upgrade the required hardware."
            )
        if progress:
            progress(
                f"Hardware check passed: model files about {required / 1024**3:.1f} GB; "
                f"estimated runtime memory {fit.estimated_runtime_bytes / 1024**3:.1f} GB; "
                f"available disk {free / 1024**3:.1f} GB."
            )
    else:
        raise OSError(
            "Deployment blocked: the model host did not provide complete artifact sizes, "
            "so disk and memory requirements cannot be checked safely. Choose a model "
            "with verifiable file metadata or inspect its requirements before retrying."
        )

    target = destination_root / model_id.replace("/", "--")
    target.mkdir(parents=True, exist_ok=True)
    if progress:
        progress(f"Downloading {model_id}. Large models may take a long time.")
    proxy_keys = ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy")
    previous_proxy = {key: os.environ.get(key) for key in proxy_keys}
    try:
        if proxy_url:
            for key in proxy_keys:
                os.environ[key] = proxy_url
        snapshot_download(
            repo_id=model_id,
            local_dir=str(target),
            token=token or None,
        )
    finally:
        for key, value in previous_proxy.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    write_model_manifest(target, model_id)
    if progress:
        progress(f"Download completed and registered: {target}")
    return target
