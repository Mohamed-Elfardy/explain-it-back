/* قولها بكلامك - front end. Plain JS, no build step, no external assets. */
const state = { meta: null, concept: null, first: "", d1: null };
const $ = (id) => document.getElementById(id);
const show = (id) => { ["step-concept","step-write","step-result","step-second","step-compare"]
  .forEach(s => { $(s).hidden = s !== id; }); };

const AR_DIGITS = "٠١٢٣٤٥٦٧٨٩";
const ar = (n) => String(n).replace(/\d/g, d => AR_DIGITS[+d]);
const pct = (x) => ar(Math.round(x * 100)) + "٪";

async function boot() {
  const res = await fetch("/api/meta");
  state.meta = await res.json();
  const eng = state.meta.engine;
  $("engineBadge").textContent = eng.backend === "lexical"
    ? "المحرك: مطابقة بدون موديل (fallback)"
    : "المحرك: إمبيدينج محلي " + eng.backend;
  $("engineBadge").title = eng.model_id ? eng.model_id : "lexical matcher";
  $("libStats").textContent = ar(state.meta.library.concepts) + " أفكار · "
    + ar(state.meta.library.misconceptions) + " فكرة غلط · "
    + ar(state.meta.library.anchors) + " جملة مرجعية";
  renderConcepts();
  applyDemo();
}

function renderConcepts() {
  const g = $("conceptGrid");
  g.innerHTML = "";
  state.meta.concepts.forEach(c => {
    const el = document.createElement("div");
    el.className = "card";
    el.innerHTML = `<span class="subject">${c.subject_ar}</span>
      <h3>${c.title_ar}</h3>
      <p>${c.summary_ar}</p>
      <p class="badge-muted">${ar(c.misconceptions.length)} أفكار غلط في المكتبة</p>`;
    el.onclick = () => pick(c);
    g.appendChild(el);
  });
}

function pick(c) {
  state.concept = c;
  $("conceptChip").textContent = c.subject_ar + " · " + c.title_ar;
  show("step-write");
  $("answer").focus();
}

async function diagnose(text) {
  const res = await fetch("/api/diagnose", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ concept_id: state.concept.id, text })
  });
  return (await res.json()).diagnosis;
}

function renderResult(d) {
  const box = $("resultCard");
  box.className = "result " + (d.outcome === "misconception" ? "mis" : d.outcome === "correct" ? "ok" : "abstain");
  if (d.outcome === "misconception") {
    box.innerHTML = `
      <p class="kicker">الفكرة الغلط اللي ورا كلامك</p>
      <h3>${d.label_ar}</h3>
      <div class="field"><span class="lbl">إيه اللي أنت قايله بالظبط</span><p>${d.wrong_idea_ar}</p></div>
      <div class="field"><span class="lbl">ليه دي مش دقيقة</span><p>${d.why_wrong_ar}</p></div>
      <div class="probe"><p class="kicker">سؤال واحد بيكشف الفكرة دي</p><p class="q">${d.probe_ar}</p></div>`;
  } else if (d.outcome === "correct") {
    box.innerHTML = `
      <p class="kicker">مفيش فكرة غلط من مكتبتنا في كلامك</p>
      <h3>${d.label_ar}</h3>
      <div class="field"><p>${d.reason_ar}</p></div>
      <div class="probe"><p class="kicker">سؤال يمدّ الفهم خطوة</p><p class="q">${d.stretch_ar}</p></div>`;
  } else {
    box.innerHTML = `
      <p class="kicker">مش هخمّن</p>
      <h3>مش قادر أحدد فكرة غلط بثقة كفاية</h3>
      <div class="field"><p>${d.reason_ar}</p></div>
      <div class="probe"><p class="kicker">وضّحلي النقطة دي</p><p class="q">${d.clarify_ar}</p></div>`;
  }
  renderWhy(d);
}

function renderWhy(d) {
  const rows = (d.scores || []).slice(0, 4).map((s, i) => `
    <div class="bar"><div><div class="name">${s.label_ar}</div>
      <div class="track"><div class="fill ${i === 0 ? "hit" : ""}" style="width:${Math.min(100, Math.round(s.score * 100))}%"></div></div></div>
      <div class="num">${s.score.toFixed(2)}</div></div>`).join("");
  $("whyPanel").innerHTML = `
    <h4>ليه النتيجة دي؟ (كل حاجة ظاهرة)</h4>
    <div>المحرك: <strong>${d.engine_label_ar}</strong> ·
      عتبة الفكرة الغلط <strong>${d.tau.toFixed(2)}</strong> ·
      عتبة "شرحك صح" <strong>${d.tau_correct.toFixed(2)}</strong> ·
      أقل فرق مطلوب بين فكرتين <strong>${d.tau_margin.toFixed(2)}</strong></div>
    <div class="bars">${rows}</div>
    ${d.evidence_anchor ? `<div class="evidence">أقرب جملة في المكتبة للي كتبته: <em>${d.evidence_anchor}</em></div>` : ""}
    ${d.outcome === "misconception" ? `<div class="evidence">مش بنقول صح/غلط. بنقول فيه فكرة معروفة ورا الكلام، وبنعرض السؤال اللي يختبرها.</div>` : ""}`;
}

