/* Composer son propre combiné depuis l'onglet Matchs. */
const NTFY_TOPIC = "combines-foot-ritemo-7k3q9x";
const draft = () => LS.get("pf_draft", {});   // match_id -> market

function matchById(id) { return (today?.matches || []).find((m) => m.id === id); }

// cote d'une sélection : celle que tu as saisie (Unibet) si elle existe, sinon celle du robot
const mySel = (mid, s) => selOdds()[`${mid}|${s.market}`]?.v || s.odds;
function draftLegs() {
  const out = [];
  for (const [mid, mk] of Object.entries(draft())) {
    const m = matchById(mid);
    const s = m && m.sel.find((x) => x.market === mk);
    if (!m || !s || new Date(m.kickoff) <= new Date()) continue;   // match commencé : sélection retirée
    out.push({ match_id: m.id, league: m.league, kickoff: m.kickoff, home: m.home, away: m.away, fd_home: m.fd_home, fd_away: m.fd_away,
      div: m.div, sport: m.sport || "foot", link: m.link, market: s.market, label: s.market.startsWith("H") ? `${s.market === "H1" ? m.home : m.away} gagne par 2 buts ou +` : s.label,
      odds: mySel(m.id, s), raw_odds: s.raw_odds, adj: s.adj, src: s.src, p: s.p, ev: s.ev });
  }
  return out.sort((a, b) => a.kickoff.localeCompare(b.kickoff));
}

function draftCombo() {
  const legs = draftLegs();
  if (!legs.length) return null;
  const p = legs.reduce((x, l) => x * l.p, 1), odds = legs.reduce((x, l) => x * l.odds, 1);
  const ev = legs.reduce((x, l) => x * (1 + l.ev), 1) - 1;
  const day = isoDay(new Date(legs[0].kickoff));
  return { id: `perso|${day}|${legs.map((l) => l.match_id + ":" + l.market).join("|")}`, day, kind: "perso", legs,
    odds: Math.round(odds * 100 + 1e-6) / 100, p, cost: -ev, stars: 0, stake: p < 0.25 ? 1 : p < 0.35 ? 2 : 3, status: "en attente" };
}

function pickBtn(m, s, text) {
  const on = draft()[m.id] === s.market;
  return `<button class="pick-btn ${on ? "on" : ""}" data-pick="${esc(m.id)}" data-market="${esc(s.market)}" aria-pressed="${on}">
    <span>${esc(text)}</span><b>${fmt(mySel(m.id, s))}${selOdds()[`${m.id}|${s.market}`] ? "" : s.src === "estimee" ? "*" : ""}</b></button>`;
}

function renderComposer() {
  let bar = document.getElementById("composer");
  const c = draftCombo();
  const onMatchs = document.getElementById("tab-matchs").classList.contains("active");
  if (!c || !onMatchs) { if (bar) bar.remove(); return; }
  if (!bar) { bar = document.createElement("div"); bar.id = "composer"; document.body.appendChild(bar); }
  const k = combo(c), bo = boostFor(c);
  const boostHtml = bo ? (() => {
    const cost = 1 - c.p * bo, up = bo / k.odds - 1;
    const verdict = cost <= -0.02 ? `<b class="pos">Bonne affaire</b> : en moyenne +${Math.round(-cost * 100)} % de gain sur ta mise. C'est rare, mais garde une petite mise.`
      : cost <= 0.05 ? `<b>Presque le juste prix</b> : coût ${Math.max(0, Math.round(cost * 100))} %, bien mieux qu'un pari normal.`
      : `<b class="neg">Boost trop faible</b> : coût ${Math.round(cost * 100)} %, à peine mieux qu'un pari normal.`;
    return `<div class="comp-boost">Cote boostée <b>${fmt(bo)}</b> au lieu de ${fmt(k.odds)} (+${Math.round(up * 100)} %). ${verdict} <button class="comp-clear" data-compose="unboost">Retirer</button></div>`;
  })() : "";
  bar.innerHTML = `<div class="comp-head"><b>Mon combiné</b><span>${c.legs.length} sélection${c.legs.length > 1 ? "s" : ""}</span>
      <span class="comp-notes">${starsHtml(k, true)}${(() => { const r = dayRank(c, true); return r ? rankHtml(r, "ferait ") : ""; })()}</span>
      <button class="comp-clear" data-sim="__draft">Simuler</button><button class="comp-clear" data-compose="clear">Vider</button></div>
    <div class="comp-stats"><div><b>${fmt(k.odds)}</b><small>cote</small></div><div><b>${c.p < 0.1 ? fmt(c.p * 100, 1) + " %" : pct(c.p)}</b><small>de chance</small></div>
      <div class="${k.cost <= 0.12 ? "cost-low" : k.cost > 0.18 ? "cost-high" : ""}"><b>${Math.round(k.cost * 100)} %</b><small>de coût</small></div>
      <button class="btn" data-compose="play">Je le joue</button></div>
    ${boostHtml || `<button class="comp-boost-btn" data-compose="boost">Cote boostée par Unibet ? Vérifie si elle vaut le coup</button>`}`;
}

/* Cote boostée : Unibet augmente parfois la cote d'un pari ou d'un combiné. On la compare à la vraie chance du marché :
   le coût devient 1 - chance x cote boostée. En dessous de 0, le pari rapporte en moyenne (c'est le seul cas). */
