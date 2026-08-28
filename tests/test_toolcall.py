"""Tests for toolcall knowledge helpers (offline fixtures)."""

from __future__ import annotations

from pathlib import Path

from toolcall.config import ToolcallConfig
from toolcall.doctor import run_doctor
from toolcall.knowledge.cheatsheet import get_cheat_sheet, get_owasp_cheatsheet, search_cheatsheets
from toolcall.knowledge.explain_shell import explain_shell
from toolcall.knowledge.tldr import get_tldr, search_tldr
from toolcall.sync import sync_corpora


def _make_cfg(tmp_path: Path) -> ToolcallConfig:
    home = tmp_path / ".toolcall"
    cfg = ToolcallConfig.load(home)
    # Plant tldr
    pages = cfg.tldr_pages_dir()
    (pages / "common").mkdir(parents=True)
    (pages / "common" / "nmap.md").write_text(
        "# nmap\n\n> Network scanner\n\n- Scan ports:\n\n`nmap -sV {{host}}`\n",
        encoding="utf-8",
    )
    (pages / "common" / "tar.md").write_text(
        "# tar\n\n> Archiving\n\n- Extract:\n\n`tar xf {{file}}`\n",
        encoding="utf-8",
    )
    # cheat.sheets
    sheets = cfg.cheat_sheets_dir()
    sheets.mkdir(parents=True, exist_ok=True)
    (sheets / "curl").write_text("curl -I example.com\n", encoding="utf-8")
    # OWASP
    owasp = cfg.owasp_sheets_dir()
    owasp.mkdir(parents=True, exist_ok=True)
    (owasp / "SQL_Injection_Prevention_Cheat_Sheet.md").write_text(
        "# SQL Injection Prevention\n\nUse parameterized queries.\n",
        encoding="utf-8",
    )
    return cfg


def test_tldr_get_and_search(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    text = get_tldr("nmap", cfg=cfg)
    assert "Network scanner" in text
    hits = search_tldr("nmap", cfg=cfg)
    assert any(h["command"] == "nmap" for h in hits)


def test_cheatsheets(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    assert "curl -I" in get_cheat_sheet("curl", cfg=cfg)
    assert "parameterized" in get_owasp_cheatsheet("sql injection", cfg=cfg).lower()
    hits = search_cheatsheets("curl", cfg=cfg)
    assert hits


def test_explain_shell_pipeline(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    out = explain_shell("nmap -sV -p 80 example.com | tee out.txt", cfg=cfg)
    assert "explain_shell" in out
    assert "nmap" in out
    assert "pipe" in out.lower() or "`|`" in out
    assert "-sV" in out


def test_sync_skip_git(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    results = sync_corpora(cfg, skip_git=True)
    assert results.get("tldr") is True


def test_doctor_reports(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    checks = run_doctor(cfg)
    names = {c.name for c in checks}
    assert "corpus:tldr" in names
    assert any(c.name == "corpus:tldr" and c.ok for c in checks)
