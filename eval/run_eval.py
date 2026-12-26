#!/usr/bin/env python3
"""Evaluation harness for قولها بكلامك.

Runs the real engine over the hand-labelled set in data/eval_set.jsonl, fits the
two decision thresholds on a calibration split, and reports honest numbers on
the held-out split.

    python eval/run_eval.py --embedder auto     # or: lexical / onnx
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import Engine, load_embedder                      # noqa: E402
from engine.diagnose import CORRECT, decide                    # noqa: E402
from engine.text import tokens                                 # noqa: E402

EVAL_PATH = ROOT / "data" / "eval_set.jsonl"
TAU_GRID = [round(0.05 + 0.02 * i, 2) for i in range(46)]       # 0.05 .. 0.95
TAU_CORRECT_GRID = [round(0.20 + 0.02 * i, 2) for i in range(38)]  # 0.20 .. 0.94
MARGIN_GRID = [0.0, 0.01, 0.02, 0.03, 0.05]
PENALTY_WRONG_CONFIDENT = 2.0   # a confident wrong diagnosis is the worst error
PENALTY_MISS = 0.25             # abstaining on a real misconception costs less


def load_items() -> list[dict]:
    return [json.loads(line) for line in EVAL_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]


def split_items(items: list[dict], seed: int) -> tuple[list[dict], list[dict]]:
    ordered = sorted(items, key=lambda r: r["id"])
    rng = random.Random(seed)
    rng.shuffle(ordered)
    half = len(ordered) // 2
    return ordered[:half], ordered[half:]


def score_all(engine: Engine, items: list[dict]) -> dict[str, list]:
    return {it["id"]: engine.index(it["concept_id"]).score(it["text"]) for it in items}


def predict(scores_by_item: dict, item: dict, tau: float, tau_correct: float, margin: float):
    scores = scores_by_item[item["id"]]
    outcome, class_id, reason = decide(scores, tau, tau_correct, margin,
                                       len(tokens(item["text"])))
    return outcome, class_id, reason


def evaluate(items: list[dict], scores_by_item: dict, tau: float, tau_correct: float,
             margin: float) -> dict:
    rows, right, wrong_confident, miss = [], 0, 0, 0
    for it in items:
        outcome, class_id, reason = predict(scores_by_item, it, tau, tau_correct, margin)
        pred = class_id if outcome != "abstain" else "ABSTAIN"
        gold = it["gold"]
        # A correct explanation is expected to reach the CORRECT class; a vague or
        # off-topic answer is expected to be abstained on. Anything else is an error.
        expected = (CORRECT if it["kind"] == "correct" else "ABSTAIN") if gold == "NONE" else gold
        ok = pred == expected
        right += ok
        if outcome in ("misconception", "correct") and pred != expected:
            wrong_confident += 1
        if outcome == "abstain" and gold != "NONE":
            miss += 1
        rows.append({
            "id": it["id"], "concept_id": it["concept_id"], "kind": it["kind"],
            "gold": gold, "pred": pred, "outcome": outcome, "reason": reason,
            "score": round(scores_by_item[it["id"]][0].score, 4) if scores_by_item[it["id"]] else 0.0,
            "text": it["text"], "ok": bool(ok),
        })
    confident = [r for r in rows if r["outcome"] in ("misconception", "correct")]
    confident_right = sum(1 for r in confident if r["ok"])
    n = len(items)
    by_kind = defaultdict(lambda: [0, 0])
    for r in rows:
        by_kind[r["kind"]][1] += 1
        by_kind[r["kind"]][0] += int(r["ok"])
    per_concept = defaultdict(lambda: [0, 0])
    for r in rows:
        per_concept[r["concept_id"]][1] += 1
        per_concept[r["concept_id"]][0] += int(r["ok"])
    gold_classes = [r["gold"] for r in rows if r["gold"] not in ("NONE",)]
    recall = {}
    for g in sorted(set(gold_classes)):
        hits = sum(1 for r in rows if r["gold"] == g and r["pred"] == g)
        recall[g] = {"hits": hits, "support": sum(1 for r in rows if r["gold"] == g)}
    return {
        "n": n,
        "accuracy": round(right / n, 4),
        "right": right,
        "wrong_confident": wrong_confident,
        "miss_abstain": miss,
        "n_confident": len(confident),
        "confident_right": confident_right,
        "precision_confident": round(confident_right / len(confident), 4) if confident else 0.0,
        "abstain_rate": round(sum(1 for r in rows if r["outcome"] == "abstain") / n, 4),
        "by_kind": {k: {"correct": v[0], "n": v[1], "acc": round(v[0] / v[1], 3)} for k, v in by_kind.items()},
        "per_concept": {k: {"correct": v[0], "n": v[1], "acc": round(v[0] / v[1], 3)} for k, v in per_concept.items()},
        "per_class_recall": recall,
        "rows": rows,
    }


def objective(metrics: dict) -> float:
    return (metrics["right"]
            - PENALTY_WRONG_CONFIDENT * metrics["wrong_confident"]
            - PENALTY_MISS * metrics["miss_abstain"])


TARGET_PRECISION = 0.90


def calibrate(items: list[dict], scores_by_item: dict,
              target_precision: float = TARGET_PRECISION) -> tuple[float, float, float, dict]:
    """Precision-first threshold fit.

    The product promise is "never invent a misconception you cannot see", so the
    thresholds are chosen to keep at least `target_precision` of *confident*
    diagnoses correct on the calibration half. Among all settings that meet that
    bar, take the one that diagnoses the most items correctly (coverage).
    """
    grid = []
    for tau in TAU_GRID:
        for tau_correct in TAU_CORRECT_GRID:
            for margin in MARGIN_GRID:
                m = evaluate(items, scores_by_item, tau, tau_correct, margin)
                grid.append((m["precision_confident"], m["confident_right"], m["n_confident"],
                             tau, tau_correct, margin, m))
    ok = [g for g in grid if g[0] >= target_precision and g[1] > 0]
    if not ok:  # nothing reaches the bar: fall back to the most precise setting
        ok = sorted(grid, key=lambda g: (-g[0], -g[1]))[:1]
    # most correct confident diagnoses, then highest precision, then the lowest bars
    best = max(ok, key=lambda g: (g[1], g[0], -g[3] - g[4] - g[5]))
    _, _, _, tau, tau_correct, margin, m = best
    return tau, tau_correct, margin, m


def fmt_table(metrics: dict) -> str:
    lines = [f"- items: {metrics['n']}",
             f"- accuracy (right outcome): **{metrics['accuracy']:.1%}** ({metrics['right']}/{metrics['n']})",
             f"- confident but wrong diagnosis: {metrics['wrong_confident']}",
             f"- abstained on a real misconception: {metrics['miss_abstain']}",
             f"- abstention rate: {metrics['abstain_rate']:.1%}",
             f"- precision of confident diagnoses: **{metrics['precision_confident']:.1%}** "
             f"({metrics['confident_right']}/{metrics['n_confident']})",
             "",
             "| kind of item | correct | n | accuracy |",
             "| --- | --- | --- | --- |"]
    for k in ("misconception", "correct", "vague"):
        if k in metrics["by_kind"]:
            v = metrics["by_kind"][k]
            lines.append(f"| {k} | {v['correct']} | {v['n']} | {v['acc']:.0%} |")
    lines += ["", "| concept | correct | n | accuracy |", "| --- | --- | --- | --- |"]
    for k, v in metrics["per_concept"].items():
        lines.append(f"| {k} | {v['correct']} | {v['n']} | {v['acc']:.0%} |")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--embedder", default="auto", choices=["auto", "onnx", "lexical"])
    ap.add_argument("--download", action="store_true", help="allow the one-time model download")
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--agg", default="max", choices=["max", "top2mean"])
    ap.add_argument("--no-wrong-idea", action="store_true")
    args = ap.parse_args()

    emb = load_embedder(args.embedder, allow_download=args.download)
    engine = Engine(embedder=emb, agg=args.agg, use_wrong_idea=not args.no_wrong_idea)
    backend = "embedding" if emb else "lexical"
    items = load_items()
    calib_items, report_items = split_items(items, args.seed)
    print(f"engine={engine.engine_name} backend={backend} "
          f"items={len(items)} calib={len(calib_items)} report={len(report_items)}")

    scored = score_all(engine, items)
    tau, tau_correct, margin, calib_m = calibrate(calib_items, scored)
    report_m = evaluate(report_items, scored, tau, tau_correct, margin)
    full_m = evaluate(items, scored, tau, tau_correct, margin)

    print(f"\nfitted thresholds: tau={tau} tau_correct={tau_correct} margin={margin} "
          f"(calibration precision={calib_m['precision_confident']:.2f} on {calib_m['n_confident']} confident diagnoses)")
    print("\n== calibration split ==\n" + fmt_table(calib_m))
    print("\n== held-out report split ==\n" + fmt_table(report_m))
    print("\n== full set (in-sample, for reference only) ==\n" + fmt_table(full_m))

    out = {
        "backend": backend,
        "config": {"agg": args.agg, "use_wrong_idea": not args.no_wrong_idea},
        "engine": engine.engine_name,
        "seed": args.seed,
        "thresholds": {"tau": tau, "tau_correct": tau_correct, "margin": margin},
        "objective": objective(calib_m),
        "calibration": {k: v for k, v in calib_m.items() if k != "rows"},
        "report": {k: v for k, v in report_m.items() if k != "rows"},
        "full": {k: v for k, v in full_m.items() if k != "rows"},
        "report_rows": report_m["rows"],
        "full_rows": full_m["rows"],
    }
    path = Path(args.json_out) if args.json_out else ROOT / "eval" / f"results_{backend}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nwrote {path}")


if __name__ == "__main__":
    main()
