# Skill: Web application testing

Use for web/app pentest planning and execution against an authorized URL/app.

## Steps

1. Confirm base URL, roles, and out-of-scope paths.
2. Map tests via FrameView:
   - `frameview_search` with frameworks `wstg,asvs,nuclei`
   - `frameview_show` / `frameview_related` for specific WSTG/ASVS IDs
3. Pull OWASP guidance: `owasp_cheatsheet` (e.g. XSS, SQLi, CSRF).
4. Before scanners, verify CLI intent with `tldr` / `explain_shell`.
5. With approval, run `pentest` tools (nuclei, ffuf, nikto, …).
6. Deduplicate findings; export relevant FrameView docs with `frameview_export` for the report pack.
