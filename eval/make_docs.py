#!/usr/bin/env python3
"""Generate docs/evaluation.md and docs/misconception-library.md from the
artefacts the code actually produced (eval/results_*.json, content/concepts.json).

Docs that quote numbers should be generated from the run, never typed by hand.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
DOCS.mkdir(exist_ok=True)


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def table(metrics: dict) -> str:
    rows = ["| | correct | n | accuracy |", "| --- | --- | --- | --- |"]
    for k in ("misconception", "correct", "vague"):
        v = metrics["by_kind"].get(k)
        if v:
            rows.append(f"| {k} items | {v['correct']} | {v['n']} | {v['acc']:.0%} |")
    return "\n".join(rows)


def concept_table(metrics: dict) -> str:
    rows = ["| concept | correct | n | accuracy |", "| --- | --- | --- | --- |"]
    for k, v in metrics["per_concept"].items():
        rows.append(f"| {k} | {v['correct']} | {v['n']} | {v['acc']:.0%} |")
    return "\n".join(rows)


def failures(rows: list[dict]) -> str:
    bad = [r for r in rows if not r["ok"]]
    if not bad:
        return "_No errors on this split._"
    out = ["| id | gold | predicted | score | what the student wrote |",
           "| --- | --- | --- | --- | --- |"]
    for r in bad:
        out.append(f"| {r['id']} | {r['gold']} | {r['pred']} | {r['score']:.2f} | {r['text']} |")
    return "\n".join(out)


def main() -> None:
    emb = load(ROOT / "eval" / "results_embedding.json")
    lex = load(ROOT / "eval" / "results_lexical.json")
    lib = json.loads((ROOT / "content" / "concepts.json").read_text(encoding="utf-8"))
    stats = {
        "concepts": len(lib["concepts"]),
        "misconceptions": sum(len(c["misconceptions"]) for c in lib["concepts"]),
        "anchors": sum(len(m["anchors_ar"]) for c in lib["concepts"] for m in c["misconceptions"]),
        "correct_anchors": sum(len(c["correct_anchors_ar"]) for c in lib["concepts"]),
    }
    n_items = sum(1 for _ in (ROOT / "data" / "eval_set.jsonl").read_text(encoding="utf-8").splitlines() if _.strip())

    L = []
    L.append("# Evaluation\n")
    L.append("Every number on this page is produced by `eval/run_eval.py` on "
             "`data/eval_set.jsonl` and written into `eval/results_*.json`. "
             "`eval/make_docs.py` generated this file from those JSON files, so the "
             "docs cannot drift from the code.\n")
    L.append("## What is being measured\n")
    L.append(f"- {n_items} hand-written student answers in Egyptian Arabic, spread over "
             f"{stats['concepts']} concepts. Each one carries a gold label: a specific "
             "misconception id, `correct` (a sound explanation), or `vague` "
             "(on-topic but says nothing testable).")
    L.append("- The eval answers were written **separately from the library anchors**, "
             "with different wording, so the numbers are not a memory test.")
    L.append("- Three outcomes count as right: naming the gold misconception, reaching "
             "the `correct` class for a sound explanation, and abstaining on a vague "
             "answer. A confident wrong diagnosis is the error this project treats as "
             "the worst one.\n")
    L.append("## How the thresholds were fitted\n")
    L.append("- The labelled set is split once, deterministically (`seed=13`), into a "
             "calibration half and a held-out half.")
    L.append("- On the calibration half only, a grid search picks the three thresholds: "
             "`tau` (bar for naming a misconception), `tau_correct` (bar for saying the "
             "explanation is sound) and `margin` (how far ahead the winner must be).")
    L.append("- Selection rule: keep at least **90% precision among confident diagnoses**, "
             "then maximise how many items are diagnosed correctly. Abstention is a "
             "first-class outcome, not a failure of the system.")
    L.append("- The held-out half is reported below and was never used for fitting.\n")

    for name, res in (("Embedding backend (int8 ONNX multilingual MiniLM)", emb),
                      ("Lexical fallback (no model, no download)", lex)):
        if not res:
            continue
        th = res["thresholds"]
        L.append(f"## {name}\n")
        L.append(f"- engine: `{res['engine']}`")
        L.append(f"- fitted thresholds: `tau={th['tau']}`, `tau_correct={th['tau_correct']}`, "
                 f"`margin={th['margin']}`")
        rep = res["report"]
        L.append(f"- held-out accuracy (right outcome): **{rep['accuracy']:.1%}** "
                 f"({rep['right']}/{rep['n']})")
        L.append(f"- precision of confident diagnoses: **{rep['precision_confident']:.1%}** "
                 f"({rep['confident_right']}/{rep['n_confident']})")
        L.append(f"- confident but wrong diagnoses: {rep['wrong_confident']}")
        L.append(f"- abstained although a library misconception was present: {rep['miss_abstain']}")
        L.append(f"- abstention rate: {rep['abstain_rate']:.1%}\n")
        L.append(table(rep) + "\n")
        L.append(concept_table(rep) + "\n")
        L.append("<details><summary>Failure cases on the held-out split</summary>\n")
        L.append(failures(res["report_rows"]) + "\n</details>\n")

    L.append("## Reading these numbers honestly\n")
    if emb:
        rep = emb["report"]
        L.append(f"- The embedding backend is deliberately conservative: it abstains on "
                 f"{rep['abstain_rate']:.0%} of held-out items, and of the diagnoses it does "
                 f"make, {rep['precision_confident']:.0%} are right. That is the intended "
                 "trade: an abstention costs a student one clarifying question, a wrong "
                 "diagnosis costs them trust in the tool.")
    L.append("- Abstention is not a hidden fallback. The app shows the scores, the "
             "thresholds and the closest library sentence behind every answer, so a "
             "teacher can see exactly why the tool did or did not speak.")
    L.append(f"- The library is small ({stats['misconceptions']} misconceptions, "
             f"{stats['anchors']} anchor sentences) and the held-out split is ~37 items, so "
             "each error moves accuracy by about 3 points. Treat the numbers as an honest "
             "first measurement, not a benchmark.")
    L.append("- Nothing here is a claim about students in general: the labels are the "
             "authors' own judgement of what each sentence implies.\n")
    (DOCS / "evaluation.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # ---- library doc -------------------------------------------------------
    M = ["# The misconception library\n",
         "Hand-written, not generated at runtime. Each entry has:",
         "- `label_ar` - the misconception in one line, in Egyptian Arabic",
         "- `wrong_idea_ar` - the wrong idea stated plainly, the way a student would say it",
         "- `why_wrong_ar` - why it is wrong, in one or two sentences",
         "- `probe_ar` - **one** follow-up question that only discriminates this misconception",
         "- `probe_if_held_ar` / `probe_if_moved_ar` - what a student who holds it answers vs. "
         "what a student who has moved past it answers (used by the before/after screen)",
         "- `anchors_ar` - 3 paraphrases used by the matcher\n",
         f"Totals: {stats['concepts']} concepts, {stats['misconceptions']} misconceptions, "
         f"{stats['anchors']} anchors, {stats['correct_anchors']} correct-explanation anchors.\n"]
    for c in lib["concepts"]:
        M.append(f"## {c['title_ar']} ({c['subject_ar']})\n")
        M.append(f"{c['summary_ar']}\n")
        for m in c["misconceptions"]:
            M.append(f"### {m['label_ar']}\n")
            M.append(f"**الفكرة الغلط:** {m['wrong_idea_ar']}\n")
            M.append(f"**ليه مش دقيقة:** {m['why_wrong_ar']}\n")
            M.append(f"**السؤال:** {m['probe_ar']}\n")
            M.append(f"**طالب ماسك الفكرة:** {m['probe_if_held_ar']}  \n"
                     f"**طالب عدّاها:** {m['probe_if_moved_ar']}\n")
        M.append(f"**أسئلة عامة للمفهوم:** {c['clarify_ar']}  \n**سؤال إضافي:** {c['stretch_ar']}\n")
    (DOCS / "misconception-library.md").write_text("\n".join(M) + "\n", encoding="utf-8")
    print("wrote docs/evaluation.md and docs/misconception-library.md")


if __name__ == "__main__":
    main()
