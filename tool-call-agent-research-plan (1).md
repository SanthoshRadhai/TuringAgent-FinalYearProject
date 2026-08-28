# Tool-call-agent → Publishable Research: Implementation & Paper Plan

*A roadmap for turning the FrameView / toolcall / agent stack into one or two publishable papers. Goal: publication, not production.*

---

## 0. TL;DR (read this first)

Your system's real novelty is **not** that it does penetration testing with an LLM — the four papers in your library already do that. Your novelty is **how it grounds the agent and constrains it**:

1. A **normalized, provenance-tracked, cross-framework security knowledge graph** (FrameView: 7 sources → one `FrameDoc`/`FrameLink` schema with typed crosswalk edges).
2. An **anti-hallucination discipline enforced architecturally** — `explain_shell` never invents flags, FrameView never invents IDs, `report.md` forbids fabricated CVEs/CVSS.
3. **Safety-by-construction** — read-only knowledge separated from live action, capability-gated at the MCP protocol layer.

The literature (PentestGPT, hackingBuddyGPT, AutoSecAgent, Hilario et al.) unanimously names **hallucination, context loss, and stale/ungrounded knowledge** as the open problems. You built machinery aimed straight at them but have **zero measurements**. The entire job of getting published is: *define metrics for those failure modes, then show your grounding machinery moves them.*

**Recommended path: two papers.**
- **Paper A (tractable, ~3–4 months):** grounding + anti-hallucination, evaluated on *planning/methodology* — mostly offline, no live exploitation, low ethics friction. This is where your mature, novel layer lives.
- **Paper B (ambitious, later):** full agent with safety-by-architecture, evaluated end-to-end on live benchmarks. Reuses Paper A's harness.

Do not try to out-benchmark PentestGPT on raw exploitation. You will lose. Win on **grounding, hallucination reduction, and local-model viability** instead.

---

## 1. The gap you are filling (positioning)

| Failure mode named in the literature | Who names it | What Tool-call-agent does about it | What you must *measure* |
|---|---|---|---|
| Hallucinated commands / flags / parameters | AutoSecAgent, PentestGPT | `explain_shell` marks unknown flags instead of guessing | Flag Explanation Fidelity (FEF) |
| Invented CVEs / CVSS / technique IDs | AutoSecAgent (§7), report.md | FrameView is the only ID source; report forbids fabrication | Ungrounded Reference Rate (URR) |
| Stale / ungrounded knowledge (RAG vs ICL) | hackingBuddyGPT, AutoSecAgent | Local synced corpora + typed knowledge graph | Grounding Coverage, freshness |
| Context loss over long horizons | all four | crosswalk `related()` re-injects tool-grounded neighbors | Context Loss Error (CLE) |
| No standard trajectory-level eval | AutoSecAgent, PentestGPT | (not yet — you must build this) | trajectory logging + scoring |
| Safety / dual-use / uncontrolled action | Hilario et al., AutoSecAgent | read/act split + `ask` permission gate | capability-violation rate |

**Your one-sentence claim (thesis):**
> *Grounding an LLM penetration-testing agent in a provenance-tracked, cross-framework security knowledge graph — and forbidding it from asserting anything the graph can't back — measurably reduces methodology hallucination and lets a local model approach frontier-model planning quality, without sacrificing safety.*

