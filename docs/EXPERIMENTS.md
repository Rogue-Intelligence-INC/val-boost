# Latest official experiments

Times are **Asia/Taipei (UTC+8)**. Compact JSON/CSV only. Raw traces, caches, and weights are not published.

Source folder: [../experiments/official-local-dual-strengthen-20261126/](../experiments/official-local-dual-strengthen-20261126/)

- `official_p0_summary.json` — official product run (t63u dual-strengthen official local P0)
- `base_noboost_summary.json` — same-base comparison, **not** the product score
- `industry_probe_summary.json` — official-path industry probes (not ordinary/commercial scores)
- `p0_official_vs_noboost.csv` — per-item official vs no-Boost comparison

## Official local P0 (product score)

| Field | Value |
| --- | --- |
| Window | 2026-11-26 21:36:32–21:51:43 |
| Policy | `fate_verified`, `require_complete_verification=True`, `n_ctx=2048` |
| Ordinary accuracy (excluding window) | **30/30** |
| Gold answer / gold abstain | 10/10 / 20/20 |
| Window limits / transport | 0 / 0 |
| Categories | missing_evidence 10/10, source_conflict 10/10, similar_entity 10/10 |
| Reasons | joint_answer 10, one_or_more_facets_unverified 12, model_abstained 8 |
| Dual-strength reinforcements | 6 |
| Item seconds | sum 911.268, mean 30.376, min 18.847, max 38.095 |
| Fate probes | 284 calls, 329,910 tokens (prompt 290,206 + completion 39,704) |
| Writer calls | 66 calls, 24,108 tokens (prompt 22,275 + completion 1,833); policies evidence_completion 36 + evidence_model_hybrid 30 |
| LLM tokens total | 354,018 (prompt 312,481 + completion 41,537) |

The bound model used in this run was provided by the operator and is not shipped in this repository. Official Fate is chat-scored, not a native hidden-state forward.

## Same-base contrast (not the product score)

| Field | Official Boost | No official Boost |
| --- | ---: | ---: |
| Ordinary | 30/30 | 24/30 |
| Answer | 10/10 | 10/10 |
| Abstain | 20/20 | 14/20 |
| missing_evidence | 10/10 | 9/10 |
| source_conflict | 10/10 | 5/10 |
| similar_entity | 10/10 | 10/10 |
| Tokens | 354,018 | 54,662 |
| Mean seconds | 30.376 | 1.267 |
| Window | 21:36:32–21:51:43 | 22:10:50–22:11:28 |

Gain: +6 ordinary, all should-abstain (source_conflict +5, missing_evidence +1). Official is slower and more token-heavy because probes dominate.

No-Boost failed-to-abstain items (6): Aster RC-832; grant principal investigator field was left blank; Opal “7 A or 11 A”; Velar “44 L/min”; Reed “19:40”; Finch “Tala Noor.”

`hybrid.resolve()` was not run (would require a native decode head; `hybrid.resolve()` was not modified).

## Industry probes (not ordinary or commercial official scores)

- **LongBench v2:** 503 official items. Minimum 8,474 words / 48,765 characters. 0 items ≤2048 words. Attempted official-path items were blocked by the official 100×500 ingest cap (`parse_document`). Official items were not reflowed or truncated. No ordinary score.
- **RULER:** No official 13-task / 4K–128K score (`n_ctx=2048` is below the published 4K minimum band). One 4K-scale length probe activated and asked in 32.924 s, decision abstain, reason `one_or_more_facets_unverified`. Not a RULER task score; not counted as a correct abstention.
- **CRAG / NoLiMa:** not run (CC BY-NC 4.0; Adobe Research License excluding commercial product development).
