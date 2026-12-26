# قولها بكلامك · Explain It Back (Arabic first)

A local, offline, zero-budget learning tool that finds the **misconception behind a
student's explanation** instead of marking it right or wrong.

The student picks a concept, explains it in their own words in Egyptian Arabic, and
the tool answers with three things:

1. **the specific misconception** that the explanation implies, named in plain Arabic;
2. **one follow-up question** that discriminates exactly that misconception;
3. after the student explains again, **a before/after screen** showing what moved.

If it cannot match the explanation to its library with enough confidence, it says so
and asks a clarifying question. It never invents a misconception it cannot see.

> الفكرة: الطالب يشرح الفكرة بكلامه، والأداة تقولّه الفكرة الغلط اللي ورا كلامه،
> وتسأله سؤال واحد يوضّحها. لو مش متأكدة، بتقول مش متأكدة بدل ما تخمّن.

![The diagnosis screen: the misconception behind the explanation, why it is wrong, one discriminating question, and the scores behind the verdict](screenshots/02-diagnosis.png)

---

## The gap it fills

Almost every Arabic learning tool is a quiz: it tests recall, in Modern Standard
Arabic, and returns a score. But recall is not understanding. A student can reproduce
"البناء الضوئي بيحتاج ضوء ومية وثاني أكسيد كربون" and still believe the plant eats from
the soil. **Explanation is what exposes the misunderstanding**, and almost nothing in
this space works in Arabic at all, let alone Egyptian dialect, which is what students
actually think in.

## What makes it not a wrapper

- **A hand-written misconception library.** 5 concepts from the Egyptian secondary
  curriculum, 21 misconceptions, each with the wrong idea stated plainly, why it is
  wrong, a discriminating question, and 3 anchor paraphrases. 63 anchors and 20
  correct-explanation anchors in total. See `docs/misconception-library.md`.
- **A real local embedding model.** `paraphrase-multilingual-MiniLM-L12-v2` (int8 ONNX,
  118 MB, CPU, no key, no account) supplies the semantic signal.
- **A transparent fallback.** If the model is not on the machine, the app still runs on
  character n-gram TF-IDF plus a token overlap signal. No crash, no network call, no
  degraded silence: the UI shows which engine is running.
- **A stated decision rule.** Two thresholds and a margin, fitted on a calibration split
  and reported on a held-out one, plus a deterministic guard that refuses to match when
  the student's numbers contradict the library sentence ("four cells" vs "two cells").
- **A hand-labelled evaluation set.** 74 student answers, numbers in `docs/evaluation.md`,
  failures listed item by item.
- **A before/after screen.** The thing a judge remembers: the same student, two
  explanations, and what changed between them.

## Quick start

Requires **Python 3.9+**. Nothing else. No account, no key, no paid service.

```bash
python app.py                 # starts on http://127.0.0.1:8000 with the lexical fallback
```

That already works offline, with zero dependencies.

To use the embedding model (better recall, still fully local):

```bash
pip install onnxruntime tokenizers huggingface_hub   # free, one time
python scripts/fetch_model.py                        # one-time 118 MB download
python app.py --embedder auto                        # or: --embedder onnx
```

After that first download the app runs with no internet connection at all.

## Commands

| command | what it does |
| --- | --- |
| `python app.py` | run the app (lexical fallback) |
| `python app.py --embedder auto` | use the local model if it is already downloaded |
| `python app.py --embedder onnx --download` | download the model on first run |
| `python eval/run_eval.py --embedder onnx` | reproduce the evaluation numbers |
| `python eval/make_docs.py` | regenerate `docs/evaluation.md` from the last run |
| `python -m unittest discover -s tests` | unit tests |

## How it decides

```
student text ─┬─ char 3-gram TF-IDF cosine  (no model needed)
              ├─ token Jaccard on light stems
              └─ multilingual sentence embedding (optional, local)
                        │
                per-class score = 0.7·embedding + 0.3·lexical
                        │
        ┌───────────────┴────────────────┐
   top score ≥ tau                  top score < tau
   and margin ok                    or numbers contradict the library
        │                                │
  misconception / correct            abstain + clarifying question
```

Full detail: `docs/design.md`. Numbers: `docs/evaluation.md`. Known limits:
`docs/limitations.md`.

## Repository layout

```
app.py                     standard-library HTTP server + JSON API
engine/
  text.py                  Arabic normalisation, light stemming, n-grams, quantities
  library.py               loads and validates the misconception library
  embedders.py             optional int8 ONNX multilingual MiniLM
  diagnose.py              scoring, thresholds, decision rule, before/after compare
content/concepts.json      the hand-written library (single source of truth)
data/eval_set.jsonl        the hand-labelled evaluation set
eval/run_eval.py           calibration + held-out evaluation
eval/make_docs.py          generates the docs from the run artefacts
web/                       the UI (plain HTML/CSS/JS, RTL, no build step)
screenshots/               real screenshots of the app in use
docs/                      design, library, evaluation, limitations, write-up, demo script
tests/                     unit tests
```

## Everything here is free, and stays free

No paid API, no paid model, no paid hosting, no paid data, no expiring trial.
The embedding model is open weights (Apache-2.0) and runs on a laptop CPU. The app is
a single Python process serving local files; there is no server to rent and nothing to
sign up for. The fallback path needs no model at all.

## License

MIT (`LICENSE`). Model: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`
(Apache-2.0), int8 ONNX conversion by `Xenova`.
