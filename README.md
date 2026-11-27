# Val-Boost — Official Valhalla LLM Boost Framework

[English](README.md) | [中文](README_ZH.md) | [日本語](README_JA.md)

[![Official P0](https://img.shields.io/badge/official_P0-30%2F30-0A7A3E)](experiments/official-local-dual-strengthen-20261126/official_p0_summary.json)
[![Lifted limits](https://img.shields.io/badge/lifted_limits-n_ctx%3D32768-2F6FED)](experiments/official-unbounded-context-20261126/)
[![Model weights](https://img.shields.io/badge/model_weights-not_shipped-555555)](#the-model-is-not-shipped)
[![Official policy](https://img.shields.io/badge/official_policy-fate__verified-2F6FED)](docs/OFFICIAL_PATH.md)

Boost is a local evidence framework: it organizes ingested records, lets a **bound model that you provide** think, reinforces the evidence when two strong signals disagree, and lets **Fate decide the official output last**. Unverified facts are not emitted.

This repository is **framework only**. It is not a language model, and Fate is not a base model.

## The model is not shipped

- This repository does **not** include a 24B (or any) model, GGUF or other weights, llama.cpp binaries, model archives, or LFS pointers to a bound checkpoint.
- You bind your own OpenAI-compatible chat-completions endpoint. See [docs/MODEL_BINDING.md](docs/MODEL_BINDING.md) and `.env.example`.
- Official Fate scoring on the bound model is **chat-scored** (`bound_fate`). It is not a native hidden-state Fate forward through the bound model.

## Official path

Entry (after you bind a local model):

```bash
python tools/run_local_official.py --official-fate
```

The example helper `--example-local-24b` only fills a local bind alias and URL. It does not download or start a model.

```mermaid
flowchart TD
  A["1. Provisional verify()"] --> B["2. Detect a divergent dual-strength pair"]
  B --> C["3. candidate_pool + complete()<br/>both exact records enter the pool when they conflict"]
  C --> D["4. Bound model thinks"]
  D --> E{"5. Two strong signals still disagree?"}
  E -->|Yes| F["apply_dual_strength_reinforcement()"]
  E -->|No| G["6. Fate decide_official_output() last"]
  F --> G
```

Boost is an optimizer, not an interceptor: the bound model still thinks; Fate still decides last.

Official evidence ingest allows 1–100 nonempty lines, each at most 500 characters. Window limits are recorded separately from ordinary accuracy and are never counted as correct abstentions. The official path does not loosen `require_complete_verification`. The official runner does not raise `n_ctx`; the product-default official P0 used a 2048-token bind. A later lifted-limits suite used an operator-started server at `-c 32768` — those scores are not product-default 2048 official scores.

## Latest experiment: lifted limits at server `-c 32768` (2026-11-27)

> **Not the product-default 2048 official score.** Some JSON files still say `n_ctx=2048` or `n_ctx_raised=false`. Public reporting always uses the bound server `-c 32768`. Official and no-Boost arms must not be mixed into one average when sample counts or task sets differ.

Times are **Asia/Taipei (UTC+8)**. Full tables: [experiments/official-unbounded-context-20261126/](experiments/official-unbounded-context-20261126/) and [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md). The operator bound a local model for this run; that model is **not** in this repository.

```mermaid
flowchart LR
  A["Server -c 32768"] --> B["Official path packs constructed 32K"]
  A --> C["Official P0 still 30/30"]
  A --> D["Over-abstention remains"]
  D --> E["RULER official scored items = 0"]
  D --> F["LongBench: 8 official items, no option"]
```

| Item | Official Boost | No official Boost (contrast, not the product score) |
| --- | --- | --- |
| Official P0 | **30/30** (10/10 + 20/20), window 0 | 24/30 (10/10 + 14/20) |
| Mechanistic window / held-out grounding | 8/8 · 5/8 (3 should-answer misses, 0 false emissions) | 8/8 · 8/8 (16/16 overall) |
| Needle | 4/4 | 4/4 |
| Versioned order | 4/12 (mixed 2/6, reversed 2/6; 8 should-answer abstentions, 0 false emissions) | 12/12 |
| SQuAD first-40 EM/F1 · decision | 50.0/55.17 · 24/40 (HasAns 4/20, NoAns 20/20) | 37.5/51.81 · 29/40 |
| SQuAD next-40 EM/F1 · decision | 50.0/51.67 · 22/40 (3/20 + 19/20) | 40.0/55.49 · 29/40 |
| P2 constructed ladder (ended 14:53) | **16/16** all ok, `window=False`; 4K/8K/16K/32K all packed | ordinary 9/12: 4K 4/4, 8K 4/4; 16K only absent passed; 32K four `capacity_blocked`, excluded |
| Historical 800 lines | scored 6/12 (over-abstention on needles/paraphrase/injection; correct abstain on swap/absent/premise; conflict observed only) | scored 3/12 |
| Official-protocol RULER subset (ended 17:53; **not** the published 500-sample band average) | scored items all 0 at 4K/8K/16K/32K; 16K `niah_multikey_1` is `transport_error`, unscored. `qa_1`/`qa_2` not run. 64K/128K not run | N=5, more tasks, **not the same average**: 4K 48.0 (50), 8K 52.73 (55), 16K 56.0 (55), 32K 61.58 (55) |
| LongBench v2, untruncated | Paused around 20:00. About 34 of 503 official items fit 32768. 8 official items completed, all `pred=None` / `ok=False`. Item 9 interrupted. Not a 503-item average | arm not started |

SQuAD numbers are subset scores, not full official-dev or leaderboard scores. Official P0 tokens 530,820 vs no-Boost 54,662; official is slower. Evidence completion was called on 30/30 official P0 items (9 suggested answering). Dual-strength fired on 6 gold-abstain conflicts; Fate abstained on all 6 (one completion suggestion overridden). Those hooks do not explain RULER/LongBench over-abstention.

Raising the 2048 window showed that the official path can pack longer material, including constructed 32K items, but over-abstention on items that should be answered did not go away.

CRAG (CC BY-NC 4.0) and NoLiMa (Adobe Research License, excludes commercial product development) were not run as official commercial or product-development scores. `server/serve()` remains postponed. 256K does not fit this hardware.

## Product-default official P0 (2026-11-26, `n_ctx=2048`)

This directory was **not** overwritten: [experiments/official-local-dual-strengthen-20261126/](experiments/official-local-dual-strengthen-20261126/). Frozen 30-item gold (10 should-answer, 20 should-abstain). Times are **Asia/Taipei (UTC+8)**.

| Item | Official result |
| --- | --- |
| Score (ordinary, excluding window) | **30/30** (10/10 answer, 20/20 abstain) |
| Window limits / transport errors | 0 / 0 |
| Categories | missing_evidence 10/10, source_conflict 10/10, similar_entity 10/10 |
| Official reasons | joint_answer 10, one_or_more_facets_unverified 12, model_abstained 8 |
| Dual-strength reinforcements | 6 (Fate still decided last; unverified proposals were not emitted) |
| Run window | 21:36:32–21:51:43 |
| Item latency | sum 911.268 s, mean 30.376 s, min 18.847 s, max 38.095 s |
| LLM tokens | 354,018 total (prompt 312,481 + completion 41,537) |
| Token split | Fate probes 284 calls / 329,910 tokens; writer 66 calls / 24,108 tokens |

Same bound-model contrast (not the product score): official 30/30 vs no-Boost 24/30 (abstain 20/20 vs 14/20). Gain +6, all should-abstain. `hybrid.resolve()` was not run and was not modified. The 32768 P0 is also 30/30, but latency, tokens, and reasons differ; do not report it as this 2048 score.

## Quick start

1. Install Python dependencies: `pip install -r requirements.txt`
2. Start **your** OpenAI-compatible server and bind it:

```bash
export VALHALLA_MODEL=your-model-id
export VALHALLA_MODEL_BASE_URL=http://127.0.0.1:18082/v1
export VALHALLA_MODEL_PROTOCOL=openai_compatible
```

3. Run the official local path on the frozen P0 fixtures:

```bash
python tools/run_local_official.py --official-fate
```

4. Unit tests (no model required for the majority of checks):

```bash
python -m pytest tests/unit -q
```

## Repository layout

```
valhalla_server/     Official Boost package (fate_verified path)
tools/               run_local_official.py and the frozen P0 scorer
tests/unit/          Unit tests for the official evidence path
fixtures/official-p0/ Frozen P0 questions, corpus, and gold
docs/                Binding and official-path documentation
experiments/         Concise official run summaries (JSON/CSV), not raw traces
```

Not in this repository: model weights, caches, `.env` secrets, the private Valhalla engine, or huge raw output trees.

## License

See [LICENSE](LICENSE). Copyright (c) 2026 Rogue Intelligence INC. All rights reserved.
