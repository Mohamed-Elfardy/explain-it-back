# Demo script (about 90 seconds)

Run it first: `python app.py --embedder auto` and open http://127.0.0.1:8000
(without the model, `python app.py` still works; say that out loud, it is part of the story).

## 1. The frame (10s)

> "كل أدوات المذاكرة بالعربي بتسأل: فاكر ولا لأ؟ الأداة دي بتسأل سؤال مختلف: إيه الفكرة
> الغلط اللي ورا كلامك؟ الطالب بيشرح، وإحنا بنسمّي الفكرة الغلط، ونسأله سؤال واحد
> يوضّحها."

## 2. Show the gap (10s)

Point at the concept cards. Say: five concepts from the Egyptian curriculum, 21
misconceptions written by hand, 63 anchor sentences. "المكتبة دي مكتوبة بالإيد، مش
الموديل اللي بيألف."

## 3. First explanation (20s)

Pick **البناء الضوئي**. Type or paste:

> السماد اللي بنحطه في الأرض هو غذاء النبات، الجذور بتمتصه وخلاص كده أكل.

Press **شوف فهمي**. Then read the card out loud: the misconception is
**غذاء النبات بييجي من التربة**, and the question is
**"لو نبات سقيناه مية مقطرة فيها أملاح معدنية بس وحطيناه في نور، جسمه بيكبر من إيه بالظبط؟"**

Say: "لاحظ إنها ماقالتش صح ولا غلط. سمّت الفكرة، وسألت سؤال واحد بيكشفها."

## 4. Show the transparency (15s)

Scroll to **ليه النتيجة دي؟** Point at: the engine (local model), the two thresholds, the
top four candidate misconceptions with their bars, and the closest library sentence.
Say: "أي مدرس يقدر يشوف الأداة بترد ليه. مفيش صندوق أسود."

## 5. Second explanation, and what moved (25s)

Press **جرّب تشرح تاني**. Type:

> النبات بيصنع السكر بنفسه من ثاني أكسيد الكربون والمية والضوء، والتربة بتوفر مية وأملاح بس.

Press **قارن الشرحين**. Point at: first verdict → second verdict, the score delta, the
words that appeared ("كربون", "ضوء", "أملاح") and the words that disappeared ("سماد",
"تربة", "غذاء"). Say: "دي الحاجة اللي الطالب بيفتكرها: الشرح اتغيّر، وبان إيه اللي
اتغير فيه."

## 6. The honesty move (15s)

Press **فكرة تانية**, pick **البناء الضوئي** again, and type something vague:

> البناء الضوئي مهم جداً للنبات وبيخليه يعيش ويكبر ويدينا الأكسجين.

Show the abstention card: **"مش هخمّن"**. Say: "لو الكلام مش واضح، الأداة بتقول مش واضحة،
ومابتألفش فكرة غلط. دي أهم حاجة في المشروع."

## 7. Close (10s)

> "كله بيشتغل على اللابتوب، من غير إنترنت ومن غير أي مفتاح API، ومجاني بالكامل. الأرقام
> اللي في الـ docs حقيقية وبتتطلع بأمر واحد، والفشل مكتوب جنبها."

## If a judge asks

- **"Is this a wrapper around a model?"** No: the library is hand-written, the decision
  rule is explicit, the thresholds are fitted and reported, and the app runs with no
  model at all. Show `docs/design.md`.
- **"How accurate is it?"** Held-out numbers are in `docs/evaluation.md`, including the
  failures item by item. Say the abstention rate out loud; it is deliberate.
- **"Does it work in dialect?"** Yes, that is the point; all library text, UI copy and
  the labelled set are Egyptian Arabic.
- **"What did you not finish?"** `docs/limitations.md`: non-numeric contradictions,
  no class dashboard, no teacher double-labelling.
