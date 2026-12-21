from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import psutil


@dataclass
class DriveInfo:
    name: str
    path: str
    free_bytes: int
    total_bytes: int
    writable: bool


@dataclass(frozen=True)
class ModelFit:
    install_allowed: bool
    runtime_recommended: bool
    level: str
    estimated_runtime_bytes: int
    available_memory_bytes: int
    available_disk_bytes: int
    reasons: tuple[str, ...]


def format_bytes(value: int) -> str:
    size = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def evaluate_model_fit(
    cpu_cores: int,
    total_memory_bytes: int,
    available_memory_bytes: int,
    model_size_bytes: int,
    available_disk_bytes: int,
) -> ModelFit:
    """Conservative preflight: separate model-file storage from inference memory."""
    gib = 1024**3
    # Reserve memory for Windows, background services, context/KV cache and runtime.
    runtime_estimate = int(model_size_bytes * 1.25) + int(0.5 * gib)
    usable_memory = min(available_memory_bytes, int(total_memory_bytes * 0.65))
    disk_required = int(model_size_bytes * 1.20) + 2 * gib
    reasons: list[str] = []

    if available_disk_bytes < disk_required:
        reasons.append(
            f"Insufficient disk space: need about {format_bytes(disk_required)}, "
            f"have {format_bytes(available_disk_bytes)}."
        )
    if cpu_cores < 2:
        reasons.append("At least 2 CPU cores are recommended for local inference.")
    if runtime_estimate > usable_memory:
        reasons.append(
            f"Estimated runtime memory is {format_bytes(runtime_estimate)}, "
            f"but the conservative usable-memory budget is {format_bytes(usable_memory)}."
        )

    install_allowed = available_disk_bytes >= disk_required
    runtime_recommended = install_allowed and cpu_cores >= 2 and runtime_estimate <= usable_memory
    if runtime_recommended:
        level = "compatible"
    elif install_allowed:
        level = "download_only"
    else:
        level = "blocked"

    return ModelFit(
        install_allowed=install_allowed,
        runtime_recommended=runtime_recommended,
        level=level,
        estimated_runtime_bytes=runtime_estimate,
        available_memory_bytes=usable_memory,
        available_disk_bytes=available_disk_bytes,
        reasons=tuple(reasons),
    )


def detect_gpu() -> str:
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=3, check=False,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip().replace("\n", "; ")
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "NVIDIA GPU not detected (AMD/Intel detection not yet implemented)"


def list_drives() -> list[DriveInfo]:
    candidates: list[Path] = []
    if os.name == "nt":
        for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            path = Path(f"{letter}:/")
            if path.exists():
                candidates.append(path)
    else:
        candidates = [Path.home(), Path("/mnt")]
    drives: list[DriveInfo] = []
    for path in candidates:
        try:
            usage = shutil.disk_usage(path)
            drives.append(DriveInfo(
                name=f"{path.drive or path.name} ({format_bytes(usage.free)} free)",
                path=str(path),
                free_bytes=usage.free,
                total_bytes=usage.total,
                writable=os.access(path, os.W_OK),
            ))
        except OSError:
            continue
    return drives


def system_summary() -> str:
    memory = psutil.virtual_memory()
    return (
        f"CPU: {psutil.cpu_count(logical=False) or psutil.cpu_count()} cores | "
        f"RAM: {format_bytes(memory.total)} | "
        f"Available RAM: {format_bytes(memory.available)} | "
        f"GPU: {detect_gpu()}"
    )
