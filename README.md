# Val-Boost — Official Valhalla LLM Boost Framework

[English](README.md) | [中文](README_ZH.md) | [日本語](README_JA.md)

[![Official P0](https://img.shields.io/badge/official_P0-30%2F30-0A7A3E)](experiments/official-local-dual-strengthen-20261126/official_p0_summary.json)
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

Official evidence ingest allows 1–100 nonempty lines, each at most 500 characters. Window limits are recorded separately from ordinary accuracy and are never counted as correct abstentions. The official path does not loosen `require_complete_verification` and does not raise `n_ctx`.

## Latest official experiment (2026-11-26)

Complete official local P0 after dual-strength reinforcement was added to the path. Frozen 30-item gold (10 should-answer, 20 should-abstain). Times are **Asia/Taipei (UTC+8)**.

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

The operator bound a local model for this run. That model is **not** in this repository. Compact summaries: [experiments/official-local-dual-strengthen-20261126/](experiments/official-local-dual-strengthen-20261126/).

## Same-base contrast (not the product score)

Same bound model, same frozen gold and `score_v2` / `v2_window`, **without** official Boost (no Fate organize / verify / complete / `decide_official_output`). The writer read the 50-line passage body texts only. Window 22:10:50–22:11:28 Asia/Taipei (UTC+8).

| Arm | Ordinary | Answer | Abstain | Tokens | Mean s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Official Boost (product) | **30/30** | 10/10 | 20/20 | 354,018 | 30.376 |
| Bound model, no official Boost | 24/30 | 10/10 | 14/20 | 54,662 | 1.267 |

Gain: **+6** ordinary, all on should-abstain items (source_conflict +5, missing_evidence +1). Should-answer stayed 10/10. Official is slower and uses more tokens because Fate probes dominate. A same-day unfitted metadata arm overflowed `n_ctx=2048` on all 30 items (context-judgment evidence only; not re-run here).

The no-Boost arm is **not** the product score. hybrid.resolve() was not run: that path needs a native decode head and would not be an honest same-base contrast without changing `hybrid.resolve()`, which was left unchanged.

## Industry / suitable evals (not ordinary product scores)

| Eval | License / terms | Official-path result |
| --- | --- | --- |
| Official RULER (NVIDIA/RULER) | Apache-2.0 generator; NVIDIA marks the project research-only; official QA tasks use SQuAD / HotpotQA (not run) | No official 13-task / 4K–128K score: published bands start at 4K tokens, above the bound `n_ctx=2048`. A single 4K-scale length probe activated and completed in 32.924 s with an unverified abstention. That is **not** a RULER task score and is **not** counted as a correct abstention. |
| Official LongBench v2 (THUDM / zai-org) | Apache-2.0; per-source terms may apply; 503 items, contexts 8k–2M words | No ordinary score. Official “short” items already start at 8,474 words; 0 of 503 are ≤2048 words. Official ingest cap (100×500) blocked the attempted items (`parse_document`); official items were not reflowed or truncated. |
| CRAG | CC BY-NC 4.0 | Not run. Not used as an official commercial score. |
| NoLiMa | Adobe Research License (academic research/teaching; excludes commercial product development) | Not run. Not used as an official commercial score. |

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