const boostFor = (c) => { const b = LS.get("pf_boost", null); return b && b.id === c.id && b.odds > 1 ? b.odds : null; };

document.addEventListener("click", async (e) => {
  const pb = e.target.closest("[data-pick]");
  if (pb) {
    const d = draft(), mid = pb.dataset.pick, mk = pb.dataset.market;
    if (d[mid] === mk) delete d[mid];
    else {
      if (!d[mid] && Object.keys(d).length >= 8) { toast("8 sélections au maximum."); return; }
      d[mid] = mk;
    }
    LS.set("pf_draft", d); buzz(); renderMatchs(); renderComposer(); return;
  }
  const cb = e.target.closest("[data-compose]");
  if (!cb) return;
  if (cb.dataset.compose === "clear") { LS.set("pf_draft", {}); LS.set("pf_boost", null); renderMatchs(); renderComposer(); return; }
  const c = draftCombo();
  if (!c) return;
  if (cb.dataset.compose === "unboost") { LS.set("pf_boost", null); renderComposer(); return; }
  if (cb.dataset.compose === "boost") {
    const v = await ask("Cote boostée Unibet", `Choisis sur Unibet exactement les mêmes sélections, puis tape la cote boostée affichée. Cote normale : ${fmt(combo(c).odds)}.`, "");
    if (!v || isNaN(v) || v <= 1) return;
    LS.set("pf_boost", { id: c.id, odds: +v.toFixed(2) });
    renderComposer(); return;
  }
  const bo = boostFor(c);
  if (bo) { c.odds = bo; c.cost = 1 - c.p * bo; c.boost = bo; c.id = c.id.replace("perso|", "boost|"); }
  if (bets()[c.id]) { toast("Tu as déjà joué exactement ce combiné."); return; }
  if (!bo && !(await checkOdds(c))) return;
  const v = await ask("Combien tu mises ?", `Ton combiné à ${fmt(bo || combo(c).odds)}, ${pct(c.p)} de chance. ${pocketNote()}`, c.stake, { steps: [1, 2, 3, 4, 5] });
  if (!v || isNaN(v) || v <= 0) return;
  if (overPocket(v) && !confirm("Cette mise est grosse pour ta bankroll (plus de 10 %) ou te ferait perdre tout ton apport. La garder quand même ?")) return;
  { const w = stakeWarning(v); if (w && !confirm(w + "\n\nGarder cette mise ?")) return; }
  const all = bets();
  all[c.id] = { mise: v, odds: bo || +combo(c).odds.toFixed(4), date: isoDay(new Date()), ts: Date.now(), snap: c };
  LS.set("pf_bets", all); LS.set("pf_draft", {}); LS.set("pf_boost", null);
  publishPlayed("add", c.id, all[c.id]);
  freshStamp = c.id;
  renderAll(); scheduleLive();
  showTab("encours");
  toast("Combiné ajouté à tes tickets en cours.");
});

/* --------------------------------------------------------------- notifications */
// le robot ne connaît pas tes paris (ils restent sur ce téléphone) : on lui signale ceux que tu joues,
// pour qu'il ne t'envoie que les résultats de TES tickets
async function publishPlayed(action, id, b) {
  const msg = { action, id };
  if (action === "add") { msg.mise = b.mise; msg.odds = b.odds; if (b.snap?.kind === "perso" || b.snap?.alt) msg.snap = b.snap; }
  try {
    // chiffré avec ton code de récupération quand le robot le connaît (secret CODE_RECUPERATION)
    const body = (await codeMatchesRobot()) ? JSON.stringify({ enc: await sealBackup(msg, backupCode()) }) : JSON.stringify(msg);
    const r = await fetch(`https://ntfy.sh/${NTFY_TOPIC}-joues`, { method: "POST", body });
    if (!r.ok) return false;
    const synced = LS.get("pf_synced", {});
    if (action === "add") synced[id] = b.mise; else delete synced[id];
    LS.set("pf_synced", synced);
    return true;
  } catch { return false; }
}
// à l'ouverture : signale les paris en cours pas encore transmis (ou dont la mise a changé)
async function syncPlayed() {
  const synced = LS.get("pf_synced", {});
  for (const [id, b] of Object.entries(bets())) {
    const c = findCombo(id);
    if (c && c.status === "en attente" && synced[id] !== b.mise) await publishPlayed("add", id, b);
  }
  for (const id of Object.keys(synced)) if (!bets()[id]) await publishPlayed("remove", id);
}
async function ntfyTest() {
  try {
    const r = await fetch(`https://ntfy.sh/${NTFY_TOPIC}`, { method: "POST", body: "Les notifications Combinés Foot fonctionnent.",
      headers: { Title: "Test Combinés Foot", Tags: "soccer" } });
    toast(r.ok ? "Notification envoyée : elle doit arriver dans quelques secondes." : "Envoi impossible (" + r.status + ").");
  } catch (err) { toast("Envoi impossible : " + err.message); }
}
async function toggleLiveAlerts(on) {
  if (on) {
    if (!("Notification" in window)) { toast("Ton navigateur ne gère pas les notifications."); return false; }
    const p = await Notification.requestPermission();
    if (p !== "granted") { toast("Notifications refusées : autorise-les dans les réglages du téléphone pour Combinés Foot."); return false; }
  }
  LS.set("pf_live_alerts", on);
  return on;
}
