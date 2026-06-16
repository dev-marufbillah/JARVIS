from __future__ import annotations

import re
from pathlib import Path


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def strip_prefix(text: str, prefix: str) -> str:
    text = normalize(text)
    prefix = normalize(prefix)
    if text.startswith(prefix):
        return text[len(prefix) :].strip(" ,.")
    return text


def clean_recognized_text(text: str, replacements: dict[str, str] | None = None) -> str:
    cleaned = normalize(text)
    replacements = replacements or {}
    for wrong, right in replacements.items():
        cleaned = re.sub(rf"\b{re.escape(wrong.lower())}\b", right.lower(), cleaned)
    return normalize(cleaned)


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def friendly_path(path: Path) -> str:
    try:
        return str(path.expanduser().resolve())
    except OSError:
        return str(path)
