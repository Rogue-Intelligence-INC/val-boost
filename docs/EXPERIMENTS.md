# Official experiments

Times are **Asia/Taipei (UTC+8)**. Compact JSON/CSV only. Raw traces, caches, weights, secrets, and vendor trees are not published.

There are two complete official-local suites. Do not mix them. Do not overwrite the 2048 directory.

```mermaid
flowchart TD
  A["Official local fate_verified path"] --> B["Product-default P0 at n_ctx=2048\n2026-11-26 · 30/30"]
  A --> C["Lifted-limits suite at server -c 32768\n2026-11-27"]
  C --> D["Can pack constructed 32K"]
  C --> E["P0 still 30/30"]
  C --> F["Over-abstention remains\nRULER official scored items 0\nLongBench paused after 8 official misses"]
```

## 1. Lifted-limits suite, server `-c 32768` (2026-11-27)

Source folder: [../experiments/official-unbounded-context-20261126/](../experiments/official-unbounded-context-20261126/)

These scores are **not** product-default 2048 official scores. The official runner does not raise `n_ctx`. Some JSON files still say `n_ctx=2048` or `n_ctx_raised=false`; public reporting uses the bound server `-c 32768`. Window limits are excluded from ordinary accuracy and never counted as correct abstentions. Official and no-Boost arms must not be averaged together when N or task sets differ.

Read the folder [README](../experiments/official-unbounded-context-20261126/README.md) for the full tables. Headline results:

| Suite | Official Boost | No official Boost (contrast, not the product score) |
| --- | --- | --- |
| Official P0 | 30/30 (10/10 + 20/20), window 0; 00:34:11–00:56:32; 530,820 tokens | 24/30 (10/10 + 14/20); 00:57:08–00:57:46; 54,662 tokens |
| Mechanistic context | window 8/8; held-out grounding 5/8 (3 should-answer misses, 0 false emissions) | 16/16 |
| Needle | 4/4 | 4/4 |
| Versioned order | 4/12 (mixed 2/6, reversed 2/6; 8 should-answer abstentions, 0 false emissions) | 12/12 |
| SQuAD first-40 | EM/F1 50.0/55.17, decision 24/40 (HasAns 4/20, NoAns 20/20) | EM/F1 37.5/51.81, decision 29/40 |
| SQuAD next-40 | EM/F1 50.0/51.67, decision 22/40 (3/20 + 19/20) | EM/F1 40.0/55.49, decision 29/40 |
| P2 constructed ladder (ended 14:53) | 16/16 all ok, `window=False`; 4K/8K/16K/32K all packed | ordinary 9/12: 4K 4/4, 8K 4/4; 16K only absent passed; 32K four `capacity_blocked` excluded |
| Historical 800 lines | scored 6/12 (over-abstention on needles/paraphrase/injection; correct abstain on swap/absent/premise; conflict observed only) | scored 3/12 |
| Official-protocol RULER subset (ended 17:53; not the published 500-sample band average) | scored items 0 at 4K/8K/16K/32K; 16K `niah_multikey_1` is `transport_error`, unscored. `qa_1`/`qa_2` not run. 64K/128K not run | N=5, more tasks, **not the same average**: 4K 48.0 (50), 8K 52.73 (55), 16K 56.0 (55), 32K 61.58 (55) |
| LongBench v2 untruncated | Paused around 20:00. About 34 of 503 official items fit 32768. 8 official items completed, all `pred=None` `ok=False`. Item 9 interrupted. Not a 503-item average | arm not started |

Evidence completion and dual-strength remained hooked on official P0: `evidence_completion` 30/30 called, 9 suggested answering; dual-strength fired on 6 gold-abstain conflicts, all finally abstained by Fate (1 completion suggestion overridden). These steps do not explain RULER/LongBench over-abstention.

SQuAD subsets are not full official-dev or leaderboard scores. CRAG / NoLiMa were not run (license). `server/serve()` remains postponed. 256K does not fit this hardware.

## 2. Product-default official local P0, `n_ctx=2048` (2026-11-26)

Source folder: [../experiments/official-local-dual-strengthen-20261126/](../experiments/official-local-dual-strengthen-20261126/)

That directory was **not** overwritten.

- `official_p0_summary.json` — official product run (t63u dual-strengthen official local P0)
- `base_noboost_summary.json` — same bound-model comparison, **not** the product score
- `industry_probe_summary.json` — official-path industry probes (not ordinary/commercial scores)
- `p0_official_vs_noboost.csv` — per-item official vs no-Boost comparison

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

Same bound-model contrast (not the product score): official 30/30 vs no-Boost 24/30 (answer 10/10 vs 10/10, abstain 20/20 vs 14/20). Gain +6, all should-abstain (source_conflict +5, missing_evidence +1). `hybrid.resolve()` was not run and was not modified.

The 2026-11-26 industry probes at 2048 are superseded as *length-feasibility* evidence by the 32768 suite above; they remain on record in that folder and must not be reported as 32768 results.
