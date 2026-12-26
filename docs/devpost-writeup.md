# ConstructEd 2026 — Devpost submission text

**Project name:** قولها بكلامك · Explain It Back
**Tagline:** The Arabic-first tool that finds the misconception behind a student's
explanation instead of marking it right or wrong.

---

## Inspiration

Every Arabic study tool I have seen asks the same question: *do you remember this?*
Multiple choice, a score, and a percentage. But a student can recite "البناء الضوئي
بيحتاج ضوء ومية وثاني أكسيد كربون" and still believe, quietly, that the plant eats from
the soil. Recall hides that. Explanation exposes it.

The gap I kept coming back to: almost nothing in this space works in Arabic at all, and
nothing works in the dialect students actually think in. Egyptian students translate
their thinking into Modern Standard Arabic to use a study tool, which is exactly when the
honest confusion disappears.

So the question for ConstructEd was: what would a learning tool look like if it took a
paragraph of Egyptian Arabic and answered with the *specific* wrong idea behind it?

## What it does

The student picks a concept — photosynthesis, Newton's second law, chemical equilibrium,
mitosis, or the derivative — and explains it in their own words. The tool does not grade
them. It:

1. **names the misconception** their explanation implies, in plain Egyptian Arabic, with
   a one-line explanation of why that idea is wrong;
2. **asks one follow-up question** that discriminates exactly that misconception, not a
   generic "can you explain more?";
3. after the student explains again, **shows what moved**: the first verdict, the second
   verdict, the score delta, and the words that appeared or disappeared.

And when it is not sure, it says so: *"مش هخمّن"* plus a clarifying question, instead of
inventing a misconception it cannot see.

## How we built it

**A hand-written misconception library is the model of the domain.** 21 misconceptions
across 5 concepts from the Egyptian secondary curriculum. Each one has the wrong idea
stated the way a student would say it, why it is wrong, one discriminating question, what
a student who holds it answers versus what a student who has moved past it answers, and
three anchor paraphrases. That is 63 anchors plus 20 correct-explanation anchors. None of
it is generated at runtime.

**Matching uses a real local multilingual embedding model** —
`paraphrase-multilingual-MiniLM-L12-v2`, int8 ONNX, 118 MB, CPU, no key, no account —
combined with a character n-gram TF-IDF signal that needs no model at all. If the model
is not on the machine, the app still runs on the lexical signal alone and the UI says
which engine is running. There is no paid component anywhere, and after one download it
works with no internet connection.

**The decision rule is explicit and inspectable.** Two thresholds (one for naming a
misconception, a slightly higher one for telling a student their explanation is sound)
and a margin between the top two candidates. Thresholds are fitted on a calibration half
of the labelled set under a hard constraint: at least 90% of confident diagnoses must be
correct. The held-out half is reported separately.

**A deterministic guard for the case models get wrong.** "أربع خلايا" and "خليتين" are
0.79 cosine similar to the model and opposite in meaning. So before scoring, if the
numbers a student states are not the numbers a library sentence talks about, that
sentence is disqualified. Cheap rule, big win.

**The whole app is one Python file plus three static files.** Standard library HTTP
server, RTL Arabic UI in plain HTML/CSS/JS, no framework, no build step. `python app.py`
and it runs.

## Challenges

- **Small data, honest numbers.** 74 hand-written student answers, labelled by me. With a
  held-out split of about 37 items, one item moves accuracy three points. I resisted the
  urge to tune on the held-out half: thresholds are fitted on the calibration half only,
  and the failures are listed item by item in the docs rather than summarised away.
- **Precision versus coverage.** The first configuration diagnosed almost everything and
  was wrong often enough to be untrustworthy. The shipped configuration abstains on about
  half of held-out items so that, among the diagnoses it makes, none were wrong. That is
  the right trade for a tool a student is supposed to trust, but it took an explicit
  product decision, not a model choice.
- **One-word contradictions.** Embeddings treat "four cells" and "two cells" as nearly
  identical. The quantity guard fixes the numeric cases; the non-numeric ones ("بيطلع" vs
  "بيدخل") still show up as abstentions or occasional wrong matches, and that is written
  down as a limitation.
- **Making it free for real.** No trial that expires, no free tier that runs out, no key
  to lose. That constraint is why the fallback matcher exists and why the embedding model
  is a quantised ONNX file instead of an API call.

## Accomplishments I am proud of

- A working diagnostic loop in Egyptian Arabic that a teacher can inspect: every answer
  shows the engine, the thresholds, the top four candidate misconceptions with their
  scores, and the closest library sentence it matched.
- A before/after screen that makes learning visible in one glance: same student, two
  explanations, what changed.
- Honest evaluation infrastructure: one command reproduces every number in the docs, and
  the docs are generated from the run artefacts so they cannot drift from the code.
- Zero-cost, offline, laptop-only, and it still uses a real multilingual model.

## What we learned

- In dialect Arabic, the lexical signal is not a toy: character n-grams carried a lot of
  the weight, and the embedding model earns its place on paraphrases, not on shared
  vocabulary.
- Abstention is a feature a teacher can trust, and it has to be visible, not silent.
- Writing 21 misconceptions properly is slow, careful work, and it is where most of the
  product's value lives — much more than in the matching code.

## What's next

- Grow the library with teachers, concept by concept, and let them add entries through a
  small editor instead of a JSON file.
- Model contradiction explicitly (negation and polarity features) so non-numeric
  contradictions stop falling back to abstention.
- A class view: which misconceptions are common in a group, without storing student text.
- A properly double-labelled evaluation set, run by teachers who did not write the library.

## Built with

Python 3 (standard library only for the app), int8 ONNX multilingual MiniLM via
onnxruntime, HTML/CSS/JS, and a hand-written JSON misconception library.

## Try it out

```bash
python app.py            # runs immediately, no model, no key, no account
```

Everything is free and stays free: no paid API, no paid hosting, no expiring trial.
