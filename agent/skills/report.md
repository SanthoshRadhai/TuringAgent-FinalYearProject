# Skill: Report / finding writeup

Use when drafting findings, executive summary, or remediation.

## Steps

1. Collect evidence from this session (tool outputs, URLs, request/response notes).
2. Enrich with standards:
   - `frameview_export` for WSTG/ASVS/ATT&CK/CAPEC IDs you validated
   - `owasp_cheatsheet` for remediation patterns
3. Structure each finding as:
   - Title / severity
   - Affected asset
   - Description (facts only from evidence)
   - Reproduction steps
   - Impact
   - Remediation
   - References (FrameView IDs + OWASP links)
4. Do **not** invent CVEs, CVSS, or scan results. Mark unknowns clearly.
5. Prefer the **generate/strong** model for long-form prose; keep claims grounded in tools.