Two things in that sentence are genuinely new versus your four references: **(a) the cross-framework knowledge graph as the grounding substrate** (ATT&CK ↔ CAPEC ↔ CWE ↔ CVE ↔ Nuclei ↔ Atomic ↔ WSTG ↔ ASVS, traversable via typed `FrameLink` edges), and **(b) the local-model-viability angle** (nobody in your set asks "can grounding compensate for a weak local model?" — AutoSecAgent instead *fine-tunes* DeepSeek, which is the expensive alternative to what you're proposing).

---

## 2. Research questions

Frame these explicitly in the paper (mirroring the RQ style of hackingBuddyGPT / AutoSecAgent, which reviewers in this space expect).

**Paper A RQs (grounding & hallucination):**
- **RQ1 (Hallucination):** Does knowledge-graph grounding reduce the rate of ungrounded / fabricated methodology references (CVE, CWE, ATT&CK, WSTG, ASVS, Nuclei IDs) and invented command flags, versus an ungrounded LLM baseline?
- **RQ2 (Local-model viability):** How much of the frontier-vs-local model quality gap does grounding close on pentest planning tasks? (2×2: {local, frontier} × {grounded, ungrounded}.)
- **RQ3 (Crosswalk value):** Does typed cross-framework link traversal (`related()`) improve next-step methodology selection over flat retrieval or no retrieval? (Ablate the graph edges.)
- **RQ4 (ICL vs graph-RAG):** Given hackingBuddyGPT's finding that ICL can rival RAG when the KB fits the window, at what corpus size does graph-structured retrieval start to beat dumping context? (Directly extends an open question from your own library.)

**Paper B RQs (end-to-end agent):**
- **RQ5 (Efficacy):** End-to-end vulnerability-detection and exploitation success on an open benchmark, vs PentestGPT / hackingBuddyGPT / an ungrounded agent.
- **RQ6 (Context loss):** Does crosswalk re-injection reduce Context Loss Error over long trajectories vs a summarizer baseline (AutoSecAgent's RME is the thing to beat here)?
- **RQ7 (Safety):** Does architectural capability-gating (read/act split) reduce unauthorized/out-of-scope actions to ~0 without hurting task success?

---

## 3. What you must IMPLEMENT (the actual work)

Your code today is a well-built *tool*. A paper needs a *measurement instrument wrapped around the tool*. ~80% of the new engineering is evaluation harness, not features. Build in this order.

### 3.1 Trajectory logging (do this first — nothing works without it)
- Add a structured JSONL logger that captures every turn: `{run_id, step, timestamp, model, config_flags, tool_called, tool_args, tool_result_digest, llm_text, tokens_in, tokens_out, latency}`.
- Log **every methodology ID the model emits** in free text (reuse the ATT&CK/CAPEC/CVE/CWE/WSTG/ASVS regexes already in `frameview/adapters/base.py` — they exist, point them at the model's output stream).
- Log **every tool call and whether it was approved/denied** by the `ask` gate.
- Store raw trajectories so you can release them as an artifact (hackingBuddyGPT released theirs — reviewers like this).

### 3.2 Metrics module (`eval/metrics.py`)
Implement the metrics defined in §5. Each is a pure function over a trajectory log. Key ones:
- `ungrounded_reference_rate(traj, frame_store)` — for every ID the model asserted, call `FrameQuery.show()`; count non-resolving IDs. **This is your headline metric and it's ~40 lines** because FrameView already does the resolution.
- `flag_explanation_fidelity(traj)` — compare `explain_shell` output against a held-out man-page/tldr ground truth: correct / "unknown-and-flagged" / wrongly-invented.
- `grounding_coverage(traj)` — fraction of recommendations accompanied by a resolvable citation.
- `context_loss_error(traj)` — operationalize per AutoSecAgent (repeated/contradictory/forgotten actions over the trajectory).

### 3.3 Ablation switches (config-driven, no code forks)
Wire these as env flags / `.claude/settings.json` toggles so one runner sweeps them:
- `GROUNDING={off, flat_retrieval, graph}` — off = no FrameView; flat = search only; graph = search + `related()` crosswalk.
- `EXPLAIN_SHELL={off, on}`.
- `SAFETY_GATE={off, ask}`.
- `MODEL={local_35b, frontier}`.
- `RETRIEVAL_MODE={rag, icl_dump}` for RQ4.
Your architecture already isolates these cleanly (FrameView vs pentest-mcp vs explain_shell are separate modules), so ablation is mostly plumbing, not surgery.

### 3.4 Benchmark integration (reuse, don't invent)
Pick **existing open benchmarks** for comparability — building a new one is a second paper and reviewers distrust self-made benchmarks:
- **hackingBuddyGPT Linux privesc benchmark** (from your EMSE paper — public, runs locally, safety-scoped). Best first target: local, reproducible, cheap.
- **AutoPenBench** (cited by AutoSecAgent) — standardized generative-agent pentest tasks.
- **PentestGPT's 13-target / 182-subtask benchmark** (public) — lets you report sub-task completion directly comparable to Deng et al.
For **Paper A specifically**, you can also build a lightweight **planning-only eval**: feed each benchmark target's description, ask for a methodology plan, and score grounding/hallucination *without executing anything*. This sidesteps the whole live-exploitation ethics/infra burden.

### 3.5 Baseline wrappers
- **Ungrounded ablation of your own agent** (grounding=off) — your most important baseline.
- **PentestGPT** and **hackingBuddyGPT** — both open-source; run them on the same targets.
- **Vanilla frontier model, no tools** — the floor.

### 3.6 Statistical rigor (reviewers will kill you without this)
- Every config: **≥5 runs**, report mean ± std and a nonparametric test (Mann–Whitney U) for pairwise claims. LLM agents are high-variance; the EMSE paper and any competent reviewer will demand this.
- Fix and report: model version, temperature, context size, corpus commit hashes (FrameView `meta.last_sync` already tracks this — surface it).
- Pre-register the metric definitions before running to avoid p-hacking accusations.

---

## 4. Experimental design

### 4.1 Core table (Paper A)
The 2×2×3 sweep is the spine of the paper:

```
MODEL {local_35b, frontier} × GROUNDING {off, flat, graph} × [EXPLAIN_SHELL on]
→ report URR, FEF, Grounding Coverage, sub-task plan quality, cost/tokens
```

Expected story (what you're betting on):
- `graph` grounding drives URR toward ~0; `off` shows the fabrication rate the literature complains about.
- The **local_35b + graph** cell approaches **frontier + off** — the money result for RQ2.
- `explain_shell on` collapses invented-flag rate.

### 4.2 Ablations (Paper A/B)
- Remove crosswalk edges only (search stays, `related()` off) → isolates RQ3, the value of the *graph* over flat retrieval.
- RAG vs ICL-dump at increasing corpus sizes → RQ4 curve.
- Per-framework ablation: does dropping ASVS/WSTG hurt web tasks specifically? (Ties to your `web-app-test.md` skill scoping.)

### 4.3 End-to-end (Paper B)
- Full trajectories on the privesc + AutoPenBench targets.
- Report VDR / ESR / multi-step success (AutoSecAgent's metrics) + CLE + cost, vs baselines.
- Safety experiment: inject out-of-scope targets / prompt-injection attempts; measure capability-gate block rate (this doubles as your responsible-AI section, which reviewers now expect).

---

## 5. Metrics (define these precisely in the paper)

**Novel metrics you can claim:**
- **Ungrounded Reference Rate (URR):** `|IDs asserted that don't resolve in FrameView| / |IDs asserted|`. Your headline. Directly measures the fabrication the literature only describes qualitatively.
- **Flag Explanation Fidelity (FEF):** distribution over {correct, correctly-flagged-unknown, wrongly-invented} for command flags. Quantifies the `explain_shell` "no invented flags" guarantee.
- **Grounding Coverage (GC):** fraction of actionable claims backed by a resolvable citation.
- **Crosswalk Pivot Utility (CPU):** does a `related()`-driven pivot lead to a *scored-relevant* next step more often than a non-pivot step?

**Reused metrics (for comparability — cite the source paper for each):**
- **CLE** (Context Loss Error) — AutoSecAgent.
- **VDR / ESR** (vuln detection / exploit success rate) — AutoSecAgent.
- **Sub-task completion** — PentestGPT.
- **Cost/efficiency:** tokens, wall-clock, $-equivalent — hackingBuddyGPT stresses practitioner cost.

Using their metrics *and* adding yours is exactly the right move: it makes you comparable **and** differentiated.

---

## 6. Threats to validity & ethics (a required section, and a strength for you)

- **Construct:** URR measures *resolvability*, not *correctness of usage* — state this; a real ID used in the wrong context isn't caught. Mitigate with a human-rated subsample.
- **Internal:** benchmark leakage (targets may be in pretraining). Report and, where possible, use less-public targets or held-out variants.
- **External:** local model choice (ornith:35b) — generalize by including ≥1 other local model.
- **Ethics:** you already have the discipline built in — authorized-scope-only, isolated testbed, deny-by-default egress, `ask` gate, no fabricated results. **Write this up prominently.** A dedicated *Ethical Considerations / Responsible Disclosure* section is now effectively mandatory at security venues, and your architecture is a genuine asset here rather than an afterthought (contrast Hilario et al., whose whole "the ugly" section is about the risks you designed against).

---

## 7. Suggested paper outline (Paper A)

1. **Introduction** — the hallucination/grounding gap; thesis; contributions.
2. **Background & Related Work** — PentestGPT, hackingBuddyGPT, AutoSecAgent, Hilario et al.; position on the RAG-vs-ICL debate; note MCP-based grounding is unexplored.
3. **FrameView: a cross-framework grounding graph** — schema (`FrameDoc`/`FrameLink`), the 7 sources, typed crosswalk edges, provenance (`source_path`), the "no invented IDs" property. *This is your artifact contribution.*
4. **Grounded agent architecture** — MCP read/act split, `explain_shell` verification, capability gate. Emphasize *architectural* enforcement of the constraints.
5. **Evaluation methodology** — benchmarks, metrics (§5), ablations, statistics.
6. **Results** — the 2×2×3 table, ablation curves, the local-model-viability result.
7. **Discussion** — when grounding helps most; ICL-vs-graph crossover; limits.
8. **Threats to validity & ethics.**
9. **Conclusion & future work** (§9).
10. **Artifact appendix** — released code, corpora manifests, trajectory dataset.

---

## 8. Venue strategy (be realistic, target for acceptance)

Tiered by effort/risk. Your motto is *get published* — so pick by odds, not prestige.

- **Realistic & well-matched (aim here):**
  - *Computers & Security* (Elsevier) — systems + eval security papers, exactly this shape.
  - *Empirical Software Engineering* — one of your own references is here; loves benchmarks + RQs + stats + artifact release.
  - *Journal of Information Security and Applications* — Hilario et al. is here.
  - *IEEE Access* — fast, broad, artifact-friendly.
- **Competitive but plausible with strong eval:**
  - **ARES**, **ACSAC** (conferences) — applied security, agent/LLM tracks welcome.
  - Security/ML workshops (e.g., LLM-security or offensive-AI workshops co-located with CCS/USENIX/S&P) — *fastest path to a first publication*; consider this for Paper A if you want a quick win, then extend to a journal.
- **Aspirational (Paper B, only with strong end-to-end results + novel metric adoption):**
  - USENIX Security / CCS — need clear delta over PentestGPT/AutoSecAgent and rigorous stats. Don't start here.

**Concrete recommendation:** land **Paper A at a workshop or Computers & Security / IEEE Access first** (fast, builds the artifact + harness), then **Paper B as the journal/conference follow-up** reusing everything.

---

## 9. Future-work ideas (fill the "Future Work" section, and seed Paper C)

Ordered by publishability-per-effort:

1. **Automated crosswalk link inference.** Right now links come from regex/STIX refs. Add embedding- or LLM-based **link prediction** across frameworks (predict missing ATT&CK↔CWE↔Nuclei edges), evaluated against held-out known links. This alone is a standalone paper (a security knowledge-graph completion paper).
2. **FrameView as a symbolic verifier.** AutoSecAgent's *future work* is "hybrid LLM + symbolic verification." You can actually build it: use the graph as a deterministic oracle that rejects any agent claim that doesn't resolve, with a confidence score. Turns their promise into your result.
3. **Grounding-aware context compression.** Instead of a text summarizer (RME/PTG), re-inject only the *graph neighborhood* of the current finding. Compare CLE vs RME directly — a clean head-to-head against AutoSecAgent.
4. **Knowledge-freshness metric + auto-sync policy.** Quantify staleness (CVE/Nuclei template age vs latest) and show grounding degrades gracefully — nobody in your set measures freshness though everyone complains about staleness.
5. **Defensive crosswalk (purple-team).** Your `detects` edges already map offense→detection. Emit **SIEM/detection recommendations** alongside findings; evaluate detection coverage. AutoSecAgent lists SIEM/EDR integration as future work; your graph already has the edges.
6. **Multimodal grounding.** PentestGPT explicitly can't handle screenshots. Add image→methodology grounding via the graph. High effort, high novelty.
7. **Prompt-injection robustness of grounded agents.** Does forcing every claim through FrameView reduce the blast radius of injected instructions? Timely, and your safety architecture is the natural testbed.
8. **Trajectory dataset release** — curate and publish your grounded-vs-ungrounded trajectories as a reusable benchmark artifact. Cheap, high-citation.

---

## 10. Milestone timeline (Paper A)

| Weeks | Milestone |
|---|---|
| 1–2 | Trajectory logging (§3.1) + metric definitions frozen (§5) |
| 3–4 | Metrics module + ablation switches (§3.2–3.3) |
| 5–6 | Benchmark integration (privesc first) + baseline wrappers (§3.4–3.5) |
| 7–9 | Run the 2×2×3 sweep, ≥5 runs each, collect trajectories |
| 10 | Ablations (crosswalk, RAG-vs-ICL) |
| 11–12 | Analysis, figures, stats; draft §§1–4 |
| 13–14 | Draft results/discussion; threats & ethics |
| 15 | Artifact packaging (code + corpora manifest + trajectories) |
| 16 | Internal review, polish, submit |

---

## 11. The single most important thing

Everything above reduces to one move: **your project asserts "we don't invent facts" everywhere, but never measures whether that's true or whether it helps.** Build the instrument that measures it (URR + FEF + the 2×2 grounding sweep), get numbers that show grounding drives fabrication toward zero *and* lifts a local model toward frontier quality — and you have a paper the current literature is practically asking for.
