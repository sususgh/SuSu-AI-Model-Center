from __future__ import annotations

from dataclasses import dataclass

import requests

from .config import DEFAULT_MODEL_ID

HF_API = "https://huggingface.co/api/models"


@dataclass
class ModelEntry:
    model_id: str
    downloads: int = 0
    likes: int = 0
    pipeline_tag: str = ""
    gated: bool = False


def search_models(query: str, limit: int = 30) -> list[ModelEntry]:
    params = {"search": query.strip(), "limit": min(max(limit, 1), 100), "sort": "downloads", "direction": -1}
    response = requests.get(HF_API, params=params, timeout=20)
    response.raise_for_status()
    entries: list[ModelEntry] = []
    for item in response.json():
        entries.append(ModelEntry(
            model_id=item.get("id", ""),
            downloads=int(item.get("downloads") or 0),
            likes=int(item.get("likes") or 0),
            pipeline_tag=item.get("pipeline_tag") or "",
            gated=bool(item.get("gated", False)),
        ))
    return entries


def default_model() -> ModelEntry:
    return ModelEntry(model_id=DEFAULT_MODEL_ID)
