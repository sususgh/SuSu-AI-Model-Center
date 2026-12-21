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


def format_bytes(value: int) -> str:
    size = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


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
        f"GPU: {detect_gpu()}"
    )
