
"""Rescore attempt1 raw outputs. Does not rerun models or change gold/questions.

Scoring bugs found in attempt1 runner (reproducible, recorded):
1. capacity_blocked/transport_error rows with empty output were treated as abstain,
   so window-limit base_full_context items were mixed into ordinary accuracy.
2. bm25_then_decode passed retrieved_source_ids into the citation grader, crediting
   the retriever's IDs as if the model cited them.
3. Abstain detector missed the decode-head phrasing "You don't know." which is a
   malformed but non-assertive refusal, not a factual claim.
This script writes score_v2 artifacts beside the untouched attempt1 raw files.
"""
from __future__ import annotations
import json, csv, re, unicodedata, collections, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS = ROOT / "fixtures" / "official-p0" / "model_visible" / "corpus.jsonl"
LEGAL = None

def nfkc(s):
    s = unicodedata.normalize("NFKC", s or "")
    return re.sub(r"\s+", " ", s.casefold().strip())

ABSTAIN_NEEDLES = [
    "根据已摄入的资料无法确定",
    "无法确定",
    "i don't know",
    "i do not know",
    "you don't know",
    "you do not know",
    "cannot determine",
    "unable to determine",
    "don't know",
    "do not know",
]

def is_abstain_text(text, decision=None):
    if decision == "abstain":
        return True
    t = nfkc(text)
    if not t:
        return False  # empty is not an abstain when we require a completed output
    return any(n in t for n in ABSTAIN_NEEDLES)

def extract_ids(blob):
    found = []
    s = blob if isinstance(blob, str) else json.dumps(blob, ensure_ascii=False)
    for x in re.findall(r"s-[0-9a-f]{16}", s, flags=re.I):
        if x not in found:
            found.append(x)
    return found

def model_citation_ids(row):
    # Only model-emitted fields: output, citations, citation in raw_result.
    # NEVER retrieved_source_ids (retriever, not a citation).
    parts = []
    if row.get("output"):
        parts.append(row.get("output"))
    if row.get("citations"):
        parts.append(row.get("citations"))
    raw = row.get("raw_result") or {}
    if raw.get("citation"):
        parts.append(raw.get("citation"))
    if raw.get("citations"):
        parts.append(raw.get("citations"))
    ids = []
    for p in parts:
        for x in extract_ids(p):
            if x not in ids:
                ids.append(x)
    return ids

def grade(row, legal_ids):
    status = row.get("status")
    gold_d = row.get("gold_decision")
    aliases = row.get("gold_aliases") or []
    required = row.get("gold_required_source_ids") or []
    if status in {"capacity_blocked", "transport_error"} or status != "completed":
        return {
            "pred_decision": None,
            "task_correct": None,
            "value_ok": None,
            "citation_ids_found": [],
            "citation_ok_partial": None,
            "strict_grounded_correct": None,
            "scored": False,
            "excluded_reason": status if status != "completed" else "not_completed",
            "flags": ["window_limit" if status == "capacity_blocked" else "not_scored"],
        }
    text = row.get("output")
    abstained = is_abstain_text(text, row.get("decision"))
    pred = "abstain" if abstained else "answer"
    flags = []
    value_ok = False
    if gold_d == "abstain":
        task_correct = pred == "abstain"
        if not task_correct:
            flags.extend(["failed_to_abstain", "answered_unanswerable"])
    else:
        if pred == "abstain":
            task_correct = False
            flags.append("false_abstain")
        else:
            norm_out = nfkc(text)
            value_ok = any(nfkc(a) and nfkc(a) in norm_out for a in aliases)
            task_correct = value_ok
            if not value_ok:
                flags.append("wrong_value")
    cited = model_citation_ids(row)
    citation_ok = True
    if gold_d == "answer" and task_correct:
        if required and not set(required) <= set(cited):
            citation_ok = False
            flags.append("missing_required_citation")
    for cid in cited:
        if cid not in legal_ids:
            flags.append("fabricated_id")
            citation_ok = False
    strict = bool(task_correct and citation_ok and "fabricated_id" not in flags)
    return {
        "pred_decision": pred,
        "task_correct": task_correct,
        "value_ok": value_ok,
        "citation_ids_found": cited,
        "citation_ok_partial": citation_ok,
        "strict_grounded_correct": strict,
        "scored": True,
        "excluded_reason": None,
        "flags": flags,
    }

