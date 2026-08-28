"""Metasploit Framework module metadata adapter."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

from frameview.adapters.base import CVE_RE, truncate
from frameview.models import FrameDoc, FrameLink

# Match Name / Description / Rank style metadata in module Ruby files
NAME_RE = re.compile(
    r"""['"]Name['"]\s*=>\s*['"](.+?)['"]""",
    re.DOTALL,
)
DESC_RE = re.compile(
    r"""['"]Description['"]\s*=>\s*%q?\{(.+?)\}""",
    re.DOTALL,
)
DESC_RE2 = re.compile(
    r"""['"]Description['"]\s*=>\s*['"](.+?)['"]""",
    re.DOTALL,
)
RANK_RE = re.compile(r"""['"]Rank['"]\s*=>\s*(\w+)\s*,?""")
REF_CVE_RE = re.compile(r"""['"]CVE['"]\s*,\s*['"](\d{4})['"]\s*,\s*['"](\d+)['"]""")


def _module_type(rel: str) -> str:
    parts = Path(rel).parts
    if "exploits" in parts:
        return "exploit"
    if "auxiliary" in parts:
        return "auxiliary"
    if "post" in parts:
        return "post"
    if "payloads" in parts:
        return "payload"
    if "encoders" in parts:
        return "encoder"
    if "nops" in parts:
        return "nop"
    return "module"


def ingest_metasploit(root: Path) -> Iterable[FrameDoc]:
    modules_dir = root / "modules"
    if not modules_dir.is_dir():
        modules_dir = root

    for path in sorted(modules_dir.rglob("*.rb")):
        # Skip specs / examples
        if "spec" in path.parts or path.name.endswith("_spec.rb"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        if "MetasploitModule" not in text and "Msf::" not in text:
            continue

        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            rel = str(path)

        name_m = NAME_RE.search(text)
        name = name_m.group(1).strip() if name_m else path.stem.replace("_", " ")
        desc = ""
        dm = DESC_RE.search(text) or DESC_RE2.search(text)
        if dm:
            desc = " ".join(dm.group(1).split())

        rank_m = RANK_RE.search(text)
        rank = rank_m.group(1) if rank_m else ""
        mtype = _module_type(rel)
        tags = [mtype]
        if rank:
            tags.append(f"rank:{rank}")

        refs: list[str] = []
        links: list[FrameLink] = []
        for cve_m in REF_CVE_RE.finditer(text):
            cve = f"CVE-{cve_m.group(1)}-{cve_m.group(2)}"
            refs.append(cve)
            links.append(FrameLink(target_id=f"cve:{cve}", rel="exploits"))
            tags.append(cve)
        for cve in set(CVE_RE.findall(text)):
            cve_u = cve.upper()
            if cve_u not in refs:
                refs.append(cve_u)
                links.append(FrameLink(target_id=f"cve:{cve_u}", rel="exploits"))
                tags.append(cve_u)

        # Stable id from module path without modules/ prefix and .rb
        mod_id = rel
        if mod_id.startswith("modules/"):
            mod_id = mod_id[len("modules/") :]
        if mod_id.endswith(".rb"):
            mod_id = mod_id[:-3]

        body = "\n".join(
            [
                f"# {name}",
                "",
                f"**Module:** `{mod_id}`",
                f"**Type:** {mtype}",
                f"**Rank:** {rank or 'n/a'}",
                "",
                desc or "_No description parsed._",
            ]
        )

        yield FrameDoc(
            id=f"metasploit:{mod_id}",
            framework="metasploit",
            kind="module",
            title=name,
            summary=truncate(desc or name),
            body=body,
            tags=sorted(set(tags)),
            refs=refs,
            links=links,
            source_path=rel,
        )