function renderCompare(payload) {
  const { before, after, compare } = payload;
  const name = (x) => x.outcome === "misconception" ? x.label_ar
    : x.outcome === "correct" ? "شرح ماشي صح" : "مش واضح كفاية";
  const cls = (x) => x.outcome === "misconception" ? "mis" : x.outcome === "correct" ? "ok" : "abstain";
  const chips = (arr, k) => arr.map(w => `<span class="chip ${k}">${w}</span>`).join("");
  $("compareCard").innerHTML = `
    <div class="cmp">
      <div class="pane"><h4>الشرح الأول</h4><div class="label">${name(before)}</div>
        <div class="delta">درجة التشابه ${before.score.toFixed(2)}</div></div>
      <div class="arrow">←</div>
      <div class="pane"><h4>الشرح التاني</h4><div class="label">${name(after)}</div>
        <div class="delta">درجة التشابه ${after.score.toFixed(2)}</div></div>
    </div>
    <div class="verdict"><div class="v">${compare.verdict_ar}</div>
      <div class="delta">فرق الدرجة: <span dir="ltr">${(compare.score_delta >= 0 ? "+" : "") + compare.score_delta.toFixed(2)}</span></div>
      <div class="field"><span class="lbl">كلمات ظهرت في الشرح التاني</span>
        <div class="chips">${chips(compare.words_added, "add") || '<span class="chip">مفيش</span>'}</div></div>
      <div class="field"><span class="lbl">كلمات اختفت</span>
        <div class="chips">${chips(compare.words_removed, "del") || '<span class="chip">مفيش</span>'}</div></div>
    </div>
    ${compare.question_ar ? `<div class="probe"><p class="kicker">السؤال اللي كان المفروض يوضّح الفكرة</p>
      <p class="q">${compare.question_ar}</p>
      <div class="evidence">إجابة طالب ماسك الفكرة الغلط: <em>${compare.if_held_ar}</em></div>
      <div class="evidence">إجابة طالب عدّى الفكرة: <em>${compare.if_moved_ar}</em></div></div>` : ""}`;
}

/* ---- events ---- */
$("btnDiagnose").onclick = async () => {
  const text = $("answer").value.trim();
  if (text.length < 8) { $("answer").focus(); return; }
  state.first = text;
  $("btnDiagnose").disabled = true;
  state.d1 = await diagnose(text);
  $("btnDiagnose").disabled = false;
  renderResult(state.d1);
  show("step-result");
};
$("btnSecond").onclick = () => {
  $("probeReminder").innerHTML = state.d1 && state.d1.probe_ar
    ? `<strong>السؤال:</strong> ${state.d1.probe_ar}` : "اكتب الشرح التاني براحتك.";
  $("answer2").value = "";
  show("step-second");
  $("answer2").focus();
};
$("btnCompare").onclick = async () => {
  const second = $("answer2").value.trim();
  if (second.length < 8) { $("answer2").focus(); return; }
  const res = await fetch("/api/compare", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ concept_id: state.concept.id, first: state.first, second })
  });
  renderCompare(await res.json());
  show("step-compare");
};
const restart = () => { state.first = ""; state.d1 = null; $("answer").value = ""; $("answer2").value = ""; show("step-concept"); };
$("btnRestart").onclick = restart;
$("btnRestart2").onclick = restart;
$("btnAgain").onclick = () => { $("answer").value = ""; show("step-write"); };
$("answer").oninput = () => {
  const n = $("answer").value.trim().split(/\s+/).filter(Boolean).length;
  $("counter").textContent = ar(n) + " كلمة";
};

/* ---- demo deep links: ?demo=result|compare&concept=...&a=...&b=... ---- */
async function applyDemo() {
  const q = new URLSearchParams(location.search);
  if (!q.get("demo")) return;
  const c = state.meta.concepts.find(x => x.id === q.get("concept")) || state.meta.concepts[0];
  pick(c);
  $("answer").value = q.get("a") || "";
  state.first = $("answer").value;
  if (!state.first) return;
  state.d1 = await diagnose(state.first);
  renderResult(state.d1);
  show("step-result");
  if (q.get("demo") === "compare" && q.get("b")) {
    $("answer2").value = q.get("b");
    const res = await fetch("/api/compare", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ concept_id: c.id, first: state.first, second: q.get("b") })
    });
    renderCompare(await res.json());
    show("step-compare");
  }
  document.body.dataset.demoReady = "1";
}

boot();
