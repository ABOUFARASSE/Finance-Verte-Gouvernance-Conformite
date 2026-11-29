const endpoint = "https://qrkzgapnevjzwkosgsnx.supabase.co/functions/v1/module11-qcm";
const $ = id => document.getElementById(id);
const form = $("access");
const notice = $("notice");
const active = $("active");
const message = value => { notice.textContent = value; };
const decimal = new Intl.NumberFormat("fr-FR", {maximumFractionDigits: 2});
const time = new Intl.DateTimeFormat("fr-FR", {
  timeZone: "Africa/Casablanca", dateStyle: "short", timeStyle: "short",
});
function element(tag, content) {
  const node = document.createElement(tag);
  if (content !== undefined) node.textContent = content;
  return node;
}
async function api(action, code, fields = {}) {
  const res = await fetch(endpoint, {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({action,code,...fields}), cache: "no-store",
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok || body.error) throw new Error(body.error || "Le service est indisponible. Réessayez.");
  return body;
}
async function work(button, fn) {
  button.disabled = true;
  message("Chargement…");
  try { await fn(); }
  catch (error) { message(error.message || "La requête a échoué. Réessayez."); }
  finally { button.disabled = false; }
}
function student() {
  let credentials;
  const summary = $("summary");
  const groups = {"A": "Bloc A · Compréhension du cours", "B": "Bloc B · Analyse et réflexion"};

  const corrections = $("corrections");
  async function showCorrections() {
    const data = await api("corrections", credentials.code, {name:credentials.name});
    corrections.replaceChildren(element("h2", "Corrigés des tentatives remises"));
    if (data.attempts.length === 0) {
      corrections.append(element("p","Aucune tentative remise pour ce code."));
    }
    for (const attempt of data.attempts) {
      const details = element("details");
      details.open = attempt === data.attempts.at(-1);
      details.append(element("summary", `Tentative ${attempt.number} · ${attempt.questions.length} questions`));
      const entries = element("ol");
      for (const item of attempt.questions) {
        const entry = element("li");
        entry.append(
          element("strong", item.prompt),
          element("p", `Votre réponse — ${item.selected === null ? "Sans réponse" : item.choices[item.selected]}`),
          element("p", `Réponse attendue — ${item.choices[item.answer]}`)
        );
        if (item.explanation) entry.append(element("p", item.explanation));
        entries.append(entry);
      }
      details.append(entries);
      corrections.append(details);
    }
    corrections.hidden = false;
    message("");
    corrections.scrollIntoView({block:"start"});
  }

  function showResult(data) {
    active.replaceChildren();
    active.hidden = true;
    summary.hidden = false;
    summary.replaceChildren(element("h2", data.complete ? "Trois tentatives utilisées" : "Tentative enregistrée"));
    if (!data.complete) {
      summary.append(element("p", `Tentative ${data.attempt} · ${data.correct} / ${data.total} réponses justes · ${decimal.format(data.score)} / 20`));
    }
    if (data.best !== null) summary.append(element("p", `Meilleure note retenue · ${decimal.format(data.best)} / 20`));
    const review = element("button", "Voir mes corrigés");
    review.type = "button";
    review.addEventListener("click", () => work(review, showCorrections));
    summary.append(review);
    if (!data.complete && data.attempt < 3) {
      const next = element("button", "Commencer la tentative suivante");
      next.type = "button";
      next.addEventListener("click", () => work(next, start));
      summary.append(next);
    }
    message("");
    summary.scrollIntoView({block:"start"});
  }

  async function start() {
    const attempt = await api("start",credentials.code,{name:credentials.name});
    form.hidden = true;
    if (attempt.complete) { showResult(attempt); return; }
    summary.hidden = true;
    corrections.hidden = true;
    const sheet = element("form");
    sheet.append(element("h2", `Tentative ${attempt.number} sur 3 · ${attempt.questions.length} questions`));
    let n=0;
    for (const block of ["A","B"]) {
      const part = element("section");
      part.className = "quiz-section";
      part.append(element("h3",groups[block]));
      for (const q of attempt.questions.filter(item => item.block === block)) {
        const field = element("fieldset");
        field.className = "quiz-item";
        field.append(element("legend",`${++n}. ${q.prompt}`));
        q.choices.forEach((choice,i) => {
          const label = element("label");
          label.className = "quiz-option";
          const input = element("input");
          input.type="radio";
          input.name=String(q.id);
          input.value=String(i);
          label.append(input,element("span",choice));
          field.append(label);
        });
        part.append(field);
      }
      sheet.append(part);
    }
    const submit = element("button","Remettre la tentative");
    submit.type = "submit";
    sheet.append(submit);
    sheet.addEventListener("submit", e => {
      e.preventDefault();
      const answers = Object.fromEntries(new FormData(sheet));
      const blank = attempt.questions.length - Object.keys(answers).length;
      const confirmation = blank > 0
        ? `Il reste ${blank} question(s) sans réponse, à 0 point. Confirmer la remise ?`
        : "Confirmer la remise de cette tentative ?";
      if (!window.confirm(confirmation)) return;
      work(submit, async () => showResult(await api("submit",credentials.code,{attempt:attempt.id, answers})));
    });
    active.replaceChildren(sheet);
    active.hidden = false;
    message("");
  }
  form.addEventListener("submit",e => {
    e.preventDefault();
    const data = new FormData(form);
    credentials = {code:data.get("code"), name:data.get("name")};
    const button = e.submitter || form.querySelector("button");
    work(button, button.value === "corrections" ? showCorrections : start);
  });
}
function teacher() {
  let code = "";
  let state;
  const results = $("results").tBodies[0];
  const gate = $("gate");
  function show(data) {
    state = data;
    active.hidden = false;
    form.hidden = true;
    $("state").textContent = data.open ? "Le QCM est ouvert aux étudiants." : "Le QCM est fermé aux étudiants.";
    gate.textContent = data.open ? "Bloquer l’accès au QCM" : "Rouvrir le QCM";
    $("count").textContent = `${data.results.length} tentative(s) remise(s)`;
    results.replaceChildren();
    for (const record of data.results) {
      const row = results.insertRow();
      const cells = [record.name,record.student,record.attempt,`${record.correct}/${record.total}`,
        decimal.format(record.score),decimal.format(record.best),time.format(new Date(record.submitted))];
      for (const v of cells) row.insertCell().textContent = String(v);
      const remove = element("button","Supprimer");
      remove.type="button";
      remove.setAttribute("aria-label",`Supprimer la tentative ${record.attempt} de ${record.name}`);
      remove.addEventListener("click", () => {
        if (!window.confirm(`Supprimer les réponses et la note de ${record.name} pour la tentative ${record.attempt} ? La tentative restera décomptée.`)) return;
        work(remove,async () => {
          show(await api("delete_result",code,{attempt:record.id}));
          message("Réponses et note supprimées.");
        });
      });
      row.insertCell().append(remove);
    }
    message("");
  }
  form.addEventListener("submit", e => {
    e.preventDefault();
    code = $("code").value;
    work(form.querySelector("button"),async () => {
      show(await api("results",code));
      $("code").value = "";
    });
  });
  $("refresh").addEventListener("click",e => work(e.currentTarget,async () => show(await api("results",code))));
  gate.addEventListener("click", () => {
    const open = !state.open;
    if (!open && !window.confirm("Bloquer le démarrage et la remise des tentatives étudiantes ?")) return;
    work(gate,async () => show(await api("set_open",code,{open})));
  });
  $("logout").addEventListener("click", () => {
    code="";
    state=undefined;
    results.replaceChildren();
    active.hidden=true;
    form.hidden=false;
    $("code").focus();
    message("Session enseignant fermée.");
  });
  $("download").addEventListener("click", async e => {
    await work(e.currentTarget,async () => {
      show(await api("results",code));
      const rows = [["Etudiant","Identifiant","Tentative","Bonnes réponses","Nombre de questions","Note /20","Meilleure note /20","Remise (Maroc)"]];
      for (const r of state.results) {
        rows.push([r.name,r.student,r.attempt,r.correct,r.total,decimal.format(r.score),
          decimal.format(r.best),time.format(new Date(r.submitted))]);
      }
      const cell = content => {
        let value = String(content ?? "");
        if (/^[\s]*[=+@-]|^[\t\n\r]/u.test(value)) value = "'" + value;
        return '"' + value.replaceAll('"','""') + '"';
      };
      const csv = "\uFEFF" + rows.map(row=>row.map(cell).join(";")).join("\r\n") + "\r\n";
      const url = URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
      const link = element("a");
      link.href=url;
      link.download="Module11_resultats_QCM.csv";
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(()=>URL.revokeObjectURL(url),1000);
    });
  });
}
if (document.body.dataset.page === "teacher") teacher();
else student();
