"""Official MCP registry HTTP client."""

from __future__ import annotations

from typing import Any

import httpx

from toolcall.config import ToolcallConfig


class RegistryClient:
    def __init__(self, base_url: str | None = None, cfg: ToolcallConfig | None = None) -> None:
        cfg = cfg or ToolcallConfig.load()
        self.base_url = (base_url or cfg.registry_url).rstrip("/")
        self.timeout = 60.0

    def search(self, query: str, *, limit: int = 20) -> list[dict[str, Any]]:
        """Search servers via official registry API."""
        url = f"{self.base_url}/v0.1/servers"
        params: dict[str, Any] = {"limit": min(limit, 100)}
        if query.strip():
            params["search"] = query.strip()
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
        servers = data.get("servers") or data.get("ServerList") or []
        # Normalize shapes across API versions
        out: list[dict[str, Any]] = []
        for item in servers[:limit]:
            if not isinstance(item, dict):
                continue
            # Some responses nest under "server"
            srv = item.get("server") if isinstance(item.get("server"), dict) else item
            name = srv.get("name") or srv.get("Name") or item.get("name") or ""
            desc = (
                srv.get("description")
                or (srv.get("meta") or {}).get("description")
                or item.get("description")
                or ""
            )
            version = (
                item.get("version")
                or srv.get("version")
                or (srv.get("version_detail") or {}).get("version")
                or ""
            )
            out.append(
                {
                    "name": name,
                    "description": desc,
                    "version": version,
                    "raw": item,
                }
            )
        return out

    def get(self, server_name: str) -> dict[str, Any] | None:
        """Fetch a specific server by name (URL-encoded path)."""
        # Registry uses names like io.github.foo/bar — encode carefully
        from urllib.parse import quote

        encoded = quote(server_name, safe="")
        urls = [
            f"{self.base_url}/v0.1/servers/{encoded}",
            f"{self.base_url}/v0/servers/{encoded}",
        ]
        with httpx.Client(timeout=self.timeout) as client:
            for url in urls:
                resp = client.get(url)
                if resp.status_code == 404:
                    continue
                if resp.status_code >= 400:
                    # try next
                    continue
                return resp.json()
        # Fallback: search and exact-match name
        for hit in self.search(server_name.split("/")[-1], limit=50):
            if hit.get("name") == server_name or server_name in str(hit.get("name")):
                return hit
        return None

    def format_launch_hint(self, server_meta: dict[str, Any]) -> str:
        """Best-effort MCP host config snippet from registry metadata."""
        name = server_meta.get("name") or "server"
        # Try packages / remotes from nested shapes
        srv = server_meta.get("server") if isinstance(server_meta.get("server"), dict) else server_meta
        packages = srv.get("packages") or server_meta.get("packages") or []
        remotes = srv.get("remotes") or server_meta.get("remotes") or []

        lines = [f"# Registry entry: {name}", ""]
        if packages:
            pkg = packages[0] if isinstance(packages[0], dict) else {}
            registry_type = pkg.get("registry_type") or pkg.get("registryType") or ""
            ident = pkg.get("identifier") or pkg.get("name") or ""
            if registry_type == "npm" or "npm" in str(registry_type).lower():
                lines.append("Suggested stdio config:")
                lines.append(
                    '{\n  "mcpServers": {\n'
                    f'    "{name.split("/")[-1]}": {{\n'
                    f'      "command": "npx",\n'
                    f'      "args": ["-y", "{ident}"]\n'
                    "    }\n  }\n}"
                )
            elif registry_type in {"pypi", "python"} or "pypi" in str(registry_type).lower():
                lines.append("Suggested stdio config:")
                lines.append(
                    '{\n  "mcpServers": {\n'
                    f'    "{name.split("/")[-1]}": {{\n'
                    f'      "command": "uvx",\n'
                    f'      "args": ["{ident}"]\n'
                    "    }\n  }\n}"
                )
            else:
                lines.append(f"Package: {pkg}")
        if remotes:
            lines.append(f"Remotes: {remotes}")
        if len(lines) == 2:
            lines.append("_No package/remote install metadata in registry response._")
        return "\n".join(lines)
