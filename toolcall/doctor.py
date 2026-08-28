"""Doctor checks for knowledge corpora, frameview, and pentest-mcp sidecar."""

from __future__ import annotations

import shutil
from dataclasses import dataclass

from toolcall.config import ToolcallConfig


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str


def run_doctor(cfg: ToolcallConfig | None = None) -> list[CheckResult]:
    cfg = cfg or ToolcallConfig.load()
    results: list[CheckResult] = []

    # Corpora
    for name, path_fn, label in [
        ("tldr", cfg.tldr_pages_dir, "tldr pages/"),
        ("cheat.sheets", cfg.cheat_sheets_dir, "cheat.sheets"),
        ("owasp-cheatsheets", cfg.owasp_sheets_dir, "OWASP cheatsheets"),
    ]:
        p = path_fn()
        ok = p.is_dir() and any(p.rglob("*"))
        results.append(
            CheckResult(
                name=f"corpus:{name}",
                ok=ok,
                detail=str(p) if ok else f"missing {label} — run `toolcall sync`",
            )
        )

    # FrameView DB
    from pathlib import Path

    fv_db = cfg.frameview_home / "frameview.db"
    results.append(
        CheckResult(
            name="frameview.db",
            ok=fv_db.is_file(),
            detail=str(fv_db) if fv_db.is_file() else f"missing {fv_db} — run `frameview sync`",
        )
    )

    # Pentest MCP primary: DMontgomery40/pentest-mcp
    cmd = str(cfg.pentest_mcp.get("command") or "pentest-mcp")
    which = shutil.which(cmd)
    results.append(
        CheckResult(
            name="pentest-mcp sidecar",
            ok=which is not None,
            detail=(
                f"found: {which}"
                if which
                else (
                    f"`{cmd}` not on PATH. Install: "
                    f"{cfg.pentest_mcp.get('install_hint', 'npm install -g pentest-mcp')} "
                    f"({cfg.pentest_mcp.get('repo', '')})"
                )
            ),
        )
    )

    node = shutil.which("node")
    results.append(
        CheckResult(
            name="node",
            ok=node is not None,
            detail=node or "Node.js required for DMontgomery40/pentest-mcp (22.7.5+)",
        )
    )

    return results
