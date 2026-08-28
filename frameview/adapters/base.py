"""Shared helpers for adapters."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def read_text(path: Path, max_bytes: int = 2_000_000) -> str:
    data = path.read_bytes()[:max_bytes]
    return data.decode("utf-8", errors="replace")


def truncate(text: str, limit: int = 500) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


ATTACK_ID_RE = re.compile(r"\bT\d{4}(?:\.\d{3})?\b")
CAPEC_ID_RE = re.compile(r"\bCAPEC-(?:\d+)\b", re.IGNORECASE)
CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,}\b", re.IGNORECASE)
CWE_RE = re.compile(r"\bCWE-\d+\b", re.IGNORECASE)
WSTG_ID_RE = re.compile(r"\bWSTG-[A-Z]+-\d{2}\b")
ASVS_ID_RE = re.compile(r"\bV\d+(?:\.\d+)+\b")


def attack_frame_id(tech_id: str) -> str:
    return f"attack:{tech_id.upper() if tech_id.startswith('TA') else tech_id}"


def normalize_attack_id(value: str) -> str | None:
    m = ATTACK_ID_RE.search(value or "")
    return m.group(0) if m else None
