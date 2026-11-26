> **Model not shipped.** The official path binds a model that you provide (any OpenAI-compatible chat-completions endpoint). This repository does not include weights, GGUF files, llama.cpp binaries, or a default official LM.

# Official model adaptivity and binding interface

Valhalla is the body. The language model is a single replaceable attachment.
Official evidence stages that need an LM go through one interface:
`valhalla_server.model_binding`. Binding a model, switching models, and
calling the model all go through that interface. Official code does not call
llama.cpp, llama-server, or `mistral_head` directly.

A llama.cpp process may still be *one* way to host a model. It is not the
product runtime, and a chat completion is not a native Fate hidden-state
forward.

## Public interface

```python
from valhalla_server.model_binding import Binding, bind, unbind, current, status, health, complete

# Bind (process-global; one official model at a time)
bind(model="mistral-24b-valhalla-q4",
     base_url="http://127.0.0.1:18082/v1",
     protocol="openai_compatible")

current()   # Binding(...)
status()    # {model, base_url, protocol, source, bound} — no secrets
health()    # True if the bound endpoint responds
complete(messages, temperature=0, max_tokens=192, response_format=None)
token_count(text)  # optional packing helper; does not raise n_ctx
```

`protocol="openai_compatible"` is a transport name. Any server that speaks
OpenAI chat-completions can be bound (vLLM, a proxy, or other). Adding a
new backend means implementing another protocol on this same interface, not
wiring official stages to a new vendor client.

Switch models by calling `bind(...)` again, or by changing the config below
and starting a process that has not already called `bind()`.

## Config (no code change)

Preferred environment:

```
VALHALLA_MODEL=mistral-24b-valhalla-q4
VALHALLA_MODEL_BASE_URL=http://127.0.0.1:18082/v1
VALHALLA_MODEL_PROTOCOL=openai_compatible
```

Or a JSON file at `VALHALLA_MODEL_BINDING`, or `data/model_binding.json` if
present (that path is gitignored under `data/`). See
`docs/model_binding.example.json`.

Resolution, first match wins: explicit `bind()`, then `VALHALLA_MODEL` +
`VALHALLA_MODEL_BASE_URL`, then the JSON file. Older
`VALHALLA_DECODE_HEAD_*` / `VALHALLA_COMPLETION_*` / `VALHALLA_MISTRAL_*`
knobs are deprecated fallbacks only.

There is no implicit official default that points at a llama.cpp port.
Official stages require a binding.

## Built-in official model: cancelled

Boost does not ship or auto-start a built-in official LM (including the baked
vault checkpoints `valhalla-fused-v1` and `unified-core-v1`). Those may still
exist on disk as engine-body artifacts; they are not the official attached
model, they are not used by the official Fate path, and they are not deleted
by this change.

The official path requires a locally bound model via this interface
(`bind()` / `bind_local()`, or `VALHALLA_MODEL` + `VALHALLA_MODEL_BASE_URL`).
A local runner, `tools/run_local_official.py`, binds an already-running local
model, runs Fate on that binding, and does not start the HTTP gateway or a
second Fate engine.

Official HTTP `/v1/evidence/activate` and `/v1/evidence/ask` use the same
hookup: the already-bound model, with no `_materialize` / `internal.start`
of a vault or 0.5B engine. An omitted `model` field is only a workspace
label. If nothing is bound, official evidence refuses (`UnboundModelError`,
HTTP 409). It does not fall back to `internal.infer`.

`serve()` does not auto-start a baked official LM and will not purge the
default `runtime/.cache` or previously used isolated product caches.
Advertised engine passthrough routes (`/v1/infer`, `/v1/chat/completions`,
`/v1/media/*`) refuse rather than start a second model. `/v1/pipeline`
still needs an explicit `model_id` and no longer defaults to
`unified-core-v1`.

## Binding used first: Valhalla-modified 24B

```
VALHALLA_MODEL=mistral-24b-valhalla-q4
VALHALLA_MODEL_BASE_URL=http://127.0.0.1:18082/v1
```

Model: Valhalla-modified Mistral-Small-3.1-24B-Instruct-2503-Valhalla-s0.08
(alias `mistral-24b-valhalla-q4`). This does not load a second copy into
ValhallaBase, and a GGUF is not stuffed into native Qwen2 engine forward.
`n_ctx` is not raised by this interface.

## Which official stages use the bound model

Official Boost uses exactly one model: the locally bound LM. Fate is a
Boost component, not a second model, and official Fate probes run on that
same binding.

- **Fate incubate, probes, and verification signals:** `evidence.activate`
  and `evidence.ask` call `valhalla_server.bound_fate`, which scores the
  document through `model_binding.complete`. The Python Fate scheduler
  (`fate_coverage.verify`, reverse/contrast checks,
  `require_complete_verification=True`, `release_corrected`) still decides
  whether to answer and when to call the writer. This is not ValhallaBase
  hidden-state forward, and the official local entry does not materialize
  or start `valhalla-fused-v1` / `unified-core-v1`.
- **Official writer:** `evidence_completion.local_answer` / `local_judge`
  also go through `complete()` on the same binding, and only after Fate
  releases a proposal.
- **Unchanged comparison arm:** `hybrid.resolve()` is not part of the
  official path and is not modified.
