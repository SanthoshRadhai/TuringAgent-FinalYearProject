"""Framework adapters: convert upstream data into FrameDocs."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from frameview.models import FrameDoc

from frameview.adapters.attack import ingest_attack
from frameview.adapters.atomic import ingest_atomic
from frameview.adapters.asvs import ingest_asvs
from frameview.adapters.capec import ingest_capec
from frameview.adapters.metasploit import ingest_metasploit
from frameview.adapters.nuclei import ingest_nuclei
from frameview.adapters.wstg import ingest_wstg

AdapterFn = Callable[[Path], Iterable[FrameDoc]]

ADAPTERS: dict[str, AdapterFn] = {
    "attack": ingest_attack,
    "capec": ingest_capec,
    "atomic": ingest_atomic,
    "nuclei": ingest_nuclei,
    "wstg": ingest_wstg,
    "asvs": ingest_asvs,
    "metasploit": ingest_metasploit,
}

__all__ = ["ADAPTERS", "AdapterFn"]
