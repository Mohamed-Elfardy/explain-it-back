# Limitations (what this prototype does not do)

Written down on purpose: a judge should be able to find the edges without hunting.

## Scope and data

- **Five concepts, 21 misconceptions.** Physics (Newton's second law), chemistry
  (equilibrium and Le Chatelier), biology (photosynthesis, mitosis) and maths
  (the derivative). Anything outside the library gets an abstention, by design.
- **74 labelled answers, labelled by the author.** Not by teachers, not by students, and
  not double-labelled. With a held-out split of ~37 items, one item moves accuracy by
  about 3 points. The numbers in `docs/evaluation.md` are a first measurement, not a
  benchmark.
- **Egyptian Arabic only.** Gulf, Levantine and Maghrebi phrasings are untested. The
  normalisation is Arabic-script aware but does not model dialect differences.
- **One concept per session.** The student picks the concept; the tool does not detect
  which concept a free paragraph is about. That is a deliberate simplification: it keeps
  the matching problem small and the diagnosis explainable.

## Matching

- **Single-word contradictions are the hard case.** "أربع خلايا" vs "خليتين" is nearly
  the same sentence to an embedding model (0.79 cosine in the shipped model). The
  deterministic quantity guard catches the numeric cases; a contradiction carried by a
  non-numeric word ("بيطلع" vs "بيدخل", "دايماً" vs "ساعات") is not caught and shows up as
  a wrong match or an abstention.
- **Negation is not modelled explicitly.** There is no polarity feature; it relies on the
  anchor sentences covering both phrasings.
- **The correct-explanation class is conservative.** It needs a fairly close match to one
  of the 20 correct anchors, so a sound but unusual explanation can be abstained on
  (4 of 5 correct items were right on the held-out split, 1 abstained).
- **Coverage is traded for precision.** The shipped embedding configuration abstains on
  roughly half of held-out items so that, among the diagnoses it does make, almost none
  are wrong. A teacher who wants more coverage can lower `tau`; the app shows the number.
- **The lexical fallback is genuinely weaker.** Without the model, the app still works,
  but confident wrong diagnoses rise (see the lexical row in `docs/evaluation.md`). The
  UI says which engine is running, so nobody is misled about which mode they are in.

## Product

- **No teacher dashboard, no class roster, no persistence.** Each session lives in the
  browser tab. Nothing is stored, which is good for privacy and bad for "show me the
  class's misconceptions on Monday".
- **No answer to the follow-up question is judged.** The before/after screen compares two
  explanations; it does not grade the student's reply to the probe. That is stated in the
  UI and in `docs/design.md`.
- **No mobile app.** It is a local web page; on a phone it needs the laptop on the same
  network (or a tunnel), which this prototype does not set up.
- **The first run needs a network once** to fetch the 118 MB model. After that the app is
  fully offline. The lexical fallback needs no download ever.

## Evaluation

- **Precision-first fitting on a small calibration half** means the reported thresholds
  are stable but not statistically strong. Re-running with another split would move them
  by a few hundredths.
- **The library and the eval set share an author**, so both inherit the same blind spots.
  The mitigation is that the eval sentences were written separately, with different
  wording, and the failures are listed item by item in `docs/evaluation.md` rather than
  summarised away.