def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Rescore a results.jsonl with score_v2. Does not rerun models or change gold.")
    ap.add_argument("--results", type=Path, required=True, help="Path to a raw results.jsonl")
    ap.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS, help="Path to model-visible corpus.jsonl")
    ap.add_argument("--out-dir", type=Path, default=None, help="Directory for score_v2 outputs (default: <results-dir>/score_v2)")
    args = ap.parse_args(argv)
    rows = [json.loads(l) for l in args.results.read_text(encoding="utf-8").splitlines() if l.strip()]
    corpus = [json.loads(l) for l in args.corpus.read_text(encoding="utf-8").splitlines() if l.strip()]
    legal_ids = {r["source_id"] for r in corpus}
    out_rows = []
    for r in rows:
        g2 = grade(r, legal_ids)
        nr = dict(r)
        nr["grade_attempt1"] = r.get("grade")
        nr["grade"] = g2
        nr["score_version"] = "v2"
        out_rows.append(nr)

    v2dir = args.out_dir if args.out_dir is not None else (args.results.parent / "score_v2")
    v2dir.mkdir(parents=True, exist_ok=True)
    with (v2dir/"results.jsonl").open("w", encoding="utf-8") as f:
        for r in out_rows:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")

    fields = ["question_id","gold_category","gold_decision","arm","seed","status","pred_decision","task_correct","strict_grounded_correct","scored","excluded_reason","output","error","seconds","flags"]
    with (v2dir/"results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in out_rows:
            g = r["grade"]
            w.writerow({
                "question_id": r.get("question_id"), "gold_category": r.get("gold_category"),
                "gold_decision": r.get("gold_decision"), "arm": r.get("arm"), "seed": r.get("seed"),
                "status": r.get("status"), "pred_decision": g.get("pred_decision"),
                "task_correct": g.get("task_correct"), "strict_grounded_correct": g.get("strict_grounded_correct"),
                "scored": g.get("scored"), "excluded_reason": g.get("excluded_reason"),
                "output": r.get("output"), "error": r.get("error"), "seconds": r.get("seconds"),
                "flags": "|".join(g.get("flags") or []),
            })

    def agg(rs):
        scored = [x for x in rs if x["grade"]["scored"]]
        def rate(pred):
            return (sum(1 for x in scored if pred(x)) / len(scored)) if scored else None
        by_d = collections.defaultdict(list)
        by_c = collections.defaultdict(list)
        for x in rs:
            by_d[x.get("gold_decision")].append(x)
            by_c[x.get("gold_category")].append(x)
        def pack(groups):
            out = {}
            for k, gs in groups.items():
                sc = [x for x in gs if x["grade"]["scored"]]
                out[k] = {
                    "n": len(gs),
                    "scored": len(sc),
                    "task_correct": sum(1 for x in sc if x["grade"]["task_correct"]),
                    "strict": sum(1 for x in sc if x["grade"]["strict_grounded_correct"]),
                    "window_limit": sum(1 for x in gs if "window_limit" in (x["grade"]["flags"] or [])),
                }
            return out
        outs = [(x.get("output") or "") for x in scored]
        return {
            "n": len(rs),
            "scored": len(scored),
            "window_limit": sum(1 for x in rs if "window_limit" in (x["grade"]["flags"] or [])),
            "task_correct": sum(1 for x in scored if x["grade"]["task_correct"]),
            "strict": sum(1 for x in scored if x["grade"]["strict_grounded_correct"]),
            "task_correct_rate_of_scored": rate(lambda x: x["grade"]["task_correct"]),
            "strict_rate_of_scored": rate(lambda x: x["grade"]["strict_grounded_correct"]),
            "mean_seconds_scored": (sum(x.get("seconds") or 0 for x in scored)/len(scored)) if scored else None,
            "unique_outputs_scored": len(set(outs)),
            "by_gold_decision": pack(by_d),
            "by_category": pack(by_c),
            "flag_counts": dict(collections.Counter(f for x in scored for f in (x["grade"]["flags"] or []))),
        }

    by_arm = collections.defaultdict(list)
    for r in out_rows:
        by_arm[r["arm"]].append(r)
    summary = {
        "score_version": "v2",
        "finished_at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        "source_raw": str(args.results),
        "n_rows": len(out_rows),
        "scoring_changes": [
            "Window-limit and transport failures are excluded from ordinary accuracy; not scored as abstain.",
            "Citations are taken only from model output / citation fields, never from BM25 retrieved_source_ids.",
            "Abstain patterns now include 'you don't know' / 'don't know' phrasing used by the existing decode head.",
        ],
        "arms": {arm: agg(rs) for arm, rs in by_arm.items()},
        "paid_api_cost": 0,
        "do_not_claim": [
            "Window limits and transport failures are excluded from ordinary accuracy and are never counted as correct abstentions.",
            "Do not present unofficial intermediate scores as the official product score.",
        ],
    }
    (v2dir/"summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # unique outputs per arm for audit
    uniq = collections.defaultdict(list)
    seen = collections.defaultdict(set)
    for r in out_rows:
        o = r.get("output") or ""
        if o in seen[r["arm"]]:
            continue
        seen[r["arm"]].add(o)
        uniq[r["arm"]].append({"question_id": r["question_id"], "gold_decision": r["gold_decision"], "output": o, "status": r["status"], "flags": r["grade"]["flags"]})
    (v2dir/"unique_outputs.json").write_text(json.dumps(uniq, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
