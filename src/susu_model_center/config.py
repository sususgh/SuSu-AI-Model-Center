from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "SuSuAI"
DEFAULT_MODEL_ID = "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B"
DEFAULT_MODEL_ROOT_NAME = "SuSuAI/Models"


def default_model_root() -> Path:
    """Prefer D: on Windows; otherwise use a writable user data directory."""
    if os.name == "nt":
        for drive in ("D:", "E:", "C:"):
            root = Path(f"{drive}/")
            if root.exists() and os.access(root, os.W_OK):
                candidate = root / DEFAULT_MODEL_ROOT_NAME
                try:
                    candidate.mkdir(parents=True, exist_ok=True)
                    return candidate
                except OSError:
                    continue
    base = Path.home() / "AppData" / "Local" / APP_NAME / "Models"
    base.mkdir(parents=True, exist_ok=True)
    return base


def app_data_dir() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / APP_NAME
    else:
        base = Path.home() / ".local" / "share" / APP_NAME
    base.mkdir(parents=True, exist_ok=True)
    return base
