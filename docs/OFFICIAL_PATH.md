# Official local `fate_verified` path

This is the product path for local official evidence work.

## Entry

```bash
python tools/run_local_official.py --official-fate
```

Bind a model first (`valhalla_server.model_binding`). The framework does not ship a model. `--example-local-24b` only fills an example local alias and URL; it does not download weights or start a server.

Frozen P0 fixtures live at `fixtures/official-p0/`. The scorer is `tools/rescore_v2.py` (`score_v2` / `v2_window`).

## Order (after dual-strength reinforcement)

1. Provisional `verify()`.
2. Detect a divergent dual-strength pair (`divergent_dual_strength_indexes()`): two exact-identifier distinct records, no `explicit_supersession_among`.
3. `candidate_pool` + `complete()`. On conflict, both exact records are forced into the pool (`include_indexes` / method `dual_strength_signal`).
4. The bound model thinks.
5. If the two strong signals are still divergent, `apply_dual_strength_reinforcement()` runs (this is the existing `evidence_completion.complete()` path with `local_judge` and `CANONICAL_RECHECK`, not a new module).
6. Fate `decide_official_output()` last. Unverified facts are not emitted.

Boost is an optimizer, not an interceptor. Official Fate on the bound model is chat-scored (`bound_fate`), not a native hidden-state Fate forward.

## Invariants

- `require_complete_verification` stays on.
- `n_ctx` is not raised by the official runner. Product default remains the operator's bound window (the published default official P0 used 2048). A later lifted-limits suite used an operator-started server at `-c 32768`; those scores are not product-default 2048 official scores. Some run JSON files still say `n_ctx=2048` / `n_ctx_raised=false`; public reporting follows the actual server `-c`.
- Official ingest: 1–100 nonempty lines, each at most 500 characters (`parse_document`).
- Window limits are recorded separately from ordinary accuracy and are never counted as correct abstentions.
- Official and no-Boost arms must not be averaged together when sample counts or task sets differ.
- Do not present unofficial intermediate scores as the product score.

## Latest official suites

- **Lifted-limits, server `-c 32768` (2026-11-27, Asia/Taipei UTC+8):** [../experiments/official-unbounded-context-20261126/](../experiments/official-unbounded-context-20261126/) and [EXPERIMENTS.md](EXPERIMENTS.md). Official P0 30/30, but this is not the product-default 2048 official score. Raising the window let the official path pack constructed 32K items; over-abstention on items that should be answered did not go away (RULER official scored items all 0; LongBench v2 paused after 8 official items, all `pred=None`).
- **Product-default official local P0, `n_ctx=2048` (2026-11-26):** [../experiments/official-local-dual-strengthen-20261126/](../experiments/official-local-dual-strengthen-20261126/). Official local P0: 30/30 (10/10 + 20/20), window 0, 6 dual-strength reinforcements, 2026-11-26 21:36:32–21:51:43 Asia/Taipei (UTC+8). That directory was not overwritten.
