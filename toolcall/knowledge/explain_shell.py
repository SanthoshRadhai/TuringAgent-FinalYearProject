"""Explain shell commands using bashlex + local tldr hints (no hallucinated flags)."""

from __future__ import annotations

import re
import shutil
import subprocess
from typing import Any

import bashlex

from toolcall.config import ToolcallConfig
from toolcall.knowledge.tldr import find_tldr_page

FLAG_RE = re.compile(r"^(?P<flag>-{1,2}[A-Za-z0-9][\w-]*)(?:=(?P<val>.*))?$")


def _kind(node: Any) -> str | None:
    if node is None:
        return None
    if isinstance(node, dict):
        return node.get("kind") or node.get("type")
    return getattr(node, "kind", None) or getattr(node, "type", None)


def _parts(node: Any) -> list[Any]:
    if isinstance(node, dict):
        return list(node.get("parts") or [])
    return list(getattr(node, "parts", None) or [])


def _word(node: Any) -> str:
    if isinstance(node, dict):
        return str(node.get("word") or node.get("value") or "")
    return str(getattr(node, "word", None) or getattr(node, "value", None) or "")


def _iter_commands(node: Any) -> list[Any]:
    """Collect simple command nodes from a bashlex AST (objects or dicts)."""
    out: list[Any] = []
    if isinstance(node, list):
        for n in node:
            out.extend(_iter_commands(n))
        return out
    if node is None or isinstance(node, (str, int, float, bool)):
        return out
    if _kind(node) == "command":
        out.append(node)
    # Recurse into known child containers
    for attr in ("parts", "list", "pipeline", "commands", "command"):
        if isinstance(node, dict):
            child = node.get(attr)
        else:
            child = getattr(node, attr, None)
        if child is not None and child is not node:
            out.extend(_iter_commands(child))
    return out


def _extract_argv(cmd_node: Any) -> list[str]:
    argv: list[str] = []
    for p in _parts(cmd_node):
        k = _kind(p)
        if k in {"word", "literal", "assignment", None}:
            w = _word(p)
            if w:
                argv.append(w)
    return argv


def _pipeline_ops(command: str) -> list[str]:
    ops = []
    for token, label in [
        ("&&", "and"),
        ("||", "or"),
        ("|", "pipe"),
        (";", "sequence"),
        (">>", "append-out"),
        (">", "redirect-out"),
        ("<", "redirect-in"),
        ("2>", "redirect-stderr"),
    ]:
        if token in command:
            ops.append(f"`{token}` ({label})")
    return ops


def _flag_hints_from_tldr(command_name: str, flags: list[str], cfg: ToolcallConfig | None) -> list[str]:
    found = find_tldr_page(command_name, cfg=cfg)
    if not found:
        return [f"{flag}: _(no local tldr page)_" for flag in flags]
    _, body = found
    hints = []
    for flag in flags:
        matched = False
        for line in body.splitlines():
            if flag in line:
                clean = line.strip().lstrip("- ").strip()
                if clean:
                    hints.append(f"{flag}: {clean}")
                    matched = True
                    break
        if not matched:
            hints.append(f"{flag}: _(no local tldr hint — unknown or undocumented here)_")
    return hints


def _man_synopsis(command_name: str) -> str | None:
    if not shutil.which("man"):
        return None
    try:
        proc = subprocess.run(
            ["man", "-P", "cat", command_name],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout:
            return None
        lines = [ln.rstrip() for ln in proc.stdout.splitlines() if ln.strip()][:25]
        return "\n".join(lines)
    except Exception:
        return None


def explain_shell(command: str, *, cfg: ToolcallConfig | None = None) -> str:
    """Return a structured markdown explanation of a shell command line."""
    command = command.strip()
    if not command:
        return "Empty command."

    sections: list[str] = [f"# explain_shell\n\n```bash\n{command}\n```\n"]

    ops = _pipeline_ops(command)
    if ops:
        sections.append("## Shell operators\n")
        sections.append("\n".join(f"- {o}" for o in ops))
        sections.append("")

    try:
        parts = bashlex.parse(command)
    except Exception as exc:  # noqa: BLE001
        sections.append(f"## Parse error\n\nCould not parse with bashlex: `{exc}`\n")
        tokens = command.split()
        if tokens:
            sections.append(f"Tokens: `{'`, `'.join(tokens)}`\n")
        return "\n".join(sections)

    commands = _iter_commands(parts)
    if not commands:
        sections.append("## Structure\n\nParsed AST but no simple `command` nodes found.\n")
        return "\n".join(sections)

    sections.append("## Commands\n")
    for i, cmd_node in enumerate(commands, start=1):
        argv = _extract_argv(cmd_node)
        if not argv:
            continue
        name = argv[0].split("/")[-1]
        flags: list[str] = []
        positionals: list[str] = []
        for arg in argv[1:]:
            m = FLAG_RE.match(arg)
            if m:
                flags.append(m.group("flag"))
            elif arg.startswith("-"):
                flags.append(arg.split("=", 1)[0])
            else:
                positionals.append(arg)

        sections.append(f"### {i}. `{name}`\n")
        sections.append(f"- **argv:** `{' '.join(argv)}`")
        if positionals:
            sections.append(f"- **positionals:** {', '.join(f'`{p}`' for p in positionals)}")
        if flags:
            sections.append(f"- **flags:** {', '.join(f'`{f}`' for f in flags)}")
            hints = _flag_hints_from_tldr(name, flags, cfg)
            sections.append("\n**Flag hints (from local tldr only):**\n")
            for h in hints:
                sections.append(f"- {h}")
        else:
            sections.append("- **flags:** _(none)_")

        tldr = find_tldr_page(name, cfg=cfg)
        if tldr:
            _, body = tldr
            for line in body.splitlines():
                if line.startswith(">"):
                    sections.append(f"\n**tldr:** {line.lstrip('> ').strip()}")
                    break
        else:
            man = _man_synopsis(name)
            if man:
                sections.append("\n**man (excerpt):**\n```\n" + man[:1200] + "\n```")
            else:
                sections.append(
                    f"\n_No local tldr page for `{name}`. Run `toolcall sync` or install man pages._"
                )
        sections.append("")

    sections.append(
        "\n---\n_Explanations cite local tldr/man text only; unknown flags are marked, not invented._\n"
    )
    return "\n".join(sections)
