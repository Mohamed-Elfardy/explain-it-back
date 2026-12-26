# Evaluation

Every number on this page is produced by `eval/run_eval.py` on `data/eval_set.jsonl` and written into `eval/results_*.json`. `eval/make_docs.py` generated this file from those JSON files, so the docs cannot drift from the code.

## What is being measured

- 74 hand-written student answers in Egyptian Arabic, spread over 5 concepts. Each one carries a gold label: a specific misconception id, `correct` (a sound explanation), or `vague` (on-topic but says nothing testable).
- The eval answers were written **separately from the library anchors**, with different wording, so the numbers are not a memory test.
- Three outcomes count as right: naming the gold misconception, reaching the `correct` class for a sound explanation, and abstaining on a vague answer. A confident wrong diagnosis is the error this project treats as the worst one.

## How the thresholds were fitted

- The labelled set is split once, deterministically (`seed=13`), into a calibration half and a held-out half.
- On the calibration half only, a grid search picks the three thresholds: `tau` (bar for naming a misconception), `tau_correct` (bar for saying the explanation is sound) and `margin` (how far ahead the winner must be).
- Selection rule: keep at least **90% precision among confident diagnoses**, then maximise how many items are diagnosed correctly. Abstention is a first-class outcome, not a failure of the system.
- The held-out half is reported below and was never used for fitting.

## Embedding backend (int8 ONNX multilingual MiniLM)

- engine: `Xenova/paraphrase-multilingual-MiniLM-L12-v2 (int8 ONNX)`
- fitted thresholds: `tau=0.63`, `tau_correct=0.62`, `margin=0.0`
- held-out accuracy (right outcome): **78.4%** (29/37)
- precision of confident diagnoses: **100.0%** (17/17)
- confident but wrong diagnoses: 0
- abstained although a library misconception was present: 7
- abstention rate: 54.0%

| | correct | n | accuracy |
| --- | --- | --- | --- |
| misconception items | 13 | 20 | 65% |
| correct items | 4 | 5 | 80% |
| vague items | 12 | 12 | 100% |

| concept | correct | n | accuracy |
| --- | --- | --- | --- |
| mitosis | 7 | 8 | 88% |
| derivative | 5 | 6 | 83% |
| equilibrium | 5 | 9 | 56% |
| newton2 | 6 | 7 | 86% |
| photosynthesis | 6 | 7 | 86% |

<details><summary>Failure cases on the held-out split</summary>

| id | gold | predicted | score | what the student wrote |
| --- | --- | --- | --- | --- |
| e040 | mit_in_gametes | ABSTAIN | 0.57 | الميتوزي هو اللي بيعمل الحيوان المنوي والبويضة، وبينقل صفات الأب والأم. |
| e001 | ph_food_from_soil | ABSTAIN | 0.50 | هو النبات أصلاً مش بياكل، هو بيشرب المية وبياخد الأكل اللي في الطين. |
| e054 | der_continuous_implies_diff | ABSTAIN | 0.47 | أنا فاهم إن كل دالة متصلة بتتشتق، لأن مفيش قفزة أو قطع فيها. |
| e028 | eq_catalyst_yield | ABSTAIN | 0.61 | الكاتاليز بيقلل وقت التفاعل فبيطلع لنا كمية أكبر من الناتج في الآخر. |
| e072 | NONE | ABSTAIN | 0.50 | عند الاتزان المعدلين متساويين، ولو غيرنا الحرارة أو الضغط أو التركيز النظام بيرد ويوصل لاتزان جديد. |
| e019 | n2_mass_equals_weight | ABSTAIN | 0.43 | وزني 70 كيلو، والكتلة هي نفسها الوزن، الاتنين بيقيسوا كمية المادة في الجسم. |
| e030 | eq_pressure_always | ABSTAIN | 0.61 | لو زودنا الضغط في تفاعل كل مواده صلبة، الاتزان هيتحرك ناحية المادة اللي حجمها أقل. |
| e034 | eq_equal_amounts | ABSTAIN | 0.41 | لما الكميات اللي داخلة تساوي الكميات اللي طالعة يبقى ده الاتزان. |
</details>

## Lexical fallback (no model, no download)

- engine: `lexical-fallback`
- fitted thresholds: `tau=0.15`, `tau_correct=0.2`, `margin=0.0`
- held-out accuracy (right outcome): **81.1%** (30/37)
- precision of confident diagnoses: **79.3%** (23/29)
- confident but wrong diagnoses: 6
- abstained although a library misconception was present: 0
- abstention rate: 21.6%

| | correct | n | accuracy |
| --- | --- | --- | --- |
| misconception items | 19 | 20 | 95% |
| correct items | 4 | 5 | 80% |
| vague items | 7 | 12 | 58% |

| concept | correct | n | accuracy |
| --- | --- | --- | --- |
| mitosis | 6 | 8 | 75% |
| derivative | 6 | 6 | 100% |
| equilibrium | 8 | 9 | 89% |
| newton2 | 5 | 7 | 71% |
| photosynthesis | 5 | 7 | 71% |

<details><summary>Failure cases on the held-out split</summary>

| id | gold | predicted | score | what the student wrote |
| --- | --- | --- | --- | --- |
| e061 | NONE | ph_day_night_split | 0.23 | أنا فاكر إن البناء الضوئي مهم للبيئة والنبات، بس مش فاكر الخطوات بالظبط. |
| e048 | NONE | mit_four_cells | 0.29 | الانقسام الميتوزي مهم للنمو وبيحصل في خلايا الجسم، بس الأطوار مش حافظها. |
| e067 | NONE | mit_four_cells | 0.18 | الانقسام مهم للنمو ولتجديد الخلايا التالفة، وده اللي أعرفه عن الموضوع. |
| e060 | NONE | ph_light_is_material | 0.19 | البناء الضوئي بتحصل في الورقة وبتحتاج كلوروفيل، وساعات بتتأثر بالحرارة والضوء. |
| e017 | n2_accel_along_motion | CORRECT | 0.44 | التسارع بيبقى في نفس اتجاه السرعة دايماً، يعني لو بتفرمل يبقى التسارع لقدام بس أقل. |
| e072 | NONE | ABSTAIN | 0.20 | عند الاتزان المعدلين متساويين، ولو غيرنا الحرارة أو الضغط أو التركيز النظام بيرد ويوصل لاتزان جديد. |
| e024 | NONE | n2_mass_equals_weight | 0.25 | هو بيقول إن القوة والكتلة والتسارع مرتبطين ببعض في معادلة واحدة، وده اللي فاكره. |
</details>

## Reading these numbers honestly

- The embedding backend is deliberately conservative: it abstains on 54% of held-out items, and of the diagnoses it does make, 100% are right. That is the intended trade: an abstention costs a student one clarifying question, a wrong diagnosis costs them trust in the tool.
- Abstention is not a hidden fallback. The app shows the scores, the thresholds and the closest library sentence behind every answer, so a teacher can see exactly why the tool did or did not speak.
- The library is small (21 misconceptions, 63 anchor sentences) and the held-out split is ~37 items, so each error moves accuracy by about 3 points. Treat the numbers as an honest first measurement, not a benchmark.
- Nothing here is a claim about students in general: the labels are the authors' own judgement of what each sentence implies.

