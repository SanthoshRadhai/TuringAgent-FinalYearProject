# Skill: Reconnaissance

Use when the operator asks for recon / OSINT / attack-surface mapping.

## Steps

1. Confirm **in-scope** domains/IPs and authorization.
2. Look up methodology:
   - `frameview_search` for WSTG-INFO / ATT&CK discovery techniques
   - `owasp_cheatsheet` or `cheatsheet` for relevant notes
3. Resolve tool flags with `tldr` / `explain_shell` before proposing commands.
4. Ask approval, then use `pentest` tools (e.g. subfinder, httpx, nmap) only on approved targets.
5. Summarize findings; call `frameview_related` if ATT&CK/CAPEC links help prioritize next tests.
