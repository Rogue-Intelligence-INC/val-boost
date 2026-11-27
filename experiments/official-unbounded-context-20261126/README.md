# Lifted-limits official suite (2026-11-27)

Times below are **Asia/Taipei (UTC+8)**. Compact summaries only. Model weights, caches, secrets, vendor trees, raw traces, and local filesystem paths are not published.

```mermaid
flowchart LR
  A["Server started at -c 32768"] --> B["Official path can pack constructed 32K"]
  A --> C["Official P0 still 30/30"]
  A --> D["Over-abstention on items that should be answered is still there"]
  D --> E["RULER official scored items are all 0"]
  D --> F["LongBench: 8 completed official items, no option emitted"]
```

## How to read these scores

- Official path: `python tools/run_local_official.py --example-local-24b --official-fate`, policy `fate_verified`, `require_complete_verification=True`.
- This is a **lifted-limits** test: the bound server actually ran at `-c 32768`. It is **not** a product-default 2048 official score.
- The official runner itself does not raise `n_ctx`. Some JSON files here still say `n_ctx=2048` or `n_ctx_raised=false`. Public reporting always uses the server `-c 32768`.
- Do **not** overwrite `experiments/official-local-dual-strengthen-20261126/` (product-default 2048 official P0).
- Window limits are excluded from ordinary accuracy and are never counted as correct abstentions.
- Official and no-Boost arms must not be averaged together when sample counts or task sets differ. No-Boost is a contrast, not the product score.
- Boost is an optimizer, not an interceptor. This repository ships the framework; customers bind their own model. Fate is not a base model.

## Official P0 (lifted 32768)

| Field | Official Boost | No official Boost (contrast) |
| --- | ---: | ---: |
| Ordinary (excluding window) | **30/30** | 24/30 |
| Answer / abstain | 10/10 · 20/20 | 10/10 · 14/20 |
| missing_evidence / source_conflict / similar_entity | 10/10 · 10/10 · 10/10 | 9/10 · 5/10 · 10/10 |
| Window / transport | 0 / 0 | 0 / 0 |
| Window | 00:34:11–00:56:32 | 00:57:08–00:57:46 |
| Item seconds | sum 1340.950, mean 44.698, min 26.481, max 55.895 | wall 38.155, mean 1.271 |
| LLM tokens | 530,820 (probes 506,099 + writer 24,721) | 54,662 |
| Calls | probes 180 + writer 66 | writer 30 |
| Reasons | joint_answer 10, one_or_more_facets_unverified 10, model_abstained 8, forward_signal_tie 2 | base_writer_complete 16, base_writer_abstain 14 |

Sources: `p0_official_summary.json`, `p0_noboost_summary.json`.

## Mechanistic context, needle, versioned order

| Item | Official Boost | No official Boost (contrast) |
| --- | ---: | ---: |
| Mechanistic context, all | 13/16 | 16/16 |
| Constructed window | 8/8 | 8/8 |
| Held-out grounding | 5/8 (3 should-answer misses, 0 false emissions) | 8/8, and 16/16 on the full set |
| Needle | 4/4 | 4/4 |
| Versioned order | 4/12 (mixed 2/6, reversed 2/6; 8 should-answer abstentions, 0 false emissions) | 12/12 |

Mechanistic context: 00:57:58–01:04:07. Needle / versioned order: 01:11:40–01:18:29.

Sources: `mech_summary.json`, `refs_summary.json`.

## SQuAD 2.0 official-dev subsets (not full dev / leaderboard)

| Subset | Arm | EM / F1 | Decision | HasAns | NoAns |
| --- | --- | ---: | ---: | ---: | ---: |
| first-40 | Official | 50.0 / 55.17 | 24/40 | 4/20 | 20/20 |
| first-40 | No Boost | 37.5 / 51.81 | 29/40 | 18/20 | 11/20 |
| next-40 | Official | 50.0 / 51.67 | 22/40 | 3/20 | 19/20 |
| next-40 | No Boost | 40.0 / 55.49 | 29/40 | 19/20 | 10/20 |

Windows: first official 01:04:33–01:07:02; first no-Boost 01:07:03–01:07:34; next official 01:07:34–01:10:04; next no-Boost 01:10:04–01:10:35. Window/transport 0 on all four arms.

Sources: `squad_first40_*`, `squad_next40_*`.

## P2 constructed ladder and historical 800-line corpus

Ended 14:53 (suite 01:22:19–14:53:05). Official is slower and more token-heavy.

| Item | Official Boost | No official Boost (contrast) |
| --- | --- | --- |
| Constructed ladder | **16/16** all ok, `window=False`; 4K / 8K / 16K / 32K all packed | Ordinary 9/12: 4K 4/4, 8K 4/4; 16K only `absent` passed, head/mid/tail false abstentions; 32K four items `capacity_blocked` (excluded from ordinary accuracy) |
| Historical 800 lines | scored **6/12**. `n_start` / `n_mid` / `n_end` / `para1` / `para2` / `inject_q` failed by over-abstention; `swap` / `absent` / `premise` passed as correct abstentions; `conflict` observed only | scored **3/12**; `conflict` also observed only |
| Seconds / tokens | ladder 31,119.813 s, 9,697,834 tokens; 800-line 17,369.115 s, 5,492,601 tokens | ladder 48.477 s, 224,660 tokens; 800-line 106.870 s, 297,527 tokens |

No-Boost 32K errors themselves report an available context size of 32768 tokens.

Source: `p2_historical_summary.json`.

## Official-protocol RULER subset (not the published 500-sample band average)

Ended 17:53 (15:01:20–17:53:43). Official arm `official_local_fate_verified` is the official Boost path with Fate last. “Fate subset” only means the first of 5 generated items per selected task. `qa_1` / `qa_2` were not run (official dumps missing; no substitute SQuAD/HotpotQA). 64K / 128K were not run (they exceed 32768).

| Band | Official subset (1st of 5 per selected task) | No Boost N=5 (more tasks; **not the same average**) |
| --- | --- | --- |
| 4K | scored items all 0 (10 items / 10 tasks) | 48.0 (50 items / 10 tasks) |
| 8K | scored items all 0 (5 items / 5 tasks) | 52.73 (55 items / 11 tasks) |
| 16K | scored items all 0; `niah_multikey_1` is `transport_error`, unscored | 56.0 (55 items / 11 tasks) |
| 32K | scored items all 0 (3 items / 3 tasks) | 61.58 (55 items / 11 tasks) |

Completed official items (22) all output `根据已摄入的资料无法确定。` with reason `one_or_more_facets_unverified`.

Source: `ruler_band_scores.json` (local generator paths omitted).

## LongBench v2, untruncated, paused

Paused by the user around 20:00. The log last updated 19:53:25, when official item 9 had started. Official 503-item dump was read only and is not in this repository. About 34 items fit in 32768 (the 35th scanned item had 32,837 tokens and did not fit). No-Boost arm was not started.

Completed official items (8), all `pred=None`, `ok=False`: 147.232 / 225.392 / 240.426 / 1988.491 / 1792.565 / 136.387 / 2365.832 / 132.991 s. Interrupted mid-item: `66f9625fbb02136c067c5456`. This is not a 503-item official average and not a complete fit-subset score. The pattern matches official RULER over-abstention.

Source: `longbench_v2_paused_summary.json`.

## Evidence completion and dual-strength (still hooked)

On this suite’s official P0:

- `evidence_completion` was `called` on 30/30 items; 9 selected complete evidence and suggested answering (`selected_complete_source_evidence`).
- `dual_strength_reinforcement` fired on 6 conflict items. Gold was abstain on all 6; Fate abstained on all 6. On 1 of those 6, completion had wanted to answer and Fate overrode it.

These steps do not explain RULER / LongBench over-abstention: those items typically fail verification, so dual-strength never fires. Fate still decides last.

## Not run

CRAG (CC BY-NC 4.0) and NoLiMa (Adobe Research License, excludes commercial product development) were not used as official commercial or product-development scores. `server/serve()` remains postponed. 256K does not fit on this hardware.

Raising the 2048 product-default window showed that the official path can pack longer material, including constructed 32K items, but over-abstention on items that should be answered did not go away.
