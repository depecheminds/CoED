/* CoED: Apple II-style web console for ACIM (CoGS Image Manager, text edition).
   Plain JavaScript, no build step, no external resource. */
"use strict";

/* ------------------------------------------------------------ utils */
const $ = (s, r) => (r || document).querySelector(s);
const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const encPath = p => p.split("/").map(encodeURIComponent).join("/");
let LANG = "en";
const T = (fr, en) => LANG === "fr" ? fr : en;
const mb = n => {
  const u = LANG === "fr" ? ["o","Ko","Mo","Go"] : ["B","KB","MB","GB"];
  return n >= 1073741824 ? (n/1073741824).toFixed(1)+" "+u[3] : n >= 10485760 ? Math.round(n/1048576)+" "+u[2] : n >= 1048576 ? (n/1048576).toFixed(1)+" "+u[2] : n >= 1024 ? Math.round(n/1024)+" "+u[1] : n+" "+u[0];
};
const loc = () => LANG === "fr" ? "fr-FR" : "en-US";
const dt = t => { if (!t) return ""; const d = new Date(t*1000); return d.toLocaleDateString(loc())+" "+d.toLocaleTimeString(loc(),{hour:"2-digit",minute:"2-digit"}); };
const mmss = s => Math.floor(s/60)+":"+String(Math.floor(s%60)).padStart(2,"0");
let S = {}, ME = {role: "guest"}, LIB = null, TAB = localStorage.coedTab || "lib";
const can = r => ({guest:0, user:1, admin:2}[ME.role] || 0) >= {guest:0, user:1, admin:2}[r];

async function api(path, body, method) {
  const opt = body !== undefined ? {method: method || "POST", headers: {"Content-Type":"application/json", "X-CoED":"1"}, body: JSON.stringify(body)} : {};
  const r = await fetch(path, opt);
  let j = {};
  try { j = await r.json(); } catch (e) {}
  if (r.status === 401 && path !== "/api/login") { showLogin(); throw new Error(j.error || "login"); }
  if (!r.ok) throw new Error(j.error || ("HTTP " + r.status));
  return j;
}
async function act(name, body, okMsg) {
  try { const r = await api("/api/" + name, body || {}); if (okMsg) toast(okMsg); return r; }
  catch (e) { await alertBox(T("Erreur", "Error"), esc(e.message)); throw e; }
}
let toastT;
function toast(msg) { const t = $("#toast"); t.innerHTML = esc(msg); t.style.display = "block"; clearTimeout(toastT); toastT = setTimeout(() => t.style.display = "none", 4000); }
const tip = (fr, en) => `<div class="tip"><b class="h">?</b>${LANG === "fr" ? fr : en}</div>`;
const kbd = k => `<span class="kbd">${esc(k)}</span>`;

/* ------------------------------------------------------------ dialogs */
let dlgResolve = null;
function dialog(title, html, buttons) {
  $("#dlgT").textContent = title;
  $("#dlgB").innerHTML = html;
  const b = $("#dlgBtns"); b.innerHTML = "";
  return new Promise(res => {
    dlgResolve = res;
    buttons.forEach(bt => {
      const el = document.createElement("button");
      el.textContent = bt.label; if (bt.primary) el.className = "primary";
      el.onclick = () => {
        let v = bt.value;
        if (bt.collect) { v = bt.collect(); if (v === false) return; }
        $("#overlay").classList.remove("show"); dlgResolve = null; res(v);
      };
      b.appendChild(el);
    });
    $("#overlay").classList.add("show"); closeBoxTitle();
    const f = $("#dlgB input[type=text], #dlgB input[type=password], #dlgB select"); if (f && !$("#dlgB .cardgrid")) setTimeout(() => f.focus(), 30);   // a disk's card opens at its top
  });
}
function closeBoxTitle() { const b = $("#dlg > .title .box"); if (b) b.title = T("Fermer", "Close"); }
function closeDialog(v) { if (dlgResolve) { const r = dlgResolve; $("#overlay").classList.remove("show"); dlgResolve = null; r(v); } }
const alertBox = (t, h) => dialog(t, h, [{label:"OK", primary:true, value:true}]);
const confirmBox = (t, h, ok) => dialog(t, h, [{label:T("Annuler","Cancel"), value:false}, {label: ok || "OK", primary:true, value:true}]);
function promptBox(t, label, value, ok, help) {
  return dialog(t, `<div class="form"><label>${esc(label)}</label><input type="text" id="pIn" value="${esc(value||"")}"></div>${help || ""}`,
    [{label:T("Annuler","Cancel"), value:null}, {label: ok || "OK", primary:true, collect: () => $("#pIn").value}]);
}
document.addEventListener("keydown", e => {
  if (!dlgResolve) return;
  if (e.key === "Escape") closeDialog(null);
  if (e.key === "Enter" && e.target.tagName !== "TEXTAREA") { const p = $("#dlgBtns .primary"); if (p) { e.preventDefault(); p.click(); } }
});

/* ------------------------------------------------------------ icons (IIGS look) */
const IC = {
  folder:'<svg class="icogs" width="18" height="16" viewBox="0 0 18 16" shape-rendering="crispEdges"><path d="M1 3h6l2 2h8v10H1z" fill="#fff" stroke="#000" stroke-width="1.5"/><path d="M1 6h16" stroke="#000"/></svg>',
  floppy:'<svg class="icogs" width="16" height="16" viewBox="0 0 16 16" shape-rendering="crispEdges"><path d="M1 1h12l2 2v12H1z" fill="#fff" stroke="#000" stroke-width="1.5"/><rect x="4" y="1" width="7" height="5" fill="#000"/><rect x="8" y="2" width="2" height="3" fill="#fff"/><rect x="3" y="9" width="10" height="6" fill="#fff" stroke="#000"/></svg>',
  hd:'<svg class="icogs" width="18" height="14" viewBox="0 0 18 14" shape-rendering="crispEdges"><rect x="1" y="2" width="16" height="10" fill="#fff" stroke="#000" stroke-width="1.5"/><rect x="3" y="8" width="2" height="2" fill="#2fbf4a"/><path d="M8 9h7" stroke="#000"/></svg>',
  note:'<svg class="icogs" width="16" height="16" viewBox="0 0 16 16" shape-rendering="crispEdges"><path d="M2 1h9l3 3v11H2z" fill="#fff" stroke="#000" stroke-width="1.5"/><path d="M7 5v6M7 5l4-1v6" stroke="#000" stroke-width="1.5" fill="none"/><circle cx="6" cy="11" r="1.5"/><circle cx="10" cy="10" r="1.5"/></svg>',
  pic:'<svg class="icogs" width="16" height="16" viewBox="0 0 16 16" shape-rendering="crispEdges"><rect x="1" y="2" width="14" height="12" fill="#fff" stroke="#000" stroke-width="1.5"/><path d="M2 13l4-5 3 3 2-2 4 4z" fill="#3a8"/><circle cx="11" cy="5" r="1.5" fill="#f90"/></svg>',
  doc:'<svg class="icogs" width="16" height="16" viewBox="0 0 16 16" shape-rendering="crispEdges"><path d="M2 1h8l4 4v10H2z" fill="#fff" stroke="#000" stroke-width="1.5"/><path d="M4 7h8M4 9h8M4 11h6" stroke="#000"/></svg>'
};
const ico = (gs, t8) => IC[gs] + `<span class="ico8">${t8}</span>`;
const iconFor = d => d.kind === "audio" ? ico("note","♪") : d.kind === "picture" ? ico("pic","☼") : d.kind === "other" ? ico("doc","·") : d.blocks > 1600 ? ico("hd","▬") : ico("floppy","◘");

/* ------------------------------------------------------------ chrome: theme, language, tips */
/* Four looks: "8" = Apple //e green screen, "gs" = IIGS Finder,
   "pro" = Modern (1.20), plain and readable for long work sessions,
   "iii" = Apple /// (1.21): the Modern layout dressed in the Apple ///'s
   putty case, brown keyboard and Monitor /// green (body.tpro.tiii). */
const LOOKS = ["pro", "iii", "8", "gs"];
function setTheme(t) {
  if (!LOOKS.includes(t)) t = "8";
  document.body.classList.toggle("t8", t === "8");
  document.body.classList.toggle("tgs", t === "gs");
  document.body.classList.toggle("tpro", t === "pro" || t === "iii");
  document.body.classList.toggle("tiii", t === "iii");
  localStorage.coedTheme = t;
  const dark = window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches;
  const m = document.querySelector('meta[name="theme-color"]');
  if (m) m.content = t === "pro" ? (dark ? "#1a1d22" : "#ffffff") : t === "iii" ? "#4a3b2c" : t === "gs" ? "#ffffff" : "#000000";
  paintChrome();
}
const lookName = t => ({pro: T("Moderne", "Modern"), iii: "Apple ///", "8": "Apple //e", gs: "Apple IIGS"})[t];
async function lookDialog() {
  const cur = localStorage.coedTheme || "8";
  const sw = {
    pro: `<div class="sw spro"><i>CoED · ${T("Disques", "Disks")}</i><i><b>${T("Mes disques", "My disks")}</b><br>Total Replay · 32 Mo</i></div>`,
    iii: `<div class="sw siii"><i>apple ///</i><i><b>${T("Mes disques", "My disks")}</b><br>Business BASIC · 140K</i></div>`,
    "8": `<div class="sw s8"><i>COED  ${T("DISQUES", "DISKS")}</i><i>]CATALOG<br>TOTAL REPLAY  32M</i></div>`,
    gs: `<div class="sw sgs"><i>CoED  ${T("Disques", "Disks")}</i><i>Total Replay 32M</i></div>`};
  const desc = {pro: T("Sobre et lisible, pour travailler. Clair ou sombre selon l'appareil.", "Plain and readable, for work. Light or dark like the device."),
    iii: T("Aussi lisible que Moderne, aux couleurs de l'Apple /// : boîtier mastic, clavier brun, écran vert.", "As readable as Modern, in Apple /// colors: putty case, brown keyboard, green screen."),
    "8": T("L'écran vert (ou ambre, ou blanc) de l'Apple //e.", "The green (or amber, or white) Apple //e screen."),
    gs: T("Le Finder du IIGS, noir et blanc avec un peu de couleur.", "The IIGS Finder, black and white with a touch of color.")};
  const h = `<div class="looks">${LOOKS.map(k => `<button class="look${k === cur ? " on" : ""}" data-look="${k}">${sw[k]}<div class="ln">${lookName(k)}</div><div class="ld">${desc[k]}</div></button>`).join("")}</div>
    <p class="mute" style="margin:12px 0 0">${T("Le choix est gardé dans ce navigateur : chaque ordinateur, iPhone ou iPad garde le sien. Le logo en haut à gauche rouvre ce choix.", "The choice is kept in this browser: each computer, iPhone or iPad keeps its own. The logo at the top left opens this choice again.")}</p>`;
  const p = dialog(T("Apparence", "Look"), h, [{label: T("Fermer", "Close"), primary: true, value: null}]);
  $$("#dlgB .look").forEach(b => b.onclick = () => { setTheme(b.dataset.look); $$("#dlgB .look").forEach(x => x.classList.toggle("on", x === b)); });
  await p;
}
const PHOS = ["green","amber","white"];
function setPhos(p) { PHOS.forEach(x => document.body.classList.remove(x)); if (p !== "green") document.body.classList.add(p); localStorage.coedPhos = p; paintChrome(); }
function setTips(on) { document.body.classList.toggle("notips", !on); localStorage.coedTips = on ? "1" : "0"; paintChrome(); }
async function setLang(l) {
  LANG = l; document.documentElement.lang = l;
  try { await api("/api/lang", {lang: l}); } catch (e) {}
  paintChrome(); renderTabs(); if (ME.ok) { refreshStatus(); show(); } else showLogin();
}
/* The ED family mark (docs/brand, tools/mklogo.py). mark.svg has one path
   per color class, painted by style.css: phosphor in the 8-bit look,
   stripes in the IIGS look. A custom COED_NAME shows as text instead. */
let MARK = null;
function paintLogo() {
  const name = S.app || ME.app || "CoED";
  if (name === "CoED" && MARK) { $("#logo").innerHTML = MARK; $("#logo").setAttribute("aria-label", name); }
  else $("#logo").innerHTML = esc(name) + '<span class="cursor">█</span>';
}
fetch("mark.svg").then(r => r.ok ? r.text() : null).then(t => { if (t) { MARK = t; paintLogo(); } }).catch(() => {});
function paintChrome() {
  const v = ME.version || S.web || "";
  $("#ver").textContent = v ? "v" + v : "";
  $("#ver").title = T("Version de CoED (ACIM ", "CoED version (ACIM ") + (S.version || "?") + ")" + (can("admin") ? T(" · cliquez pour mettre à jour", " · click to update") : "");
  $("#ver").style.cursor = can("admin") ? "pointer" : "";
  $("#ver").onclick = () => updateDialog();
  $("#sigver").textContent = v ? " · v" + v : "";
  paintLogo();
  $("#logo").title = T("Changer d'apparence", "Change the look");
  const two = (long, short) => `<span class="long">${long}</span><span class="short">${short}</span>`;
  const look = LOOKS.includes(localStorage.coedTheme) ? localStorage.coedTheme : "8";
  $("#themeBtn").innerHTML = two(T("Apparence : ", "Look: ") + lookName(look), look === "pro" ? "Aa" : look === "iii" ? "///" : look === "gs" ? "IIGS" : "//e");
  $("#themeBtn").title = T("Apparence : Moderne, Apple ///, Apple //e ou IIGS", "Look: Modern, Apple ///, Apple //e or IIGS");
  const p = localStorage.coedPhos || "green";
  $("#phosBtn").textContent = {green: T("VERT","GREEN"), amber: T("AMBRE","AMBER"), white: T("BLANC","WHITE")}[p];
  $("#phosBtn").title = T("Couleur du phosphore du moniteur", "Monitor phosphor color");
  $("#phosBtn").classList.toggle("hidden", look !== "8");
  $("#langBtn").textContent = LANG === "fr" ? "EN" : "FR";
  $("#langBtn").title = LANG === "fr" ? "Switch to English" : "Passer en français";
  const tips = localStorage.coedTips !== "0";
  $("#tipsBtn").innerHTML = two(tips ? T("? AIDE ON", "? TIPS ON") : T("? AIDE OFF", "? TIPS OFF"), "?");
  $("#tipsBtn").classList.toggle("on", tips);
  $("#tipsBtn").title = T("Afficher ou masquer les explications", "Show or hide the explanations");
  $("#userBtn").innerHTML = ME.user ? two(esc(ME.user) + " · " + T("Déconnexion", "Log out"), esc(ME.user) + " ⏏") : "";
  $("#userBtn").title = T("Se déconnecter", "Log out");
  $("#userBtn").classList.toggle("hidden", !ME.user);
  $$("[data-t]").forEach(el => el.textContent = {src: T("Source :", "Source:"), sharing: T("Partage :", "Sharing:"), writes: T("Écriture :", "Writes:")}[el.dataset.t]);
  $("#copyUrl").textContent = T("Copier", "Copy");
  document.title = (S.app || ME.app || "CoED") + " · CoGS";
}
$("#themeBtn").onclick = () => lookDialog();
$("#logo").onclick = () => lookDialog();
$("#phosBtn").onclick = () => setPhos(PHOS[(PHOS.indexOf(localStorage.coedPhos || "green") + 1) % 3]);
$("#langBtn").onclick = () => setLang(LANG === "fr" ? "en" : "fr");
$("#moreBtn").onclick = e => { e.stopPropagation(); $("#menubar").classList.toggle("open"); };
document.addEventListener("click", e => {
  if (!e.target.closest("#moreBtn")) $("#menubar").classList.remove("open");
  const t = e.target.closest(".tip"); if (t && !e.target.closest("button, a, input")) t.classList.toggle("open");   // phone: tap a tip to read it all
});
$("#tipsBtn").onclick = () => setTips(localStorage.coedTips === "0");
$("#userBtn").onclick = async () => { await api("/api/logout", {}); location.reload(); };
const tick = () => { $("#clock").textContent = new Date().toLocaleTimeString(loc(), {hour:"2-digit", minute:"2-digit"}); };
setInterval(tick, 1000); setTimeout(tick, 50);

/* ------------------------------------------------------------ tabs */
function tabs() {
  const t = [["lib", T("Disques","Disks")], ["cat", T("Catégories ][","Categories ][")], ["media", T("Sons & Images","Sound & Pictures")],
    ["files", "files/"], ["local", T("Catalogue Local","Catalog Local")], ["asi", "Archives"], ["log", T("Journal","Log")], ["card", T("Carte CoGS","CoGS card")]];
  if (can("admin") && ME.accounts !== undefined) t.push(["users", T("Comptes","Accounts")]);
  t.push(["help", T("Aide","Help")]);
  return t;
}
function win(id, title, inner) {
  return `<div class="win" id="${id}"><div class="title"><span class="box" ${id === "w-lib" ? "" : `title="${T("Fermer (retour aux disques)", "Close (back to the disks)")}"`}></span><span class="t">${esc(title)}</span><span class="box zoom"></span></div><div class="body">${inner}</div></div>`;
}
function renderTabs() {
  if (!ME.ok) { $("#tabs").innerHTML = ""; return; }
  $("#tabs").innerHTML = tabs().map(([k, l]) => `<button data-k="${k}" class="${k === TAB ? "on" : ""}">${esc(l)}</button>`).join("");
  $$("#tabs button").forEach(b => b.onclick = () => go(b.dataset.k));
}
function go(k) { TAB = k; localStorage.coedTab = k; renderTabs(); show(); }
async function show() {
  const m = $("#main");
  if (!tabs().find(t => t[0] === TAB)) TAB = "lib";
  try {
    if (TAB === "lib") await showLib();
    else if (TAB === "cat") await showCat();
    else if (TAB === "media") await showMedia();
    else if (TAB === "files") await showFiles();
    else if (TAB === "local") await showLocal();
    else if (TAB === "asi") await showAsimov();
    else if (TAB === "log") showLog();
    else if (TAB === "card") showCard();
    else if (TAB === "users") await showUsers();
    else if (TAB === "help") showHelp();
  } catch (e) { m.innerHTML = win("w-err", T("Erreur", "Error"), `<p>${esc(e.message)}</p>`); }
}

/* ------------------------------------------------------------ login */
function showLogin() {
  ME.ok = false; renderTabs(); $("#statusbar").classList.add("hidden");
  const app = esc(ME.app || "CoED");
  $("#main").innerHTML = `<div id="login">` + win("w-login", T("Connexion", "Log in"), `
    <p>${T(`Bienvenue sur <b>${app}</b>, la console de partage de disques Apple II de ce NAS pour la carte CoGS.`, `Welcome to <b>${app}</b>, this NAS's Apple II disk share console for the CoGS card.`)}</p>
    <div class="form">
      <label for="lU">${T("Nom", "Name")}</label><input type="text" id="lU" autocomplete="username">
      <label for="lP">${T("Mot de passe", "Password")}</label><input type="password" id="lP" autocomplete="current-password">
    </div>
    <div class="toolbar"><span class="spacer"></span><button class="btn" id="lGo">${T("Entrer", "Enter")}</button></div>
    <p class="warnc" id="lErr"></p>
    <p class="mute">${T("Pas de compte ? Demandez-en un à la personne qui gère ce NAS.", "No account? Ask the person who runs this NAS.")}</p>`) + `</div>`;
  const go = async () => {
    try { await api("/api/login", {user: $("#lU").value, password: $("#lP").value}); boot(); }
    catch (e) { $("#lErr").textContent = e.message; $("#lP").select(); }
  };
  $("#lGo").onclick = go;
  $("#lP").onkeydown = e => { if (e.key === "Enter") go(); };
  $("#lU").onkeydown = e => { if (e.key === "Enter") $("#lP").focus(); };
  setTimeout(() => $("#lU").focus(), 50);
}

/* ------------------------------------------------------------ status */
async function refreshStatus() {
  try { S = await api("/api/status"); } catch (e) { $("#sUrl").textContent = T("ACIM ne répond pas", "ACIM is not answering") + " (" + e.message + ")"; return; }
  $("#sUrl").textContent = S.url;
  paintSwitches(); paintChrome();
  const pl = (n, one, many) => n + " " + (n > 1 ? many : one);
  const sz = S.disks_bytes != null ? mb(S.disks_bytes) + ", " : "";
  $("#sCounts").innerHTML = T(`${pl(S.disks, "disque", "disques")} (${sz}${pl(S.bootable, "démarrable", "démarrables")}) · ${pl(S.tracks, "son", "sons")} · ${pl(S.pictures, "image", "images")} · ${pl(S.files, "fichier", "fichiers")}`,
                              `${S.disks === 1 ? "1 disk" : S.disks + " disks"} (${sz}${S.bootable} bootable) · ${S.tracks === 1 ? "1 track" : S.tracks + " tracks"} · ${S.pictures === 1 ? "1 picture" : S.pictures + " pictures"} · ${S.files === 1 ? "1 file" : S.files + " files"}`) +
    (S.disk_free != null ? ` · <span class="mute">${T("libre", "free")} ${mb(S.disk_free)}</span>` : "");
  const pend = S.pending_audio + S.pending_pictures;
  paintUpdates();
  $("#sConv").textContent = S.converting ? T("Conversion : ", "Converting: ") + S.converting + (pend ? " (+" + pend + ")" : "") : "";
}
function paintUpdates() {
  const u = S.updates || {}, el = $("#sUpd");
  const bits = [];
  if (u.coed_newer) bits.push(T(`CoED ${u.coed_latest} disponible`, `CoED ${u.coed_latest} available`));
  if (u.acim_newer) bits.push(T("ACIM plus récent disponible", "newer ACIM available"));
  const W = S.watch || {}, lc = W.local || {};
  if (W.fw_old) bits.push(T(`firmware ${W.fw_latest} pour la carte`, `card firmware ${W.fw_latest}`));
  if (lc.checked && !lc.error && !lc.uptodate && !lc.stale) bits.push(T("nouveautés sur a2cogs", "new on a2cogs"));
  el.textContent = bits.length && can("admin") ? "★ " + bits.join(" · ") : "";
  const g = $("#sGuide");
  if (g) { g.innerHTML = (W.cards || []).length ? "" : `☞ <a href="#" id="sGuideA">${T("La carte arrive ? Guide de premier démarrage", "Card on its way? First start guide")}</a>`;
           if (S.wishes) g.innerHTML += ` <a href="#" id="sWishA" class="warnc">★ ${T(`${S.wishes} souhait${S.wishes > 1 ? "s" : ""} trouvé${S.wishes > 1 ? "s" : ""}`, `${S.wishes} wish${S.wishes > 1 ? "es" : ""} found`)}</a>`;
           if ($("#sWishA")) $("#sWishA").onclick = e => { e.preventDefault(); wishDialog(); };
           if ($("#sGuideA")) $("#sGuideA").onclick = e => { e.preventDefault(); go("card"); }; }
  const self = S.self || {};
  if (self.newer && !u.coed_newer) bits.unshift(T(`CoED ${self.latest} disponible`, `CoED ${self.latest} available`));
  el.textContent = bits.length && can("admin") ? "★ " + bits.join(" · ") : "";
  if (self.enabled) {
    el.title = T("Cliquez pour mettre à jour CoED depuis la console", "Click to update CoED from the console");
    el.onclick = updateDialog;
    return;
  }
  el.title = T("Rien n'est installé automatiquement. Voir « Mettre à jour » dans le README : reconstruire l'image Docker.",
               "Nothing is installed automatically. See \"Updating\" in the README: rebuild the Docker image.");
  el.onclick = () => window.open(LANG === "fr" ? "https://github.com/depecheminds/CoED/blob/main/LISEZMOI.md#10-mise-%C3%A0-jour-autres-machines-r%C3%A9glages"
                                               : "https://github.com/depecheminds/CoED#10-updating-other-machines-settings-reference", "_blank", "noopener");
}
function paintSwitches() {
  const sh = $("#sShare"), wr = $("#sWrite");
  sh.textContent = S.sharing ? T("● ACTIF", "● ON") : T("○ ARRÊTÉ", "○ OFF"); sh.classList.toggle("on", !!S.sharing);
  sh.title = T("Partage : la carte voit (ou non) ce NAS. ", "Sharing: whether the card sees this NAS. ") + (S.sharing_state || "");
  wr.textContent = S.writable ? T("🔓 AUTORISÉE", "🔓 ALLOWED") : T("🔒 LECTURE SEULE", "🔒 READ-ONLY"); wr.classList.toggle("on", !!S.writable);
  wr.title = T("Autoriser la carte à écrire dans les images (sauvegardes, scores). Coupé : cadenas sur le Finder du IIGS.", "Let the card write into the disk images (saves, high scores). Off: a lock badge on the IIGS Finder.");
  sh.disabled = wr.disabled = !can("admin");
}
$("#copyUrl").onclick = () => { navigator.clipboard && navigator.clipboard.writeText(S.url); toast(T("URL copiée : ", "URL copied: ") + S.url); };
$("#sShare").onclick = async () => {
  if (S.sharing && !await confirmBox(T("Arrêter le partage ?", "Stop sharing?"), T(
    "<p>La carte ne verra plus ce partage. Environ 15 secondes plus tard, elle vide chaque lecteur qui en venait (le Finder grise ces icônes). Redémarrer le partage ne les remonte pas : il faudra remonter le disque depuis CoGS Config.</p>",
    "<p>The card stops seeing this share. About 15 seconds later it empties every drive that came from it (the Finder dims those icons). Starting the share again does not bring them back: mount the disk again from CoGS Config.</p>"), T("Arrêter", "Stop"))) return;
  await act("sharing", {on: !S.sharing}); refreshStatus();
};
$("#sWrite").onclick = async () => {
  await act("writable", {on: !S.writable}, S.writable ? T("Lecture seule : la carte affiche le cadenas sous quelques secondes.", "Read-only: the card shows the lock within a few seconds.") : T("Écriture autorisée.", "Writes allowed."));
  refreshStatus();
};

/* ------------------------------------------------------------ live (log, LEDs) */
let SEQ = 0, LOGLINES = [], CARDS = [], LEDS = {};
async function pollLive() {
  if (!ME.ok) return;
  try {
    const L = await api("/api/live?since=" + SEQ);
    if (L.seq < SEQ) { SEQ = 0; LOGLINES = []; }
    let rescanned = false;
    L.lines.forEach(x => { LOGLINES.push(x.t); if (/: \d+ disk image\(s\)/.test(x.t)) rescanned = true; });
    if (LOGLINES.length > 1500) LOGLINES = LOGLINES.slice(-1000);
    SEQ = L.seq; CARDS = L.cards; LEDS = L.leds; NOW = L.now || []; JOBS = L.jobs || [];
    paintNow(); paintJobs();
    JOBS.forEach(j => { if (j.state === "done" && !JOBSDONE[j.id]) { JOBSDONE[j.id] = 1; if (Date.now() / 1000 - j.started < 900) { toast(T("Importé : ", "Imported: ") + j.files.join(", ")); rescanned = true; } } });
    S.sharing = L.sharing; S.writable = L.writable; paintSwitches();
    const act30 = L.cards.filter(c => c.ago < 30).length;
    $("#sTraffic").textContent = T(`${L.requests} requêtes · ${mb(L.served)} servis`, `${L.requests} requests · ${mb(L.served)} served`) + (act30 ? T(` · ${act30} carte(s) active(s)`, ` · ${act30} card(s) active`) : "");
    paintLeds();
    if (TAB === "log") { appendLog(L.lines); paintCards(); }
    if (TAB === "local") paintLocalJob(L.local);
    if (rescanned && (TAB === "lib" || TAB === "media") && !dlgResolve) { LIB = null; show(); refreshStatus(); }
  } catch (e) {}
}
function paintLeds() { $$("[data-led]").forEach(el => { const k = LEDS[el.dataset.led]; el.className = "led" + (k ? " " + k : ""); }); }

/* ============================================================ DISKS / LIBRARY */
let MOSAIC = !!localStorage.coedMosaic;
let CUR = "", KIND = "all", Q = "", SEL = null, SORT = "name", LIBSEEN = false, NOW = [], JOBS = [], JOBSDONE = {};
async function loadLib() { LIB = await api("/api/library"); return LIB; }
function libItems() {
  const items = [];
  LIB.disks.forEach(d => items.push(Object.assign({kind:"disk"}, d)));
  LIB.tracks.forEach(t => items.push({kind:t.kind, rel:t.source || t.served, served:t.served, folder:t.folder, name:t.name, bytes:t.bytes, secs:t.secs, native:t.native, file:(t.source||t.served).split("/").pop()}));
  LIB.others.forEach(o => items.push(Object.assign({kind:"other", name:o.file}, o)));
  return items;
}
const under = (f, cur) => !cur || f === cur || f.startsWith(cur + "/");
async function showLib() {
  if (!LIB) await loadLib();
  if (ME.home && !LIBSEEN) { CUR = ME.home; LIBSEEN = true; }
  $("#main").innerHTML = `<div id="nowbar" class="nowbar"></div><div id="daily" class="daily"></div>` + win("w-lib", T("Bibliothèque", "Library") + "  ·  " + (S.root || ""), `
    ${tip(`Voici le dossier que la carte CoGS voit sur ce NAS. Chaque <b>image disque</b> (.po, .2mg, .hdv, en ordre ProDOS, 32 Mo maximum) apparaît sur l'Apple II dans Browse Disks, touche ${kbd("Y")}. Un <b>B</b> veut dire qu'elle démarre toute seule. <span class="mouse-only">Double-cliquez une image pour ouvrir sa <b>fiche</b> (écran titre, notes, versions, CATALOG), ou faites un <b>clic droit</b> dessus pour tout ce qu'on peut en faire. Glissez des fichiers depuis votre ordinateur sur la liste ou sur un dossier pour les envoyer.</span><span class="touch-only">Touchez une image : la barre du bas la lance ou ouvre sa <b>Fiche</b>, et <b>Plus</b> donne le reste. <b>+ Ajouter</b>, puis <b>Depuis cet appareil…</b>, ouvre Photos ou Fichiers pour envoyer depuis l'iPhone ou l'iPad.</span>`,
          `This is the folder the CoGS card sees on this NAS. Every <b>disk image</b> (.po, .2mg, .hdv, ProDOS order, 32 MB max) shows up on the Apple II in Browse Disks, key ${kbd("Y")}. A <b>B</b> means it boots by itself. <span class="mouse-only">Double-click an image to open its <b>card</b> (title screen, notes, versions, CATALOG), or <b>right-click</b> it for everything you can do with it. Drag files from your computer onto the list or onto a folder to upload them.</span><span class="touch-only">Tap an image: the bottom bar runs it or opens its <b>Card</b>, and <b>More</b> holds the rest. <b>+ Add</b>, then <b>From this device…</b>, opens Photos or Files to send from the iPhone or iPad.</span>`)}
    <div class="toolbar libbar">
      <button class="btn needs-user" id="bAdd" aria-haspopup="menu" title="${T("Créer un disque ou un dossier, importer d'un ordinateur, du web, d'Asimov…", "Create a disk or a folder, import from a computer, the web, Asimov…")}">+ ${T("Ajouter", "Add")} ▾</button>
      <input type="text" id="q" placeholder="${T("Rechercher", "Search")}" value="${esc(Q)}" style="width:220px">
      <select id="kind" title="${T("Filtrer par type", "Filter by kind")}">${[["all",T("Tout","All")],["fav",T("★ Favoris","★ Favorites")],["plays",T("▶ Les plus joués","▶ Most played")],["recent",T("⏱ Derniers lancés","⏱ Last played")],["disk",T("Disques","Disks")],["m8",T("Pour //e et ][+","For //e and ][+")],["mgs",T("IIGS seulement","IIGS only")],["m3","Apple ///"],["audio",T("Sons","Sound")],["picture",T("Images","Pictures")],["other",T("Ignorés","Skipped")]].map(([k,l]) => `<option value="${k}" ${k===KIND?"selected":""}>${l}</option>`).join("")}</select>
      <span class="spacer"></span>
      <span class="seg" role="group" aria-label="${T("Affichage", "View")}"><button class="btn${MOSAIC ? "" : " on"}" id="bList" aria-pressed="${!MOSAIC}" title="${T("Afficher les disques en liste", "Show the disks as a list")}">☰ ${T("Liste", "List")}</button><button class="btn${MOSAIC ? " on" : ""}" id="bMos" aria-pressed="${MOSAIC}" title="${T("Afficher les disques en mosaïque de jaquettes", "Show the disks as a wall of box covers")}">▦ ${T("Mosaïque", "Mosaic")}</button></span>
      <button class="btn" id="bNext" title="${T("Choisir depuis l'iPhone les jeux qui attendent sur l'Apple II (catégorie > A JOUER)", "Pick from the iPhone the games waiting on the Apple II (> A JOUER category)")}">📲 ${T("À jouer", "Play next")}${S.next ? ` <b>${S.next}</b>` : ""}</button>
      <button class="btn" id="bTools" aria-haspopup="menu" title="${T("Ranger, doublons, mur, soirée, Apple ///, sauvegarde, corbeille", "Tidy up, duplicates, wall, party, Apple ///, backup, trash")}">${T("Outils", "Tools")} ▾</button>
    </div>
    <div id="jobs"></div>
    <div class="toolbar" id="selbar"></div>
    <div class="cols">
      <div class="tree" id="tree"></div>
      <div class="listwrap" id="listwrap"><table class="list" id="list"></table></div>
    </div>
    <p class="mute" style="margin:8px 0 0">${T(`Le chip <span class="chip on">][</span> marque les dossiers que la carte montre comme <b>catégories</b> (onglet Catégories). Voyant <span class="led r"></span> vert : la carte lit ce disque ; <span class="led w"></span> ambre : elle y écrit.`,
      `The <span class="chip on">][</span> chip marks the folders the card shows as <b>categories</b> (Categories tab). Light <span class="led r"></span> green: the card is reading that disk; <span class="led w"></span> amber: it is writing to it.`)}</p>`);
  $("#bAdd").onclick = e => openMenu(e.currentTarget, addMenu());
  $("#bTools").onclick = e => openMenu(e.currentTarget, toolsMenu());
  const view = m => { MOSAIC = m; localStorage.coedMosaic = m ? 1 : ""; showLib(); };
  $("#bList").onclick = () => view(false); $("#bMos").onclick = () => view(true);
  $("#bNext").onclick = nextDialog;
  $("#q").oninput = e => { Q = e.target.value; paintList(); };
  $("#kind").onchange = e => { KIND = e.target.value; paintList(); };
  paintTree(); paintList(); paintSel(); paintNow(); paintJobs(); paintDaily();
  if (can("user")) dropZone($("#listwrap"), () => CUR);
}
function paintTree() {
  const t = $("#tree");
  const tot = LIB.disks.length + LIB.tracks.length;
  let h = `<div class="tnode ${CUR === "" ? "sel" : ""}" data-f="">${ico("hd","▓")}<b>${T("Toute la bibliothèque", "Whole library")}</b><span class="n">${tot}</span></div>`;
  LIB.folders.forEach(f => {
    const depth = f.path.split("/").length;
    const name = f.path.split("/").pop();
    const lab = f.cat && f.label && f.label !== name ? ` <span class="mute">“${esc(f.label)}”</span>` : "";
    const n = f.disks + f.audio + f.pictures;
    const mine = ME.home && f.path === ME.home ? ` <span class="badge">${T("à vous", "yours")}</span>` : "";
    h += `<div class="tnode ${CUR === f.path ? "sel" : ""}" data-f="${esc(f.path)}" style="padding-left:${4 + depth * 14}px">${ico("folder","▒")}<span>${esc(name)}${lab}${mine}</span><span class="chip ${f.cat ? "on" : ""}" data-c="${esc(f.path)}" title="${f.cat ? T("Catégorie sur l'Apple II : cliquer pour l'enlever", "Category on the Apple II: click to remove") : T("Cliquer pour en faire une catégorie sur l'Apple II", "Click to make it a category on the Apple II")}">][</span><span class="n">${n || (f.empty ? T("vide", "empty") : 0)}</span></div>`;
  });
  t.innerHTML = h;
  $$(".tnode", t).forEach(el => {
    el.onclick = e => { if (e.target.dataset.c !== undefined) return; CUR = el.dataset.f; SEL = null; paintTree(); paintList(); paintSel(); };
    el.oncontextmenu = e => {
      if (!can("user")) return;
      e.preventDefault();
      if (CUR !== el.dataset.f || SEL) { CUR = el.dataset.f; SEL = null; paintTree(); paintList(); paintSel(); }
      openMenu({x: e.clientX, y: e.clientY}, folderMenu(CUR), CUR || T("Toute la bibliothèque", "Whole library"));
    };
    if (can("user")) dropZone(el, () => el.dataset.f);
  });
  $$(".chip", t).forEach(c => c.onclick = async e => {
    e.stopPropagation();
    if (!can("admin")) return toast(T("Réservé aux admins.", "Admins only."));
    await act("category", {path: c.dataset.c}); LIB = await loadLib(); paintTree();
  });
}
function filtered() {
  const q = Q.trim().toLowerCase();
  let it = libItems().filter(x => under(x.folder, CUR) && (KIND === "all" ? (x.kind !== "other" || x.code) : KIND === "fav" ? (x.flags & 1) : KIND === "plays" || KIND === "recent" ? x.plays > 0 : KIND === "m8" ? x.mach === "8" || x.mach === "8e" : KIND === "mgs" ? x.mach === "gs" : KIND === "m3" ? x.mach === "iii" : x.kind === KIND));
  if (q) it = it.filter(x => (x.name + " " + x.file + " " + (x.volume||"") + " " + x.folder).toLowerCase().includes(q));
  const key = {name: x => x.name.toLowerCase(), size: x => -x.bytes, date: x => -(x.mtime||0), folder: x => (x.folder + "/" + x.name).toLowerCase()}[SORT];
  it.sort((a, b) => { const A = key(a), B = key(b); return A < B ? -1 : A > B ? 1 : 0; });
  if (KIND === "plays") it.sort((a, b) => b.plays - a.plays || b.played - a.played);
  if (KIND === "recent") it.sort((a, b) => b.played - a.played);
  return it;
}
const MACHS = () => ({gs: ["IIGS", T("Disque GS/OS ou programmes IIGS : il faut un IIGS", "GS/OS disk or IIGS programs: needs a IIGS")],
  "8": ["8 bits", T("ProDOS 8 : tous les Apple II (][+, //e, IIGS) qui ont assez de mémoire", "ProDOS 8: every Apple II (][+, //e, IIGS) with enough memory")],
  "8e": ["//e enh.", T("ProDOS 2.0 : il faut un //e amélioré (65C02), un IIc ou un IIGS ; pas de ][+", "ProDOS 2.0: needs an enhanced //e (65C02), a IIc or a IIGS; not a ][+")],
  iii: ["Apple ///", T("Disque SOS : pour l'Apple ///, dans le dossier iii (pas pour un Apple II)", "SOS disk: for the Apple ///, in the iii folder (not for an Apple II)")]});
function machTag(x) {
  const m = x.kind === "disk" && MACHS()[x.mach];
  return m ? ` <span class="mute" title="${esc(m[1])}">· ${m[0]}</span>` : "";
}
function paintList() {
  const it = filtered();
  const t = $("#list");
  if (MOSAIC) return paintMosaic(it, t);
  t.classList.remove("hidden"); if ($("#mosaic")) $("#mosaic").remove();
  let h = `<tr><th></th><th></th><th title="${T("Démarre tout seul", "Boots by itself")}">B</th><th data-s="name">${T("Nom","Name")}</th><th title="${T("Nom du volume ProDOS", "ProDOS volume name")}">Volume</th><th data-s="size" class="num">${T("Taille","Size")}</th><th class="num" title="${T("Blocs de 512 octets", "512-byte blocks")}">${T("Blocs","Blocks")}</th><th data-s="folder">${T("Dossier","Folder")}</th><th data-s="date">${T("Modifié","Modified")}</th></tr>`;
  it.forEach((x, i) => {
    const led = x.kind === "disk" ? `<span class="led" data-led="${esc(x.rel)}"></span>` : "";
    const extra = x.kind === "audio" ? mmss(x.secs) : x.kind === "picture" ? "SHR" : x.kind === "other" ? `<span class="warnc">${esc(whyText(x))}</span>` : (x.volume ? "/" + esc(x.volume) : "");
    h += `<tr class="row ${SEL && SEL.rel === x.rel && SEL.kind === x.kind ? "sel" : ""}${x.kind === "other" && x.code ? " skip" : ""}" data-i="${i}"><td>${led}</td><td>${iconFor(x)}</td><td>${x.boot ? "B" : ""}</td>
      <td class="name" title="${esc(x.file)}">${x.flags & 1 ? '<span class="star">★</span> ' : ""}${esc(x.name)}${machTag(x)}${x.flags & 2 ? ' <span class="mute" title="' + T("Fiche avec des notes", "Has notes") + '">✎</span>' : ""}${(KIND === "plays" || KIND === "recent") && x.plays ? ` <span class="mute">▶${x.plays} · ${dt(x.played)}</span>` : ""}</td><td class="${x.kind === "other" ? "why" : "nowrap"}">${extra}</td><td class="num">${mb(x.bytes)}</td><td class="num">${x.blocks || ""}</td>
      <td class="mute">${esc(x.folder)}</td><td class="nowrap mute">${dt(x.mtime)}</td></tr>`;
  });
  if (!it.length) h += `<tr><td colspan="9" class="mute" style="padding:14px">${LIB.disks.length ? T("Rien ici.", "Nothing here.") : T("Aucune image disque. Créez-en une, ou déposez vos .po / .2mg / .hdv.", "No disk images yet. Create one, or drop your .po / .2mg / .hdv files here.")}</td></tr>`;
  t.innerHTML = h;
  $$("th[data-s]", t).forEach(th => { th.title = T("Trier", "Sort"); th.onclick = () => { SORT = th.dataset.s; paintList(); }; });
  $$("tr.row", t).forEach(tr => {
    tr.onclick = () => { SEL = it[+tr.dataset.i]; $$("tr.sel", t).forEach(x => x.classList.remove("sel")); tr.classList.add("sel"); paintSel(); };
    tr.ondblclick = () => { SEL = it[+tr.dataset.i]; openItem(SEL); };
    tr.oncontextmenu = e => { tr.onclick(); rightClick(e, SEL); };
  });
  paintLeds();
}
/* The address of a disk's own picture: the one chosen on its card, else (no
   a2cogs cover) the one CoED found elsewhere. "" = use the cover, or nothing. */
const picUrl = x => x.flags & 4 ? "/api/shot?rel=" + encodeURIComponent(x.rel) : !x.cov && x.pic ? "/api/pic?rel=" + encodeURIComponent(x.rel) + "&t=" + x.pic : "";
/* Mosaic: one tile per disk, the picture chosen on its card, else its box
   cover (a2cogs catalog), else a picture found elsewhere, else its name. Pictures load as the tiles scroll in. */
function paintMosaic(it, t) {
  t.classList.add("hidden");
  let m = $("#mosaic");
  if (!m) { m = document.createElement("div"); m.id = "mosaic"; m.className = "mosaic"; t.parentNode.appendChild(m); }
  const disks = it.filter(x => x.kind === "disk");
  m.innerHTML = disks.map((x, i) => `<div class="tile${SEL && SEL.rel === x.rel ? " sel" : ""}" data-i="${i}" title="${esc(x.name)}">
      ${picUrl(x) ? `<img loading="lazy" src="${picUrl(x)}" alt="">` : x.cov ? `<canvas data-cov="${esc(x.rel)}" width="320" height="200"></canvas>` : `<div class="noart"><span class="ico">${iconFor(x)}</span><span class="vol">${esc(x.volume ? "/" + x.volume : "")}</span></div>`}
      <div class="cap">${x.boot ? "B " : ""}${x.flags & 1 ? "★ " : ""}${esc(x.name)}</div></div>`).join("") ||
    `<p class="mute" style="padding:14px">${T("Aucun disque ici.", "No disk here.")}</p>`;
  const io = new IntersectionObserver(ents => ents.forEach(async e => {
    if (!e.isIntersecting) return; io.unobserve(e.target);
    try { const b = await (await fetch("/api/cover?rel=" + encodeURIComponent(e.target.dataset.cov))).arrayBuffer(); drawSHR(e.target, b, b.byteLength >= 32768 ? 32256 : 32200); } catch (er) {}
  }));
  $$("canvas[data-cov]", m).forEach(c => io.observe(c));
  $$(".tile", m).forEach(el => {
    el.onclick = () => { SEL = disks[+el.dataset.i]; $$(".tile.sel", m).forEach(y => y.classList.remove("sel")); el.classList.add("sel"); paintSel(); };
    el.ondblclick = () => { SEL = disks[+el.dataset.i]; openItem(SEL); };
    el.oncontextmenu = e => { el.onclick(); rightClick(e, SEL); };
  });
}
const WHY = {
  prodos: () => T("ProDOS rangé en ordre DOS : CoED le convertit tout seul en .po dans quelques secondes", "ProDOS stored in DOS order: CoED turns it into a .po by itself within seconds"),
  dos33: () => T("disquette DOS 3.3 : la carte est un lecteur de blocs ProDOS, DOS 3.3 ne peut pas démarrer dessus", "DOS 3.3 floppy: the card is a ProDOS block drive, DOS 3.3 cannot boot from it"),
  nib: () => T("image « nibble » : CoED essaie de la lire secteur par secteur pour en faire un .po, dans quelques secondes", "nibble image: CoED tries to read it sector by sector into a .po, within seconds"),
  woz: () => T("image WOZ : CoED essaie de la lire secteur par secteur pour en faire un .po, dans quelques secondes", "WOZ image: CoED tries to read it sector by sector into a .po, within seconds"),
  bits_protected: () => T("disquette protégée contre la copie (ou abîmée) : des secteurs ne se lisent pas, la carte ne pourra pas la lancer", "copy-protected (or damaged) floppy: some sectors cannot be read, the card will not run it"),
  bits_dos33: () => T("disquette DOS 3.3 lue sans erreur, mais la carte ne démarre pas DOS 3.3", "DOS 3.3 floppy, read without error, but the card does not start DOS 3.3"),
  bits_d13: () => T("DOS 3.2 (13 secteurs) : trop ancien pour la carte", "DOS 3.2 (13 sectors): too old for the card"),
  bits_notprodos: () => T("lue sans erreur, mais pas un disque ProDOS (format maison d'un jeu ?)", "read without error, but not a ProDOS disk (a game's own format?)"),
  bits_bad: () => T("fichier que CoED n'a pas pu lire", "file CoED could not read"),
  shrinkit: () => T("archive ShrinkIt : CoED la décompresse toute seule en .po dans quelques secondes", "ShrinkIt archive: CoED unpacks it into a .po by itself within seconds"),
  shrinkit_bad: () => T("archive que CoED n'a pas pu ouvrir : essayez CiderPress II", "archive CoED could not open: try CiderPress II"),
  d13: () => T("DOS 3.2 (13 secteurs) : trop ancien pour la carte", "DOS 3.2 (13 sectors): too old for the card"),
  unknown: () => T("aucun volume ProDOS reconnu dedans", "no ProDOS volume found inside"),
};
const WHYMORE = {
  dos33: () => T("Pour l'utiliser : ouvrez-la avec CiderPress II, copiez ses fichiers sur un disque ProDOS (créez-en un ici), puis déposez ce .po.", "To use it: open it in CiderPress II, copy its files to a ProDOS disk (make one here), then drop that .po."),
  bits_protected: () => T("▶ Lancer ici peut souvent la lancer quand même. Cherchez une version « cracked » sur Asimov pour la carte.", "▶ Run here can often start it anyway. Look for a “cracked” version on Asimov for the card."),
  bits_dos33: () => T("Pour l'utiliser : ouvrez-la avec CiderPress II, copiez ses fichiers sur un disque ProDOS (créez-en un ici), puis déposez ce .po.", "To use it: open it in CiderPress II, copy its files to a ProDOS disk (make one here), then drop that .po."),
  bits_notprodos: () => T("▶ Lancer ici peut la lancer.", "▶ Run here can start it."),
};
function whyText(x) {
  if (x.code && WHY[x.code]) return WHY[x.code]() + (x.detail ? ` (${x.detail})` : "");
  const e = (x.file.split(".").pop() || "").toLowerCase();
  if (["dsk","do"].includes(e)) return T("DOS 3.3 : la carte ne monte que l'ordre ProDOS", "DOS 3.3: the card mounts ProDOS order only");
  if (["woz","nib"].includes(e)) return T("image de piste brute : CoED essaie d'en faire un .po", "raw track image: CoED tries to turn it into a .po");
  if (["mp3","m4a","wav","aif","aiff","flac","ogg"].includes(e)) return T("son en attente de conversion (ou échec)", "sound waiting for conversion (or failed)");
  if (["jpg","jpeg","png","gif","webp","bmp"].includes(e)) return T("image en attente de conversion (ou échec)", "picture waiting for conversion (or failed)");
  if (["po","hdv","2mg"].includes(e)) return T("image disque illisible", "unreadable disk image");
  return T("ignoré par ACIM", "ignored by ACIM");
}
/* ------------------------------------------------------------ menus (1.30)
   One small menu for the whole library: under a button, at the mouse on a
   right click, as a sheet at the bottom of a phone. An item is
   {t: text, d: one line of help, fn, need: "user"|"admin", danger}, or
   {h: heading}. What the account may not do is left out. */
let menuOff = null;
const menuItems = items => {
  const ok = items.filter(m => m && (m.h || !m.need || can(m.need)));
  return ok.filter((m, i) => !m.h || (ok[i + 1] && !ok[i + 1].h));   // no heading over nothing
};
function closeMenu(refocus) { if (menuOff) menuOff(refocus); }
function openMenu(at, items, title) {
  const el = at instanceof Element ? at : null, again = el && el.getAttribute("aria-expanded") === "true";
  closeMenu();
  if (again) return;   // a second press on the button closes its menu
  items = menuItems(items);
  if (!items.length) return;
  const back = el || document.activeElement;
  const w = document.createElement("div"); w.id = "menuBack";
  w.innerHTML = `<div id="menu" role="menu"${title ? ` aria-label="${esc(title)}"` : ""}>${title ? `<div class="mt">${esc(title)}</div>` : ""}${items.map((m, i) => m.h ? `<div class="mh">${esc(m.h)}</div>` : `<button role="menuitem" tabindex="-1" class="mi${m.danger ? " danger" : ""}" data-m="${i}"><span>${esc(m.t)}</span>${m.d ? `<small>${esc(m.d)}</small>` : ""}</button>`).join("")}</div>`;
  document.body.appendChild(w);
  const box = $("#menu", w), all = $$(".mi", box);
  if (el) el.setAttribute("aria-expanded", "true");
  const r = el ? el.getBoundingClientRect() : {left: at.x, right: at.x, top: at.y, bottom: at.y};
  const W = document.documentElement.clientWidth, H = window.innerHeight, bw = box.offsetWidth, bh = box.offsetHeight;
  if (!matchMedia("(max-width:640px)").matches) {
    const left = r.left + bw > W - 8 ? r.right - bw : r.left;
    const top = r.bottom + 4 + bh <= H - 8 ? r.bottom + 4 : r.top - 4 - bh >= 8 ? r.top - 4 - bh : H - 8 - bh;
    box.style.left = Math.max(8, Math.min(left, W - 8 - bw)) + "px";
    box.style.top = Math.max(8, top) + "px";
  }
  const away = () => closeMenu();
  menuOff = refocus => {
    menuOff = null; w.remove(); window.removeEventListener("resize", away);
    if (el) el.removeAttribute("aria-expanded");
    if (refocus && back && back.isConnected) back.focus();
  };
  window.addEventListener("resize", away);
  w.onmousedown = e => { if (e.target === w) { e.preventDefault(); closeMenu(); } };
  w.oncontextmenu = e => { e.preventDefault(); if (e.target === w) closeMenu(); };
  all.forEach(b => { b.onclick = () => { const m = items[+b.dataset.m]; closeMenu(true); m.fn(); }; b.onmouseenter = () => b.focus({preventScroll: true}); });
  w.onkeydown = e => {
    const i = all.indexOf(document.activeElement), n = all.length;
    const to = {ArrowDown: (i + 1) % n, ArrowUp: i < 0 ? n - 1 : (i + n - 1) % n, Home: 0, End: n - 1}[e.key];
    if (to !== undefined) { e.preventDefault(); all[to].focus(); }
    else if (e.key === "Escape" || e.key === "Tab") { e.preventDefault(); e.stopPropagation(); closeMenu(true); }
  };
  box.tabIndex = -1; box.focus({preventScroll: true});
}
const addMenu = () => [
  {h: T("Créer", "Create")},
  {t: T("Nouvelle image ProDOS…", "New ProDOS disk…"), d: T("Un disque vierge et formaté", "A blank, formatted disk"), fn: newDisk, need: "user"},
  {t: T("Nouveau dossier…", "New folder…"), fn: newFolder, need: "user"},
  {t: "Compilation…", d: T("Plusieurs jeux sur un seul disque dur, avec un menu", "Several games on one hard disk, with a menu"), fn: compileDisk, need: "user"},
  {h: T("Importer", "Import")},
  {t: T("Depuis cet appareil…", "From this device…"), d: T("Ou glissez les fichiers sur la liste", "Or drop the files on the list"), fn: () => pickUpload(CUR), need: "user"},
  {t: T("Depuis le web…", "From the web…"), d: T("Coller l'adresse d'une image disque", "Paste the address of a disk image"), fn: webImport, need: "user"},
  {t: "Asimov…", d: T("Parcourir la grande archive Apple II", "Browse the big Apple II archive"), fn: asimov, need: "user"},
  {t: "apple3.org…", d: T("Les disques Apple ///, rangés dans le dossier iii", "The Apple /// disks, put in the iii folder"), fn: apple3Archive, need: "user"}];
const toolsMenu = () => [
  {h: T("Organiser", "Organize")},
  {t: T("Ranger…", "Tidy up…"), d: T("Proposer un dossier pour chaque disque", "Suggest a folder for each disk"), fn: tidyUp, need: "user"},
  {t: T("Doublons…", "Duplicates…"), d: T("Trouver les disques en double", "Find the disks you have twice"), fn: dupesDialog},
  {t: T("Rescanner", "Rescan"), d: T("Relire le dossier maintenant", "Read the folder again now"), fn: async () => { await act("rescan").catch(() => {}); LIB = null; await showLib(); refreshStatus(); }},
  {h: T("Autour des jeux", "Around the games")},
  {t: "🏆 " + T("Mur…", "Wall…"), d: T("Qui a joué à quoi cette semaine", "Who played what this week"), fn: wallDialog},
  {t: "📺 " + T("Soirée", "Party"), d: T("Le jeu en cours, en grand sur la télé", "The current game, big on the TV"), fn: partyMode},
  {t: "Apple ///…", d: T("Préparer le partage pour un Apple ///", "Get the share ready for an Apple ///"), fn: apple3Dialog},
  {h: T("Sécurité", "Safety")},
  {t: T("Sauvegarde…", "Backup…"), d: T("Copier les disques modifiés par la carte", "Copy the disks the card changes"), fn: backupDialog, need: "admin"},
  {t: T("Corbeille", "Trash") + (S.trash ? ` (${S.trash})` : "") + "…", d: T("Récupérer ce qui a été supprimé", "Get back what was deleted"), fn: showTrash, need: "admin"}];
/* What can be done with a folder, and with an item: the same list serves the
   "Plus" button of the selection bar and the right click. */
const folderMenu = f => [
  {t: T("Nouveau dossier ici…", "New folder here…"), fn: newFolder, need: "user"},
  ...(f ? [{t: T("Renommer…", "Rename…"), fn: () => renameItem({rel: f, name: f.split("/").pop(), dir: true}), need: "admin"},
    {t: T("Déplacer…", "Move…"), fn: () => moveItem({rel: f, dir: true}), need: "admin"},
    {t: T("Mettre à la corbeille…", "Move to trash…"), fn: () => deleteFolder(f), need: "admin", danger: true}] : [])];
/* The buttons kept in the selection bar: the first one is the main one. */
function mainActs(x) {
  if (x.kind === "audio") return [{t: T("Écouter", "Play"), fn: () => playTrack(x)}];
  if (x.kind === "picture") return [{t: T("Voir", "View"), fn: () => viewPicture(x)}];
  const run = canTry(x) && {t: "▶ " + T("Lancer ici", "Run here"), d: runTip(x), fn: () => tryDisk(x)};
  const card = {t: T("Fiche", "Card"), d: T("Écran titre, notes, favori, versions", "Title screen, notes, favorite, versions"), fn: () => diskCard(x)};
  if (x.kind === "disk") return [run, card].filter(Boolean);
  const conv = x.code === "prodos" && {t: T("Convertir maintenant", "Convert now"), need: "user", fn: async () => { const r = await act("convert", {rel: x.rel}, T("Converti en .po.", "Converted to .po.")); LIB = null; await showLib(); selectRel(r.rel); }};
  return [conv, run, run && card].filter(m => m && (!m.need || can(m.need)));
}
function moreActs(x) {
  const isDisk = x.kind === "disk", other = x.kind === "other";
  return [
    isDisk && x.boot && {t: "📲 " + T("À jouer sur l'Apple II", "Play on the Apple II"), d: T("Le mettre dans la liste > A JOUER de la carte", "Put it in the card's > A JOUER list"), fn: () => playNext(x.rel, x.name), need: "user"},
    isDisk && {t: "Catalog…", d: T("Voir les fichiers du disque", "See the files on the disk"), fn: () => catalog(x.rel, "")},
    {t: T("Télécharger", "Download"), fn: () => location.href = "/dl/" + encPath(x.rel)},
    isDisk && {h: T("Copier", "Copy")},
    isDisk && {t: T("Instantané", "Snapshot"), d: T("Copie datée à côté, avant un essai", "A dated copy beside it, before a try"), fn: () => snapshot(x), need: "user"},
    isDisk && {t: T("Ma copie", "My copy"), d: T("Pour vos sauvegardes et vos scores à vous", "For your own saves and high scores"), fn: () => myCopy({rel: x.rel}), need: "user"},
    {h: T("Fichier", "File")},
    !other && {t: T("Renommer…", "Rename…"), fn: () => renameItem(x), need: "admin"},
    !other && {t: T("Déplacer…", "Move…"), fn: () => moveItem(x), need: "admin"},
    {t: T("Mettre à la corbeille…", "Move to trash…"), fn: () => deleteItem(x), need: "admin", danger: true}];
}
const itemMenu = x => mainActs(x).map(m => Object.assign({}, m, {d: ""})).concat(moreActs(x));
function rightClick(e, x) { e.preventDefault(); openMenu({x: e.clientX, y: e.clientY}, itemMenu(x), x.name); }
function paintSel() {
  const b = $("#selbar"), x = SEL;
  const more = `<button class="btn" id="sMore" aria-haspopup="menu">${T("Plus", "More")} ▾</button>`;
  if (!x) {
    if (CUR && can("admin")) {
      b.innerHTML = `<span class="mute">${T("Dossier", "Folder")}</span> <b>${esc(CUR)}</b> ${more}`;
      $("#sMore").onclick = e => openMenu(e.currentTarget, folderMenu(CUR));
    } else b.innerHTML = `<span class="mute"><span class="mouse-only">${T("Cliquez un élément pour voir ce qu'on peut en faire, ou faites un clic droit dessus.", "Click an item to see what you can do with it, or right-click it.")}</span><span class="touch-only">${T("Touchez un élément pour voir ce qu'on peut en faire.", "Tap an item to see what you can do with it.")}</span></span>`;
    return;
  }
  const acts = mainActs(x), rest = menuItems(moreActs(x));
  b.innerHTML = `<b class="selname">${esc(x.name)}</b>
    ${x.kind === "other" ? `<span class="warnc">${esc(whyText(x))}.</span> ${x.code && WHYMORE[x.code] ? `<span class="mute">${esc(WHYMORE[x.code]())}</span>` : ""}` : ""}
    ${acts.map((m, i) => `<button class="btn${i ? "" : " runhere"}" data-a="${i}" title="${esc(m.d || "")}">${esc(m.t)}</button>`).join(" ")} ${rest.length ? more : ""}`;
  $$("[data-a]", b).forEach(el => el.onclick = () => acts[+el.dataset.a].fn());
  if ($("#sMore")) $("#sMore").onclick = e => openMenu(e.currentTarget, rest);
}
/* ▶ Run here: apple2js (Apple //e emulator, MIT) built into the Docker image,
   and MAME for the IIGS and the Apple ///, downloaded once (coed/mame.py).
   The disk is loaded into the browser's memory: nothing is written back. */
const EMUS = {a2: "Apple //e", apple2gs: "Apple IIGS", apple3: "Apple ///"};
/* The machine a disk is for: the one chosen for it (kept on the NAS), else
   what is on the disk. A disk CoED cannot read (a protected .woz...) says
   nothing: the iii folder decides then. */
const emuGuess = x => x.mach === "gs" || x.gsrc ? "apple2gs" : x.mach === "iii" || x.kind === "other" && /^iii(\/|$)/i.test(x.folder || "") ? "apple3" : "a2";
const emuFor = x => EMUS[x.emu] ? x.emu : emuGuess(x);
async function setEmu(x, m) {
  x.emu = m;                                            // a guest's choice lasts until the page closes
  const y = LIB && libItems().find(o => o.rel === x.rel); if (y) y.emu = m;
  if (can("user")) await act("emu/set", {rel: x.rel, machine: m});
}
const runTip = x => T(`Lancer ce disque dans un ${EMUS[emuFor(x)]} émulé, dans le navigateur`, `Run this disk on an emulated ${EMUS[emuFor(x)]}, in the browser`);
const canTry = x => (ME.emu || emuFor(x) !== "a2") && /^(po|2mg|hdv|dsk|do|nib|woz)$/.test(x.ext || (x.file || "").split(".").pop().toLowerCase());
/* The emulator opens over CoED, in the same page: a new tab is what pop-up
   blockers stop without a word. Esc stays with the Apple II. */
function openEmu(x, m) {
  closeEmu();
  const name = x.name || x.file || "";
  const src = (m === "a2" ? "/emu/apple2jse.html#" : "/mame.html?m=" + m + "#") + encodeURIComponent(location.origin + "/dl/emu/" + encPath(x.rel));
  let shot = false;
  const back = document.activeElement;
  const w = document.createElement("div");
  w.id = "emuBox";
  w.innerHTML = `<div class="bar2"><b>▶ ${esc(name)}</b><select id="emuM" aria-label="${T("Machine émulée", "Emulated machine")}" title="${T("Essayer ce disque sur une autre machine : CoED la retient", "Try this disk on another machine: CoED remembers it")}">${Object.keys(EMUS).filter(k => k !== "a2" || ME.emu).map(k => `<option value="${k}"${k === m ? " selected" : ""}>${EMUS[k]}</option>`).join("")}</select>${can("user") ? `<button class="btn cap" id="emuCap" disabled title="${T("Garder l'écran affiché comme image de ce disque", "Keep the screen shown as this disk's picture")}">📸 ${T("Capturer l'écran", "Capture the screen")}</button>` : ""}<a class="btn" id="emuTab" target="_blank" rel="noopener">${T("Dans un onglet", "In a tab")}</a><button class="btn" id="emuX">✕ ${T("Fermer", "Close")}</button></div><iframe title="${EMUS[m]}" allow="autoplay; gamepad; fullscreen; clipboard-read; clipboard-write"></iframe>`;
  document.body.appendChild(w);
  const f = w.querySelector("iframe");
  f.onload = () => {
    f.contentWindow.focus();
    const b = $("#emuCap");
    if (b && f.contentWindow.coedShoot) {              // coed/static/coed-emu.js
      b.disabled = false;
      b.onclick = () => { f.contentWindow.coedShoot(() => { shot = true; }); f.contentWindow.focus(); };
    }
  };
  f.src = src;
  $("#emuTab").href = src;
  $("#emuTab").onclick = () => setTimeout(closeEmu, 0);
  $("#emuM").onchange = async e => { const v = e.target.value; await setEmu(x, v); tryDisk(x, v); };
  $("#emuX").onclick = async () => {
    closeEmu();
    if (back && back.isConnected) back.focus();
    if (shot) { LIB = null; if (TAB === "lib") await showLib(); diskCard(x); }      // the card, with its new picture
  };
}
function closeEmu() { const w = $("#emuBox"); if (w) w.remove(); }
async function tryDisk(x, m) {
  m = m || emuFor(x);
  if (m !== "a2" && !(ME.mame || {})[m]) { closeEmu(); if (!await getEmu(m)) return; }
  openEmu(x, m);
  if (!localStorage.coedEmuTip) {
    localStorage.coedEmuTip = 1;
    toast(T("Le disque est chargé dans le navigateur, rien n'est écrit sur le NAS.", "The disk is loaded in the browser, nothing is written to the NAS."));
  }
}
/* The IIGS and the Apple /// are downloaded the first time, by an admin. */
async function getEmu(m) {
  const now = async () => { const r = (await api("/api/emu/mame", {})).mame; ME.mame = {}; for (const k in r) ME.mame[k] = r[k].ready; return r[m]; };
  let s = await now();
  if (s.ready) return true;
  const name = EMUS[m];
  if (!can("admin")) { await alertBox(name, T(`<p>L'émulateur ${name} n'est pas encore installé. Demandez à un administrateur de lancer un disque ${name} une première fois.</p>`, `<p>The ${name} emulator is not installed yet. Ask an admin to run ${m === "apple2gs" ? "a IIGS" : "an Apple ///"} disk once.</p>`)); return false; }
  if (!s.on) {
    const size = (s.total / 1e6).toFixed(1);
    if (!await confirmBox(T(`Installer l'émulateur ${name} ?`, `Install the ${name} emulator?`), T(
      `<p>CoED télécharge une fois ${size.replace(".", ",")} Mo depuis Internet Archive, dans son dossier sur le NAS. Ensuite, ▶ Lancer ici marche sans internet.</p><p class="mute">C'est MAME, un logiciel libre, avec la ROM de la machine. La ROM appartient toujours à Apple : à vous de voir si vous pouvez l'utiliser.</p>`,
      `<p>CoED downloads ${size} MB once from the Internet Archive, into its folder on the NAS. After that, ▶ Run here works without internet.</p><p class="mute">It is MAME, free software, with the machine's ROM. The ROM still belongs to Apple: whether you may use it is for you to judge.</p>`), T("Télécharger", "Download"))) return false;
    await act("emu/get", {machine: m});
  }
  let open = true;
  dialog(T("Émulateur ", "Emulator: ") + name, `<p id="emuGet" role="status">${T("Téléchargement…", "Downloading…")}</p><progress id="emuBar" max="100" value="0" style="width:100%"></progress>`, [{label: T("Fermer", "Close"), value: null}]).then(() => { open = false; });
  for (;;) {
    try { s = await now(); } catch (e) { /* one missed poll */ }
    if (!open) return false;                            // closed: the download goes on, the next press finds it
    if (s.ready) { closeDialog(null); return true; }
    if (!s.on) {
      closeDialog(null);
      await alertBox(name, s.error === "changed" ? T("<p>Le fichier d'Internet Archive a changé : CoED l'a refusé par sécurité. Une prochaine version de CoED suivra.</p>", "<p>The file on the Internet Archive has changed: CoED refused it, to be safe. A later version of CoED will follow it.</p>")
        : T("<p>Le téléchargement a échoué. Vérifiez que le NAS a accès à internet, puis réessayez.</p>", "<p>The download failed. Check that the NAS has internet access, then try again.</p>"));
      return false;
    }
    $("#emuBar").value = 100 * s.done / s.total;
    await new Promise(r => setTimeout(r, 700));
  }
}
function openItem(x) { if (x.kind === "disk" || x.kind === "other" && canTry(x)) diskCard(x); else if (x.kind === "audio") playTrack(x); else if (x.kind === "picture") viewPicture(x); }
const inUse = x => x.kind === "disk" && (x.read < 60 || x.write < 60);
const folderOptions = (sel, skip) => [""].concat(LIB.folders.map(f => f.path)).filter(f => !skip || !skip(f)).map(f => `<option value="${esc(f)}" ${f === sel ? "selected" : ""}>${f ? esc(f) : T("(racine)", "(top level)")}</option>`).join("");

async function newDisk() {
  const sizes = await api("/api/sizes");
  const r = await dialog(T("Nouvelle image ProDOS", "New ProDOS disk"), `
    <div class="form">
      <label>${T("Nom du volume", "Volume name")}</label><input type="text" id="nVol" maxlength="15" placeholder="GAMES.SAVE" style="text-transform:uppercase">
      <label>${T("Nom du fichier", "File name")}</label><input type="text" id="nFile" placeholder="${T("(d'après le volume)", "(from the volume name)")}">
      <label>${T("Taille", "Size")}</label><select id="nSize">${sizes.map(s => `<option value="${s.blocks}" ${s.blocks === 65535 ? "selected" : ""}>${esc(LANG === "fr" ? s.label : s.label.replace(" Mo", " MB").replace("(max)", "(max)").replace(",", "."))} · ${s.blocks} ${T("blocs", "blocks")}</option>`).join("")}</select>
      <label>Format</label><select id="nFmt"><option value="po">.po (${T("ProDOS brut", "raw ProDOS")})</option><option value="2mg">.2mg (${T("en-tête 2IMG", "2IMG header")})</option><option value="hdv">.hdv</option></select>
      <label>${T("Dossier", "Folder")}</label><select id="nDir">${folderOptions(CUR || ME.home || "")}</select>
    </div>
    ${tip(`Un <b>volume ProDOS vierge et formaté</b>, comme un disque neuf sorti de sa boîte. La carte n'écrit que dans des images qui existent déjà : créez-la ici, puis montez-la depuis l'Apple II et copiez-y vos fichiers avec le Finder du IIGS ou ProDOS 8. Elle ne démarre pas toute seule (pas de système dessus).<br><b>Nom de volume</b> : 15 caractères maximum, une lettre d'abord, puis lettres, chiffres ou points (pas d'espace). <b>Taille</b> : 800K tient sur une disquette 3,5" ; 32 Mo est le maximum de ProDOS.`,
          `A <b>blank, formatted ProDOS volume</b>, like a new disk out of the box. The card only writes into images that already exist: create it here, then mount it from the Apple II and copy files onto it with the IIGS Finder or ProDOS 8. It does not boot by itself (no system on it).<br><b>Volume name</b>: 15 characters max, a letter first, then letters, digits or periods (no spaces). <b>Size</b>: 800K fits a 3.5" floppy; 32 MB is the ProDOS maximum.`)}`,
    [{label:T("Annuler","Cancel"), value:null}, {label:T("Créer","Create"), primary:true, collect: () => {
      const vol = $("#nVol").value.trim().toUpperCase();
      if (!/^[A-Z][A-Z0-9.]{0,14}$/.test(vol)) { $("#nVol").focus(); $("#nVol").style.outline = "2px solid red"; return false; }
      return {volume: vol, file: $("#nFile").value.trim(), blocks: +$("#nSize").value, format: $("#nFmt").value, folder: $("#nDir").value};
    }}]);
  if (!r) return;
  const res = await act("newdisk", r, T("Image créée.", "Disk created."));
  LIB = null; await showLib(); selectRel(res.rel); refreshStatus();
}
function selectRel(rel) { const it = filtered(); const i = it.findIndex(x => x.rel === rel); if (i >= 0) { SEL = it[i]; paintList(); paintSel(); } }
async function newFolder() {
  const n = await promptBox(T("Nouveau dossier", "New folder"), T("Nom (dans ", "Name (in ") + (CUR || T("la racine", "the top level")) + ")", "", T("Créer", "Create"),
    tip("Un dossier de premier niveau devient tout seul une catégorie sur l'Apple II (tant que vous n'avez pas réglé les catégories à la main).", "A top-level folder becomes a category on the Apple II by itself (until you set the categories by hand)."));
  if (!n) return;
  await act("mkdir", {folder: CUR, name: n}, T("Dossier créé.", "Folder created."));
  LIB = null; await showLib();
}
async function renameItem(x) {
  let warn = x.kind === "disk" ? tip("La carte retrouve ses disques par leur chemin : un disque renommé ne se remonte plus depuis Récents, il faut le reprendre dans Your source.", "The card finds its disks by their path: a renamed disk no longer mounts from Recent; pick it again in Your source.") : "";
  if (x.dir) warn = tip("Si ce dossier est une catégorie, elle suit le nouveau nom.", "If this folder is a category, the category follows the new name.");
  const cur = x.dir ? x.name : x.file;
  const n = await promptBox(T("Renommer", "Rename"), T("Nouveau nom", "New name"), cur, T("Renommer", "Rename"), warn);
  if (!n || n === cur) return;
  const r = await act("rename", {rel: x.rel, name: n}, T("Renommé.", "Renamed."));
  if (x.dir) CUR = r.rel;
  LIB = null; await showLib(); if (!x.dir) selectRel(r.rel);
}
async function moveItem(x) {
  const to = await dialog(T("Déplacer", "Move"), `<div class="form"><label>${T("Vers", "To")}</label><select id="mTo">${folderOptions(null, f => x.dir && (f === x.rel || f.startsWith(x.rel + "/")))}</select></div>`,
    [{label:T("Annuler","Cancel"), value:null}, {label:T("Déplacer","Move"), primary:true, collect: () => $("#mTo").value}]);
  if (to === null || to === undefined) return;
  const r = await act("move", {rel: x.rel, folder: to}, T("Déplacé.", "Moved."));
  if (x.dir) CUR = r.rel;
  LIB = null; await showLib();
}
async function deleteItem(x) {
  const busy = inUse(x) ? `<p class="warnc">${T("La carte a utilisé ce disque il y a moins d'une minute. S'il est monté, il disparaîtra du lecteur.", "The card used this disk less than a minute ago. If it is mounted, it will vanish from the drive.")}</p>` : "";
  if (!await confirmBox(T("Mettre à la corbeille ?", "Move to trash?"), T(`<p>« ${esc(x.file)} » part dans la corbeille de CoED (un dossier caché dans la bibliothèque, que la carte ne voit pas). Vous pourrez le remettre en place tant qu'elle n'est pas vidée.</p>`, `<p>“${esc(x.file)}” goes to the CoED trash (a hidden folder in the library that the card does not see). You can put it back until the trash is emptied.</p>`) + busy, T("Corbeille", "Trash"))) return;
  await act("delete", {rel: x.rel}, T("Dans la corbeille.", "In the trash."));
  SEL = null; LIB = null; await refreshStatus(); show();
}
async function deleteFolder(rel) {
  if (!await confirmBox(T("Dossier à la corbeille ?", "Folder to trash?"), T(`<p>Le dossier « ${esc(rel)} » et tout son contenu partent dans la corbeille de CoED.</p>`, `<p>The folder “${esc(rel)}” and everything in it go to the CoED trash.</p>`), T("Corbeille", "Trash"))) return;
  await act("rmdir", {rel}, T("Dossier dans la corbeille.", "Folder in the trash."));
  CUR = ""; LIB = null; await refreshStatus(); show();
}
async function myCopy(what) {
  const r = await act("mycopy", what);
  toast(T(`Copie créée dans « ${r.folder} ». Sur la carte : Browse Disks, Y (Your source).`, `Copy made in “${r.folder}”. On the card: Browse Disks, Y (Your source).`) +
        (r.writable ? "" : " " + T("Le partage est en lecture seule : activez Writable pour que la carte puisse y sauvegarder.", "The share is read-only: turn Writable on so the card can save to it.")));
  LIB = null;
  if (TAB === "lib") { await showLib(); selectRel(r.rel); }
}
async function snapshot(x) {
  await act("snapshot", {rel: x.rel}, T("Instantané créé : une copie datée à côté de l'original.", "Snapshot made: a dated copy beside the original."));
  LIB = null; await showLib(); selectRel(x.rel);
}
async function showTrash() {
  const t = await api("/api/trash");
  const chosen = () => $$("#dlgB input[type=checkbox]:checked").map(c => c.dataset.id);
  const rows = t.map(x => `<tr><td><input type="checkbox" data-id="${esc(x.id)}"></td><td>${esc(x.rel)}${x.dir ? "/" : ""}</td><td class="num">${mb(x.bytes)}</td><td class="mute">${esc(x.id.slice(0, 19))}</td><td><button class="btn" data-r="${esc(x.id)}">${T("Remettre", "Restore")}</button></td></tr>`).join("");
  const p = dialog(T("Corbeille", "Trash"), t.length ? `<table class="list"><tr><th></th><th>${T("Élément","Item")}</th><th class="num">${T("Taille","Size")}</th><th>${T("Supprimé le","Deleted")}</th><th></th></tr>${rows}</table>` : `<p>${T("La corbeille est vide.", "The trash is empty.")}</p>`,
    t.length ? [{label:T("Fermer","Close"), value:null}, {label:T("Vider la sélection","Delete selected"), collect: () => ({ids: chosen()})}, {label:T("Tout vider","Empty trash"), value:{ids: null}}] : [{label:T("Fermer","Close"), primary:true, value:null}]);
  $$("#dlgB [data-r]").forEach(b => b.onclick = async () => { closeDialog(null); await act("trash/restore", {id: b.dataset.r}, T("Remis en place.", "Restored.")); LIB = null; await refreshStatus(); show(); });
  const v = await p;
  if (!v || (v.ids && !v.ids.length)) return;
  if (!await confirmBox(T("Supprimer définitivement ?", "Delete for good?"), T("<p>Ces fichiers seront effacés du NAS. C'est irréversible.</p>", "<p>These files will be erased from the NAS. This cannot be undone.</p>"), T("Supprimer", "Delete"))) return;
  await act("trash/empty", {ids: v.ids}, T("Corbeille vidée.", "Trash emptied."));
  refreshStatus(); if (TAB === "lib") showLib();
}

/* -------- upload */
function pickUpload(folder, to) {
  const f = $("#filePick"); f.value = "";
  f.onchange = () => uploadFiles(Array.from(f.files), folder, to);
  f.click();
}
function dropZone(el, folderFn, to) {
  el.addEventListener("dragover", e => { if (e.dataTransfer.types.includes("Files")) { e.preventDefault(); el.classList.add("drop-on"); } });
  el.addEventListener("dragleave", () => el.classList.remove("drop-on"));
  el.addEventListener("drop", e => { e.preventDefault(); e.stopPropagation(); el.classList.remove("drop-on"); uploadFiles(Array.from(e.dataTransfer.files), folderFn(), to); });
}
function putFile(url, file, onp) {
  return new Promise((res, rej) => {
    const x = new XMLHttpRequest();
    x.open("PUT", url);
    x.setRequestHeader("X-CoED", "1");
    x.upload.onprogress = e => e.lengthComputable && onp(e.loaded / e.total);
    x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch (e) {} x.status < 300 ? res(j) : rej(Object.assign(new Error(j.error || "HTTP " + x.status), {status: x.status})); };
    x.onerror = () => rej(new Error(T("réseau", "network")));
    x.send(file);
  });
}
async function uploadFiles(files, folder, to) {
  if (!files.length) return;
  if (!to) {
    const big = files.filter(f => /\.(po|hdv|2mg)$/i.test(f.name) && f.size > 33554432 + 64);
    if (big.length) await alertBox(T("Trop gros", "Too big"), T(`<p>${big.map(f => esc(f.name)).join(", ")} dépasse 32 Mo, la limite d'un volume ProDOS.</p>`, `<p>${big.map(f => esc(f.name)).join(", ")} is over 32 MB, the ProDOS volume limit.</p>`));
  }
  dialog(T("Envoi", "Upload"), `<div id="upl"></div>`, [{label:T("Masquer","Hide"), value:null}]);
  $("#upl").innerHTML = files.map((f, i) => `<div style="margin-bottom:6px">${esc(f.name)} <span class="mute">${mb(f.size)}</span><div class="bar"><i id="ub${i}" style="width:0"></i></div><span id="us${i}" class="mute"></span></div>`).join("");
  let ok = 0;
  for (let i = 0; i < files.length; i++) {
    const f = files[i];
    const base = "/api/upload?name=" + encodeURIComponent(f.name) + (to ? "&to=" + to : "&folder=" + encodeURIComponent(folder || ""));
    const prog = p => { const b = document.getElementById("ub" + i); if (b) b.style.width = Math.round(p * 100) + "%"; };
    try {
      try { await putFile(base, f, prog); }
      catch (e) {
        if (e.status !== 409) throw e;
        if (!can("admin")) throw new Error(T("existe déjà (seul un admin peut remplacer)", "already exists (only an admin can replace it)"));
        if (!await confirmBox(T("Remplacer ?", "Replace?"), T(`<p>« ${esc(f.name)} » existe déjà. L'ancien part à la corbeille.</p>`, `<p>“${esc(f.name)}” already exists. The old one goes to the trash.</p>`) +
          tip("Si la carte a ce disque en cache et que la taille ne change pas, elle peut continuer à servir les anciens blocs jusqu'à ce qu'elle soit éteinte. Un autre nom évite ça.", "If the card has this disk cached and the size does not change, it may keep serving the old blocks until it is powered off. A new name avoids that."), T("Remplacer", "Replace"))) continue;
        dialog(T("Envoi", "Upload"), `<div>${esc(f.name)}<div class="bar"><i id="ub${i}" style="width:0"></i></div></div>`, [{label:T("Masquer","Hide"), value:null}]);
        await putFile(base + "&replace=1", f, prog);
      }
      ok++;
      const s = document.getElementById("us" + i); if (s) s.textContent = "OK";
    } catch (e) { await alertBox(T("Envoi impossible", "Upload failed"), esc(f.name) + " : " + esc(e.message)); }
  }
  closeDialog(null);
  toast(T(`${ok} fichier(s) envoyé(s).`, `${ok} file(s) uploaded.`));
  LIB = null; refreshStatus(); show();
}

/* -------- ProDOS catalog */
async function catalog(rel, dir) {
  let c;
  try { c = await api("/api/catalog?rel=" + encodeURIComponent(rel) + "&dir=" + encodeURIComponent(dir)); }
  catch (e) { return alertBox("CATALOG", esc(e.message)); }
  const pad = (s, n) => String(s).padEnd(n).slice(0, n);
  const padl = (s, n) => String(s).padStart(n);
  let h = `<div style="white-space:pre;overflow:auto">${esc(c.path)}\n\n ${pad("NAME", 16)}${pad("TYPE", 5)}${padl("BLOCKS", 7)}  ${pad("MODIFIED", 17)}${padl("ENDFILE", 9)} SUBTYPE\n`;
  if (dir) h += ` <a href="#" data-up="1">..</a>\n`;
  c.entries.forEach(e => {
    const lock = (e.access & 0x02) ? " " : "*";
    const nm = e.dir ? `<a href="#" data-d="${esc(e.name)}">${esc(pad(e.name, 15))}</a>` : `<a href="#" data-f="${esc(e.name)}" title="${T("Extraire", "Extract")}">${esc(pad(e.name, 15))}</a>`;
    const sub = (e.type === 0x06 || e.type === 0x04 || e.type === 0xFC ? "A=$" : "$") + e.aux.toString(16).toUpperCase().padStart(4, "0");
    const del = can("user") ? ` <a href="#" class="mute" data-x="${esc(e.name)}" title="${T("Supprimer du disque", "Delete from the disk")}">✕</a>` : "";
    h += `${lock}${nm} ${pad(e.type_name, 5)}${padl(e.blocks, 7)}  ${pad(e.modified || "<NO DATE>", 17)}${padl(e.dir ? "" : e.eof, 9)} ${pad(e.dir ? "" : sub, 7)}${del}\n`;
  });
  if (!c.entries.length) h += T(" (vide)\n", " (empty)\n");
  h += `\nBLOCKS FREE:${padl(c.free, 6)}   BLOCKS USED:${padl(c.total - c.free, 6)}   TOTAL BLOCKS:${padl(c.total, 6)}</div>` +
    tip("Comme <b>CATALOG</b> sous ProDOS. Cliquez un dossier pour y entrer, un fichier pour le lire : programme BASIC listé, texte, image haute résolution ou Super Hi-Res affichée, sinon son contenu en hexadécimal, avec un bouton pour le télécharger. Le nom téléchargé garde le type ProDOS (<code>#TTAAAA</code>) que CiderPress II sait relire. Un <code>*</code> devant le nom : fichier verrouillé.",
        "Like <b>CATALOG</b> in ProDOS. Click a folder to open it, a file to read it: a BASIC program listed, text, a hi-res or Super Hi-Res picture shown, or else its contents in hex, with a button to download it. The downloaded name keeps the ProDOS type (<code>#TTAAAA</code>) that CiderPress II reads back. A <code>*</code> before a name: locked file.");
  h += tip("<b>Changer le disque</b> : <b>Ajouter un fichier</b> le copie dans ce dossier du disque (un .txt devient un TXT ProDOS, une photo .jpg / .png une image Super Hi-Res, un nom à la CiderPress <code>NOM#TTAAAA</code> garde son type), <b>Nouveau dossier</b> en crée un, ✕ supprime un fichier ou un dossier vide. CoED garde d'abord une version du disque (Fiche, Versions) et refuse tant que la carte s'en sert. Les Utilisateurs ne changent que les disques de leur dossier perso. <b>Vérifier</b> contrôle la santé du volume.",
      "<b>Change the disk</b>: <b>Add a file</b> copies it into this folder of the disk (a .txt becomes a ProDOS TXT, a .jpg / .png photo a Super Hi-Res picture, a CiderPress-style <code>NAME#TTAAAA</code> keeps its type), <b>New folder</b> makes one, ✕ deletes a file or an empty folder. CoED keeps a version of the disk first (Card, Versions) and refuses while the card uses it. Users only change the disks in their personal folder. <b>Check</b> tests the volume's health.");
  const p = dialog("] CATALOG", h, [{label: T("Vérifier", "Check"), value: "check"}, ...(can("user") ? [{label: T("Ajouter un fichier…", "Add a file…"), value: "add"}, {label: T("Nouveau dossier…", "New folder…"), value: "mkdir"}] : []), {label:T("Fermer","Close"), primary:true, value:null}]);
  $$("#dlgB [data-x]").forEach(a => a.onclick = async e => {
    e.preventDefault(); closeDialog(null);
    const path = (dir ? dir + "/" : "") + a.dataset.x;
    if (await confirmBox(T("Supprimer du disque ?", "Delete from the disk?"), T(`<p>« ${esc(path)} » sera effacé du disque. Une version du disque d'avant est gardée (Fiche, Versions).</p>`, `<p>“${esc(path)}” will be erased from the disk. A version of the disk from before is kept (Card, Versions).</p>`), T("Supprimer", "Delete"))) {
      try { await act("disk/delete", {rel, path}, T("Supprimé.", "Deleted.")); } catch (err) {}
    }
    catalog(rel, dir);
  });
  p.then(async v => {
    if (v === "check") return checkDisk(rel, dir);
    if (v === "mkdir") {
      const name = await dialog(T("Nouveau dossier sur le disque", "New folder on the disk"), `<p>${T("Nom ProDOS : 15 caractères, une lettre d'abord, puis lettres, chiffres, points.", "ProDOS name: 15 characters, a letter first, then letters, digits, dots.")}</p><input type="text" id="pIn" maxlength="15">`, [{label: T("Annuler", "Cancel"), value: null}, {label: T("Créer", "Make"), primary: true, collect: () => $("#pIn").value.trim()}]);
      if (name) { try { await act("disk/mkdir", {rel, dir, name}, T("Dossier créé.", "Folder made.")); } catch (err) {} }
      return catalog(rel, dir);
    }
    if (v === "add") {
      const f = $("#filePick"); f.value = "";
      f.onchange = async () => {
        for (const file of Array.from(f.files)) {
          try { const r = await putFile("/api/upload?to=disk&rel=" + encodeURIComponent(rel) + "&dir=" + encodeURIComponent(dir) + "&name=" + encodeURIComponent(file.name), file, () => {}); toast(T(`Ajouté : ${r.name}`, `Added: ${r.name}`)); }
          catch (err) { toast(file.name + " : " + err.message); }
        }
        catalog(rel, dir);
      };
      f.click();
    }
  });
  $$("#dlgB [data-d]").forEach(a => a.onclick = e => { e.preventDefault(); closeDialog(null); catalog(rel, (dir ? dir + "/" : "") + a.dataset.d); });
  $$("#dlgB [data-up]").forEach(a => a.onclick = e => { e.preventDefault(); closeDialog(null); catalog(rel, dir.split("/").slice(0, -1).join("/")); });
  $$("#dlgB [data-f]").forEach(a => a.onclick = e => { e.preventDefault(); closeDialog(null); viewFile(rel, dir, a.dataset.f); });
  return p;
}
const DCHK = (x) => ({
  range: T(`${esc(x.path)} : pointe vers le bloc ${x.n}, au-delà de la fin du volume`, `${esc(x.path)}: points to block ${x.n}, past the end of the volume`),
  twice: T(`${esc(x.path)} et ${esc(x.other)} se partagent le bloc ${x.n}`, `${esc(x.path)} and ${esc(x.other)} share block ${x.n}`),
  chain: T(`${esc(x.path)} : chaîne du dossier abîmée au bloc ${x.n}`, `${esc(x.path)}: directory chain broken at block ${x.n}`),
  header: T(`${esc(x.path)} : en-tête de dossier illisible (bloc ${x.n})`, `${esc(x.path)}: unreadable directory header (block ${x.n})`),
  dirloop: T(`${esc(x.path)} : dossier en boucle ou hors du volume`, `${esc(x.path)}: directory loops or lies outside the volume`),
  storage: T(`${esc(x.path)} : type de stockage inconnu (${x.n})`, `${esc(x.path)}: unknown storage type (${x.n})`),
  used: T(`${esc(x.path)} : compte ${x.n} blocs au lieu de ${x.want}`, `${esc(x.path)}: counts ${x.n} blocks instead of ${x.want}`),
  count: T(`${esc(x.path)} : annonce ${x.n} fichier(s), en contient ${x.want}`, `${esc(x.path)}: says ${x.n} file(s), holds ${x.want}`),
  parent: T(`${esc(x.path)} : lien vers le dossier parent faux`, `${esc(x.path)}: wrong link to its parent folder`),
  unmarked: T(`<b>${x.n} bloc(s) utilisés mais marqués libres</b> : ProDOS pourrait écrire par-dessus`, `<b>${x.n} block(s) in use but marked free</b>: ProDOS could write over them`),
  lost: T(`${x.n} bloc(s) marqués occupés que rien n'utilise (place perdue)`, `${x.n} block(s) marked used that nothing owns (lost space)`),
}[x.code] || esc(x.code));
async function checkDisk(rel, dir) {
  let r;
  try { r = await act("disk/check", {rel}); } catch (e) { return; }
  const list = (a) => a.length ? `<ul>${a.map(x => `<li>${DCHK(x)}</li>`).join("")}</ul>` : "";
  const head = `<p>/${esc(r.volume)} · ${r.files} ${T("fichier(s)", "file(s)")} · ${r.dirs} ${T("dossier(s)", "folder(s)")} · ${r.free} / ${r.total} ${T("blocs libres", "blocks free")}</p>`;
  const body = r.healthy ? `<p><b>${T("Disque en bonne santé.", "Disk in good health.")}</b></p>` :
    (r.nproblems ? `<p class="warnc"><b>${T("Problèmes graves, non réparés (deviner perdrait des données) :", "Serious problems, not repaired (guessing would lose data):")}</b></p>${list(r.problems)}<p>${T("Copiez d'abord les fichiers qui comptent (Catalog, Télécharger), ou ouvrez le disque dans CiderPress II.", "Copy the files that matter first (Catalog, Download), or open the disk in CiderPress II.")}</p>` : "") +
    (r.nfixes ? `<p><b>${T("Réparable sans risque :", "Safe to repair:")}</b></p>${list(r.fixes)}` : "");
  const btns = [{label: T("Retour au catalogue", "Back to the catalog"), value: "back"}, {label: T("Fermer", "Close"), primary: !r.repairable, value: null}];
  if (r.repairable && can("user")) btns.push({label: T("Réparer", "Repair"), primary: true, value: "fix"});
  const v = await dialog(T("Vérifier le disque", "Check the disk"), head + body, btns);
  if (v === "back") return catalog(rel, dir);
  if (v === "fix") {
    try { const x = await act("disk/repair", {rel}, T("Disque réparé. Une version d'avant est gardée.", "Disk repaired. A version from before is kept.")); if (!x.after.healthy) checkDisk(rel, dir); } catch (e) {}
  }
}
async function viewFile(rel, dir, name) {
  const file = (dir ? dir + "/" : "") + name, qs = "?rel=" + encodeURIComponent(rel) + "&file=" + encodeURIComponent(file);
  let v;
  try { v = await api("/api/view" + qs); } catch (e) { return alertBox(name, esc(e.message)); }
  const head = `<p class="mute">${esc(v.type)} · $${v.aux.toString(16).toUpperCase().padStart(4, "0")} · ${v.eof} ${T("octets", "bytes")} · ${{basic: "Applesoft BASIC", text: T("texte", "text"), hgr: T("image haute résolution", "hi-res picture"), shr: T("image Super Hi-Res", "Super Hi-Res picture"), hex: T("contenu brut (hexadécimal)", "raw contents (hex)")}[v.kind] || ""}</p>`;
  const body = v.kind === "hgr" || v.kind === "shr" ? `<canvas id="vwC" style="width:100%;max-width:640px;image-rendering:pixelated"></canvas>`
    : `<div style="white-space:pre;overflow:auto;max-height:60vh">${esc(v.text || "")}</div>`;
  const p = dialog(name, head + body, [{label: T("Télécharger", "Download"), value: "dl"}, {label: T("Retour au catalogue", "Back to the catalog"), value: "back"}, {label: T("Fermer", "Close"), primary: true, value: null}]);
  if (v.kind === "hgr" || v.kind === "shr") {
    fetch("/api/view/raw" + qs).then(r => r.arrayBuffer()).then(b => { const cv = $("#vwC"); if (cv) v.kind === "shr" ? drawSHR(cv, b, 32256) : drawHGR(cv, b); });
  }
  const r = await p;
  if (r === "dl") location.href = "/api/extract" + qs;
  else if (r === "back") catalog(rel, dir);
}

/* -------- audio & pictures */
let AUDIO = null;
function stopAudio() { if (AUDIO) { try { AUDIO.src.stop(); } catch (e) {} clearInterval(AUDIO.t); try { AUDIO.ctx.close(); } catch (e) {} AUDIO = null; } }
async function playTrack(x) {
  stopAudio();
  const r = await fetch("/api/blob?kind=audio&served=" + encodeURIComponent(x.served));
  if (!r.ok) return alertBox(T("Son", "Sound"), T("Introuvable.", "Not found."));
  const u8 = new Uint8Array(await r.arrayBuffer());
  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  const buf = ctx.createBuffer(1, Math.max(1, u8.length), 21973);
  const ch = buf.getChannelData(0);
  for (let i = 0; i < u8.length; i++) ch[i] = (u8[i] - 128) / 128;
  const src = ctx.createBufferSource(); src.buffer = buf; src.connect(ctx.destination); src.start();
  const t0 = ctx.currentTime, dur = u8.length / 21973;
  AUDIO = {src, ctx};
  const p = dialog("♪ " + x.name, `<p>${T("PCM 8 bits mono à 21 973 Hz : exactement ce que l'Ensoniq du IIGS reçoit de la carte.", "8-bit mono PCM at 21,973 Hz: exactly what the IIGS Ensoniq gets from the card.")}</p><div class="bar"><i id="ap" style="width:0"></i></div><p id="at" class="mute">0:00 / ${mmss(dur)}</p>`, [{label:"Stop", primary:true, value:null}]);
  AUDIO.t = setInterval(() => { const el = $("#ap"); if (!el) return; const e = ctx.currentTime - t0; el.style.width = Math.min(100, e / dur * 100) + "%"; $("#at").textContent = mmss(Math.min(e, dur)) + " / " + mmss(dur); }, 250);
  await p; stopAudio();
}
function drawSHR(cv, buf, palAt) {
  const PAL = palAt || 32200;   // ACIM blobs: palettes right after the SCBs; a real $C1 file: at 32256
  const d = new Uint8Array(buf);
  cv.width = 320; cv.height = 200;
  const c = cv.getContext("2d"); const img = c.createImageData(320, 200); const o = img.data;
  if (d.length < PAL + 512) return;
  for (let y = 0; y < 200; y++) {
    const pal = d[32000 + y] & 15;
    for (let x = 0; x < 160; x++) {
      const b = d[y * 160 + x];
      for (let k = 0; k < 2; k++) {
        const ci = k ? b & 15 : b >> 4;
        const lo = d[PAL + pal * 32 + ci * 2], hi = d[PAL + pal * 32 + ci * 2 + 1];
        const p = (y * 320 + x * 2 + k) * 4;
        o[p] = (hi & 15) * 17; o[p + 1] = (lo >> 4) * 17; o[p + 2] = (lo & 15) * 17; o[p + 3] = 255;
      }
    }
  }
  c.putImageData(img, 0, 0);
}
const SHRCACHE = {};
function shrBlob(served) {
  if (!SHRCACHE[served]) SHRCACHE[served] = fetch("/api/blob?kind=pictures&served=" + encodeURIComponent(served)).then(r => r.arrayBuffer());
  return SHRCACHE[served];
}
async function viewPicture(x) {
  const reconv = !x.native && can("admin");
  const p = dialog("☼ " + x.name, `<canvas class="big" id="bigc"></canvas>
    <p class="mute">${T("Super Hi-Res 320×200, 16 palettes de 16 couleurs : ce que la carte affiche sur le IIGS.", "Super Hi-Res 320×200, 16 palettes of 16 colors: what the card shows on the IIGS.")}</p>
    ${reconv ? `<fieldset><legend>${T("Reconvertir depuis l'original", "Convert again from the original")}</legend><div class="form">
      <label>Saturation</label><input type="range" id="rSat" min="0.5" max="2.5" step="0.05" value="1.45">
      <label>${T("Contraste","Contrast")}</label><input type="range" id="rCon" min="0.6" max="1.8" step="0.05" value="1.10">
      <label>${T("Lissage","Smoothing")}</label><input type="range" id="rSm" min="0" max="2" step="0.1" value="0.4">
      <label>Gamma</label><input type="range" id="rGa" min="0.6" max="1.6" step="0.05" value="1.0">
      <label>${T("Tramage","Dithering")}</label><input type="checkbox" id="rDi">
    </div><p class="mute" id="rVals"></p>
    ${tip("Le IIGS n'a que 16 couleurs par ligne : un peu plus de saturation et de contraste rend souvent mieux. Le tramage mélange des points pour simuler plus de nuances (mieux pour les photos, moins pour les dessins).", "The IIGS has only 16 colors per line: a little more saturation and contrast often looks better. Dithering mixes dots to fake more shades (better for photos, worse for drawings).")}</fieldset>`
      : (x.native ? `<p class='mute'>${T("Fichier .shr natif : servi tel quel.", "Native .shr file: served as is.")}</p>` : "")}`,
    reconv ? [{label:T("Fermer","Close"), value:null}, {label:T("Valeurs d'origine","Defaults"), value:{}}, {label:T("Reconvertir","Convert"), primary:true, collect: () => vals()}] : [{label:T("Fermer","Close"), primary:true, value:null}]);
  const vals = () => ({sat: $("#rSat").value, con: $("#rCon").value, smooth: $("#rSm").value, gamma: $("#rGa").value, dither: $("#rDi").checked});
  drawSHR($("#bigc"), await shrBlob(x.served));
  if (reconv) { const upd = () => { const v = vals(); $("#rVals").textContent = `--sat ${v.sat} --con ${v.con} --smooth ${v.smooth} --gamma ${v.gamma}${v.dither ? " --dither" : ""}`; }; $$("#dlgB input").forEach(i => i.oninput = upd); upd(); }
  const vv = await p;
  if (!vv) return;
  dialog(T("Conversion", "Converting"), `<p>${T("img2shr.py travaille…", "img2shr.py at work…")}</p>`, []);
  try { await api("/api/reconvert", Object.assign({served: x.served}, vv)); closeDialog(null); delete SHRCACHE[x.served]; toast(T("Image reconvertie.", "Picture converted.")); viewPicture(x); }
  catch (e) { closeDialog(null); alertBox("Conversion", esc(e.message)); }
}

/* ============================================================ CATEGORIES */
let CATS = null, HUBKIND = "disks";
async function showCat() {
  LIB = await loadLib();
  CATS = await api("/api/categories");
  const ro = !can("admin");
  $("#main").innerHTML = win("w-cat", T("Catégories Apple II", "Apple II categories"), `
    ${tip(`Sur l'Apple II, dans Browse Disks (ou Audio, ou Pictures), la touche ${kbd("Y")} ouvre « Your source » : <b>une ligne par catégorie</b>, avec le nombre d'éléments, puis <i>All A-Z</i> et <i>Find</i>. Une catégorie, c'est simplement un dossier de la bibliothèque ; elle montre tout ce qu'il contient, sous-dossiers compris. La carte en affiche <b>douze au plus</b> (touches 1 à 9, 0, X, Z). Par défaut chaque dossier du haut en est une. Ici vous choisissez lesquelles, dans quel ordre, et sous quel nom (30 caractères). Le tout est enregistré dans <code>.cim-text.cfg</code>, le fichier de réglages d'ACIM. Firmware 1.13 ou plus.`,
          `On the Apple II, in Browse Disks (or Audio, or Pictures), the ${kbd("Y")} key opens “Your source”: <b>one row per category</b> with its item count, then <i>All A-Z</i> and <i>Find</i>. A category is simply a folder of the library; it lists everything in it, subfolders included. The card shows <b>twelve at most</b> (keys 1 to 9, 0, X, Z). Out of the box every top-level folder is one. Here you choose which ones, in what order, and under what label (30 characters). It is saved in <code>.cim-text.cfg</code>, ACIM's settings file. Firmware 1.13 or later.`)}
    <div class="cols" style="flex-wrap:wrap">
      <div style="flex:1;min-width:420px">
        <table class="list" id="catT"></table>
        <div class="toolbar needs-admin" style="margin-top:8px">
          <select id="addF">${LIB.folders.map(f => `<option value="${esc(f.path)}">${esc(f.path)}</option>`).join("")}</select><button class="btn" id="addB">${T("Ajouter", "Add")}</button>
          <span class="spacer"></span>
          <label title="${T("Les éléments d'un sous-dossier portent son nom", "Items in a subfolder carry its name")}"><input type="checkbox" id="pref"> ${T("Préfixer le sous-dossier (« Projet 17: Disque 1 »)", "Prefix the subfolder (“Project 17: Disk 1”)")}</label>
        </div>
        <div class="toolbar needs-admin"><button class="btn" id="catSave">${T("Enregistrer", "Save")}</button><button class="btn" id="catReset">${T("Revenir aux dossiers du haut", "Back to top-level folders")}</button><span class="warnc" id="catMsg"></span></div>
      </div>
      <div>
        <div class="toolbar">${T("Aperçu sur la carte :", "Preview on the card:")} <select id="hubK"><option value="disks">${T("Disques","Disks")}</option><option value="audio">${T("Sons","Audio")}</option><option value="pictures">${T("Images","Pictures")}</option></select></div>
        <div class="screen40" id="hubScr"></div>
        <p class="mute" style="max-width:420px">${T("Aperçu approximatif de l'écran Y (40 colonnes), construit à partir de ce que le partage envoie à la carte. Une catégorie sans élément de ce type n'y apparaît pas.", "Rough preview of the Y screen (40 columns), built from what the share sends to the card. A category with nothing of that kind does not appear.")}</p>
      </div>
    </div>`);
  $("#pref").checked = !!LIB.prefix;
  paintCats(ro);
  $("#addB").onclick = () => { const p = $("#addF").value; if (p && !CATS.find(c => c.path === p)) { CATS.push({path:p, label:""}); paintCats(); dirty(); } };
  $("#catSave").onclick = async () => { await act("categories", {cats: CATS, prefix: $("#pref").checked}, T("Catégories enregistrées.", "Categories saved.")); showCat(); };
  $("#catReset").onclick = async () => { if (await confirmBox(T("Revenir aux dossiers du haut ?", "Back to the top-level folders?"), T("<p>Chaque dossier de premier niveau redevient une catégorie, sans libellé personnalisé.</p>", "<p>Every top-level folder becomes a category again, with no custom label.</p>"))) { await act("categories/reset", {}, "OK"); showCat(); } };
  $("#pref").onchange = dirty;
  $("#hubK").value = HUBKIND; $("#hubK").onchange = e => { HUBKIND = e.target.value; paintHub(); };
  paintHub();
}
function dirty() { $("#catMsg").textContent = T("Modifications non enregistrées.", "Unsaved changes."); }
function paintCats(ro) {
  ro = ro || !can("admin");
  const counts = {}; LIB.folders.forEach(f => counts[f.path] = f);
  let h = `<tr><th>${T("Touche","Key")}</th><th>${T("Dossier","Folder")}</th><th>${T("Libellé sur la carte","Label on the card")}</th><th class="num" title="${T("I disques · A sons · P images", "I disks · A audio · P pictures")}">${T("Éléments","Items")}</th><th></th></tr>`;
  const keys = "1234567890XZ";
  CATS.forEach((c, i) => {
    const f = counts[c.path] || {disks:0, audio:0, pictures:0};
    h += `<tr style="${i >= 12 ? "opacity:.4" : ""}"><td>${keys[i] || "-"}</td><td>${esc(c.path)}${counts[c.path] ? "" : ` <span class='warnc'>(${T("absent","missing")})</span>`}</td>
      <td><input type="text" maxlength="30" data-l="${i}" value="${esc(c.label || "")}" placeholder="${esc(c.path.split("/").pop())}" style="width:100%" ${ro ? "disabled" : ""}></td>
      <td class="num nowrap">${f.disks} I · ${f.audio} A · ${f.pictures} P</td>
      <td class="nowrap needs-admin"><button class="btn" data-u="${i}" title="${T("Monter","Up")}">▲</button><button class="btn" data-d="${i}" title="${T("Descendre","Down")}">▼</button><button class="btn" data-x="${i}" title="${T("Retirer","Remove")}">×</button></td></tr>`;
  });
  if (!CATS.length) h += `<tr><td colspan="5" class="mute">${T("Aucune catégorie : Y ouvrira directement la liste A-Z.", "No categories: Y opens the A-Z list directly.")}</td></tr>`;
  if (CATS.length > 12) h += `<tr><td colspan="5" class="warnc">${T("La carte n'en montre que 12 ; les lignes grisées n'apparaîtront pas.", "The card shows only 12; the dimmed rows will not appear.")}</td></tr>`;
  $("#catT").innerHTML = h;
  $$("#catT [data-l]").forEach(i => i.oninput = () => { CATS[+i.dataset.l].label = i.value; dirty(); });
  $$("#catT [data-u]").forEach(b => b.onclick = () => { const i = +b.dataset.u; if (i > 0) { [CATS[i-1], CATS[i]] = [CATS[i], CATS[i-1]]; paintCats(); dirty(); } });
  $$("#catT [data-d]").forEach(b => b.onclick = () => { const i = +b.dataset.d; if (i < CATS.length - 1) { [CATS[i+1], CATS[i]] = [CATS[i], CATS[i+1]]; paintCats(); dirty(); } });
  $$("#catT [data-x]").forEach(b => b.onclick = () => { CATS.splice(+b.dataset.x, 1); paintCats(); dirty(); });
}
async function paintHub() {
  let j; try { j = await api("/api/hub?kind=" + HUBKIND); } catch (e) { $("#hubScr").textContent = e.message; return; }
  const keys = "1234567890XZ";
  const W = 40, line = s => (s + " ".repeat(W)).slice(0, W);
  const title = {disks:"YOUR SOURCE - DISKS", audio:"YOUR SOURCE - AUDIO", pictures:"YOUR SOURCE - PICTURES"}[HUBKIND];
  const out = [line(" ".repeat((W - title.length) >> 1) + title), line(""), line(" " + (S.name || "CoGS")), line("")];
  (j.cats || []).forEach((c, i) => { const n = String(c.n); out.push(line(` ${keys[i]}  ${c.name}`.padEnd(W - n.length - 1) + n)); });
  out.push(line(""));
  out.push(line(` A  All A-Z`.padEnd(W - String(j.total).length - 1) + j.total));
  out.push(line(` F  Find by name`));
  while (out.length < 22) out.push(line(""));
  out.push(line(" RET OPEN  ESC BACK"));
  $("#hubScr").innerHTML = out.map((l, i) => i === 0 ? `<span class="inv">${esc(l)}</span>` : esc(l)).join("\n");
}

/* ============================================================ SOUND & PICTURES */
async function showMedia() {
  if (!LIB) await loadLib();
  const aud = LIB.tracks.filter(t => t.kind === "audio"), pic = LIB.tracks.filter(t => t.kind === "picture");
  const pend = LIB.pending;
  $("#main").innerHTML = win("w-aud", T(`Sons (${aud.length})`, `Sound (${aud.length})`), `
      ${tip(`<b>IIGS seulement.</b> Déposez des MP3, M4A, WAV, AIFF, FLAC ou OGG dans la bibliothèque : ACIM les convertit une fois pour toutes (outil : ${esc(S.audio_how || "?")}) en PCM 8 bits à 21 973 Hz, le format du lecteur audio de la carte. L'original reste dans le dossier. Sur l'Apple : Browse Audio, puis ${kbd("Y")}.`,
            `<b>IIGS only.</b> Drop MP3, M4A, WAV, AIFF, FLAC or OGG files into the library: ACIM converts them once (tool: ${esc(S.audio_how || "?")}) to 8-bit PCM at 21,973 Hz, the card's audio player format. The original stays in the folder. On the Apple: Browse Audio, then ${kbd("Y")}.`)}
      ${pend.audio.length ? `<p class="warnc">${T("En attente de conversion : ", "Waiting for conversion: ")}${pend.audio.map(esc).join(", ")}</p>` : ""}
      <div class="toolbar"><span class="needs-user"><button class="btn" id="aUp">${T("Importer des sons…", "Upload sound…")}</button> <span class="mute">${T("dans", "into")}</span> <select id="aDir">${folderOptions("")}</select></span><span class="spacer"></span><button class="btn" id="aMus" title="${T("Playlists dans l'ordre voulu et radios Internet, pour le lecteur du IIGS", "Playlists in the order you want and Internet radio, for the IIGS player")}">♫ ${T("Playlists et radios…", "Playlists & radio…")}</button></div>
      <div class="listwrap" style="max-height:40vh"><table class="list" id="aT"></table></div>`) +
    win("w-pic", T(`Images (${pic.length})`, `Pictures (${pic.length})`), `
      ${tip(`<b>IIGS seulement.</b> JPEG, PNG, GIF, WebP et BMP deviennent du Super Hi-Res 320×200 (outil : ${esc(S.picture_how || "?")}). Astuce : une image qui porte <b>le même nom qu'un disque</b> devient sa <b>jaquette</b> dans Browse. Cliquez une vignette pour la voir en grand et la reconvertir avec d'autres réglages.`,
            `<b>IIGS only.</b> JPEG, PNG, GIF, WebP and BMP become 320×200 Super Hi-Res (tool: ${esc(S.picture_how || "?")}). Tip: a picture with <b>the same name as a disk</b> becomes its <b>box cover</b> in Browse. Click a thumbnail to see it large and convert it again with other settings.`)}
      ${pend.pictures.length ? `<p class="warnc">${T("En attente de conversion : ", "Waiting for conversion: ")}${pend.pictures.map(esc).join(", ")}</p>` : ""}
      <div class="toolbar"><span class="needs-user"><button class="btn" id="pUp">${T("Importer des images…", "Upload pictures…")}</button> <span class="mute">${T("dans", "into")}</span> <select id="pDir">${folderOptions("")}</select></span><input type="text" id="pQ" placeholder="${T("Filtrer", "Filter")}" style="width:160px"></div>
      <div class="grid" id="pG"></div>`);
  $("#aMus").onclick = musicDialog;
  $("#aUp").onclick = () => pickUpload($("#aDir").value); $("#pUp").onclick = () => pickUpload($("#pDir").value);
  if (can("user")) { dropZone($("#w-aud"), () => $("#aDir").value); dropZone($("#w-pic"), () => $("#pDir").value); }
  $("#aT").innerHTML = `<tr><th></th><th>${T("Titre","Title")}</th><th>${T("Dossier","Folder")}</th><th class="num">${T("Durée","Length")}</th><th class="num">PCM</th><th></th></tr>` + aud.map((t, i) =>
    `<tr class="row"><td>${ico("note","♪")}</td><td>${esc(t.name)}</td><td class="mute">${esc(t.folder)}</td><td class="num">${mmss(t.secs)}</td><td class="num">${mb(t.bytes)}</td>
     <td class="nowrap"><button class="btn" data-p="${i}">${T("Écouter","Play")}</button>${t.source ? `<button class="btn" data-o="${i}" title="${T("Télécharger le fichier d'origine", "Download the original file")}">${T("Original","Original")}</button>` : ""}<button class="btn needs-admin" data-x="${i}">${T("Corbeille","Trash")}</button></td></tr>`).join("") +
    (aud.length ? "" : `<tr><td colspan="6" class="mute">${T("Aucun son.", "No sound yet.")}</td></tr>`);
  const asItem = t => ({kind:t.kind, served:t.served, name:t.name, rel:t.source || t.served, file:(t.source || t.served).split("/").pop(), native:t.native});
  $$("#aT [data-p]").forEach(b => b.onclick = () => playTrack(asItem(aud[+b.dataset.p])));
  $$("#aT [data-o]").forEach(b => b.onclick = () => location.href = "/dl/" + encPath(aud[+b.dataset.o].source));
  $$("#aT [data-x]").forEach(b => b.onclick = () => deleteItem(asItem(aud[+b.dataset.x])));
  const paintGrid = () => {
    const q = ($("#pQ").value || "").toLowerCase();
    const list = pic.filter(t => !q || (t.name + t.folder).toLowerCase().includes(q));
    $("#pG").innerHTML = list.map(t => `<div class="thumb" data-i="${pic.indexOf(t)}" title="${esc(t.folder ? t.folder + "/" : "")}${esc(t.name)}"><canvas data-s="${esc(t.served)}"></canvas><div class="cap">${esc(t.name)}</div></div>`).join("") || `<p class="mute">${T("Aucune image.", "No pictures yet.")}</p>`;
    const io = new IntersectionObserver(ents => ents.forEach(async e => { if (e.isIntersecting) { io.unobserve(e.target); drawSHR(e.target, await shrBlob(e.target.dataset.s)); } }));
    $$("#pG canvas").forEach(c => io.observe(c));
    $$("#pG .thumb").forEach(d => d.onclick = () => viewPicture(asItem(pic[+d.dataset.i])));
  };
  $("#pQ").oninput = paintGrid; paintGrid();
}

/* ============================================================ FILES */
async function showFiles() {
  const f = await api("/api/files");
  $("#main").innerHTML = win("w-files", T("Le dossier files", "The files folder"), `
    ${tip(`Le dossier <code>files</code> de la bibliothèque sert aux <b>documents isolés</b>, pas aux images disque. Un programme Apple II y envoie ou y reprend un fichier à la fois : par exemple <b>RetroWRITE II (CoGS Share)</b>, dans le catalogue Browse Disks, y dépose ses .odt avec Send (à ouvrir ensuite dans Word ou LibreOffice) et les relit avec Open. Le nom entre crochets est celui que voit l'Apple II (ProDOS, 15 caractères). 4 Mo maximum par fichier. Ce que vous mettez ici n'apparaît pas dans Browse.`,
          `The library's <code>files</code> folder holds <b>single documents</b>, not disk images. An Apple II program sends or fetches one file at a time there: for example <b>RetroWRITE II (CoGS Share)</b>, in the Browse Disks catalog, drops its .odt files there with Send (open them in Word or LibreOffice) and reads them back with Open. The name in brackets is what the Apple II sees (ProDOS, 15 characters). 4 MB max per file. What you put here does not show in Browse.`)}
    ${f.writable ? "" : `<p class="warnc">${T("Le partage est en lecture seule : l'Apple ne peut pas y envoyer de fichier.", "The share is read-only: the Apple cannot send files here.")}</p>`}
    <div class="toolbar needs-user"><button class="btn" id="fUp">${T("Ajouter des fichiers…", "Add files…")}</button></div>
    <div class="listwrap"><table class="list" id="fT"></table></div>`);
  $("#fT").innerHTML = `<tr><th></th><th>${T("Nom","Name")}</th><th>${T("Nom ProDOS","ProDOS name")}</th><th class="num">${T("Taille","Size")}</th><th>${T("Modifié","Modified")}</th><th></th></tr>` + f.files.map((x, i) =>
    `<tr class="row"><td>${ico("doc","·")}</td><td>${esc(x.name)}</td><td>[${esc(x.alias)}]</td><td class="num">${mb(x.bytes)}</td><td class="mute">${dt(x.mtime)}</td>
     <td class="nowrap"><button class="btn" data-d="${i}">${T("Télécharger","Download")}</button><button class="btn needs-admin" data-x="${i}">${T("Corbeille","Trash")}</button></td></tr>`).join("") +
    (f.files.length ? "" : `<tr><td colspan="6" class="mute">${T("Vide.", "Empty.")}</td></tr>`);
  $("#fUp").onclick = () => pickUpload("", "files");
  if (can("user")) dropZone($("#w-files"), () => "", "files");
  $$("#fT [data-d]").forEach(b => b.onclick = () => location.href = "/dl/files/" + encodeURIComponent(f.files[+b.dataset.d].name));
  $$("#fT [data-x]").forEach(b => b.onclick = async () => { const x = f.files[+b.dataset.x]; if (await confirmBox(T("Corbeille","Trash"), T(`<p>« ${esc(x.name)} » à la corbeille ?</p>`, `<p>Move “${esc(x.name)}” to the trash?</p>`))) { await act("files/delete", {name: x.name}, "OK"); showFiles(); } });
}

/* ============================================================ CATALOG LOCAL */
let LOC = null, LF = "all", LQ = "", LC = "", LPAGE = 0;
const LMARK = () => ({yours:["*","Yours (Local)"], newer:["!",T("Plus récent sur a2cogs","Newer on a2cogs")], added:["+","Added (Local)"], "":[" ",""]});
const CATN = () => ({F:"Featured", G:T("Jeux","Games"), C:T("Musique & art","Music & art"), E:T("Éducation","Education"), T:T("En ligne","Online"), S:T("Utilitaires","Utilities"), D:T("Démos & divers","Demos & odds")});
async function showLocal() {
  LOC = await api("/api/local");
  const L = LOC, on = L.enabled;
  $("#main").innerHTML = win("w-local", "CoGS Catalog Local R/W", `
    ${tip(`Une <b>copie de tout le catalogue a2cogs.com</b> sur le NAS : environ 2 400 titres dans 630 images, un peu moins de 2 Go. La carte la montre comme sa propre ligne dans Browse Disks, et chaque disque y est <b>inscriptible</b> : sauvegardes et meilleurs scores restent, contrairement au catalogue en ligne qui est en lecture seule. Côté carte : ${kbd("7")} Image/Audio Source, ${kbd("S")}, choisir ce NAS, puis ${kbd("C")} (ou ${kbd("T")} pour les quatre lignes d'un coup). Firmware 1.42 ou plus.<br>
      Les marques : <b>*</b> Yours (Local), vous y avez écrit, la synchro n'y touche plus. <b>!</b> une version plus récente existe sur a2cogs (la vôtre est gardée). <b>+</b> une image que vous avez ajoutée vous-même.`,
          `A <b>copy of the whole a2cogs.com catalog</b> on the NAS: about 2,400 titles in 630 images, a little under 2 GB. The card lists it as its own row in Browse Disks, and every disk in it is <b>writable</b>: saves and high scores stick, unlike the online catalog, which is read-only. On the card: ${kbd("7")} Image/Audio Source, ${kbd("S")}, pick this NAS, then ${kbd("C")} (or ${kbd("T")} for all four rows at once). Firmware 1.42 or later.<br>
      Marks: <b>*</b> Yours (Local), you wrote to it and sync leaves it alone. <b>!</b> a newer version is on a2cogs (yours is kept). <b>+</b> an image you added yourself.`)}
    <div id="locSum"></div>
    ${localChkHtml()}
    <div class="bar" id="locBar" style="margin:6px 0"><i style="width:0"></i></div>
    <div class="toolbar needs-admin">
      <button class="btn" id="lDl" title="${T("Récupère les titres nouveaux ou changés ; les Yours ne bougent pas", "Fetches new and changed titles; Yours are left alone")}">${on ? T("Synchroniser", "Sync") : T("Télécharger (≈ 2 Go)", "Download (≈ 2 GB)")}</button>
      <button class="btn" id="lStop">${T("Arrêter", "Stop")}</button>
      <button class="btn" id="lResY" ${on ? "" : "disabled"}>${T("Réinitialiser tous les Yours…", "Reset all Yours…")}</button>
      <button class="btn" id="lUp" ${on ? "" : "disabled"} title="${T("Ajouter une image .po/.2mg/.hdv à la copie (marquée +)", "Add a .po/.2mg/.hdv image to the copy (marked +)")}">${T("Ajouter une image…", "Add an image…")}</button>
      <label title="${T("Jusqu'au prochain redémarrage d'ACIM", "Until ACIM restarts")}"><input type="checkbox" id="lAuto" ${L.auto ? "checked" : ""}> ${T("Synchro auto (au démarrage et chaque jour)", "Auto sync (at start and daily)")}</label>
      <span class="spacer"></span>
      <button class="btn" id="lRm" ${on || L.images ? "" : "disabled"}>${T("Supprimer la copie…", "Remove the copy…")}</button>
    </div>
    ${on ? `<div class="toolbar">
      <select id="lF"><option value="all">${T("Toutes","All")}</option><option value="yours">* Yours (Local)</option><option value="newer">! ${T("Plus récentes sur a2cogs","Newer on a2cogs")}</option><option value="added">+ ${T("Ajoutées","Added")}</option></select>
      <select id="lC"><option value="">${T("Toutes catégories","All shelves")}</option>${L.cats.map(c => `<option value="${c.k}">${esc(CATN()[c.k] || c.name)}</option>`).join("")}</select>
      <input type="text" id="lQ" placeholder="${T("Rechercher un titre","Search a title")}" value="${esc(LQ)}" style="width:220px">
      <span class="mute" id="lN"></span>
    </div>
    <div class="listwrap"><table class="list" id="lT"></table></div><div class="pager" id="lP"></div>` : ""}`);
  paintLocalJob(L); bindLocChk();
  $("#lDl").onclick = async () => { if (!on && !await confirmBox(T("Télécharger le catalogue ?", "Download the catalog?"), T(`<p>Environ 2 Go vont être téléchargés dans <code>${esc(L.dir)}</code>. On peut arrêter et reprendre plus tard.</p>`, `<p>About 2 GB will be downloaded into <code>${esc(L.dir)}</code>. You can stop and pick it up later.</p>`), T("Télécharger", "Download"))) return; await act("local", {what: "sync"}, T("C'est parti.", "Started.")); };
  $("#lStop").onclick = () => act("local", {what: "stop"}, T("Arrêt demandé : les images en cours seront reprises à la prochaine synchro.", "Stopping: images in flight are fetched at the next sync."));
  $("#lAuto").onchange = e => act("local", {what: "autosync", on: e.target.checked});
  $("#lResY").onclick = async () => { if (await confirmBox(T("Réinitialiser tous les Yours ?", "Reset all Yours?"), T(`<p>Chaque image Yours (Local) (${L.yours || 0}) est remplacée par une copie neuve d'a2cogs. Tout ce que vous y avez écrit (sauvegardes, scores) est perdu. Téléchargez d'abord celles qui comptent.</p>`, `<p>Every Yours (Local) image (${L.yours || 0}) is replaced by a fresh copy from a2cogs. Everything you wrote to them (saves, scores) is lost. Download the ones you care about first.</p>`), T("Réinitialiser", "Reset"))) act("local", {what: "reset", file: "yours"}, T("Réinitialisation lancée.", "Reset started.")); };
  $("#lUp").onclick = () => pickUpload("", "local");
  if (on && can("admin")) dropZone($("#w-local"), () => "", "local");
  $("#lRm").onclick = async () => {
    if (!await confirmBox(T("Supprimer CoGS Catalog Local ?", "Remove CoGS Catalog Local?"), `<p>${esc(L.warning)}</p>`, T("Continuer", "Continue"))) return;
    const word = T("SUPPRIMER", "DELETE");
    const v = await dialog(T("Vraiment ?", "Really?"), `<p class="warnc">${T(`Toutes les images (${L.images || 0}) seront effacées, Yours compris. Tapez ${word} pour confirmer.`, `All images (${L.images || 0}) will be erased, Yours included. Type ${word} to confirm.`)}</p><input type="text" id="pIn">`, [{label:T("Annuler","Cancel"), value:null}, {label:T("Supprimer","Delete"), primary:true, collect: () => $("#pIn").value.trim().toUpperCase()}]);
    if (v !== word) return;
    const r = await act("local", {what: "remove", confirm: "SUPPRIMER"}); toast(T(`${r.deleted} image(s) supprimée(s).`, `${r.deleted} image(s) deleted.`)); showLocal();
  };
  if (on) {
    $("#lF").value = LF; $("#lC").value = LC;
    $("#lF").onchange = e => { LF = e.target.value; LPAGE = 0; paintLocalRows(); };
    $("#lC").onchange = e => { LC = e.target.value; LPAGE = 0; paintLocalRows(); };
    $("#lQ").oninput = e => { LQ = e.target.value; LPAGE = 0; paintLocalRows(); };
    paintLocalRows();
  }
}
let LASTBUSY = false;
function paintLocalJob(L) {
  const s = $("#locSum"); if (!s) return;
  const sync = L.synced ? new Date(L.synced * 1000).toLocaleString(loc()) : T("jamais", "never");
  s.innerHTML = L.busy ? `<b class="warnc">${esc(L.job)}</b>` :
    L.enabled ? T(`<b>${L.images}</b> images · <b>${L.titles}</b> titres · <b>${mb(L.bytes)}</b> · <b>${L.yours}</b> Yours · <b class="${L.newer ? "warnc" : ""}">${L.newer}</b> plus récentes · <b>${L.added}</b> ajoutées <span class="mute">· dernière synchro ${esc(sync)}</span>`,
                  `<b>${L.images}</b> images · <b>${L.titles}</b> titles · <b>${mb(L.bytes)}</b> · <b>${L.yours}</b> Yours · <b class="${L.newer ? "warnc" : ""}">${L.newer}</b> newer · <b>${L.added}</b> added <span class="mute">· last sync ${esc(sync)}</span>`) :
    `<span class="mute">${T("Pas encore téléchargé sur ce NAS.", "Not downloaded on this NAS yet.")} (${esc(L.dir)})</span>`;
  const bar = $("#locBar i"); const j = L.progress;
  if (bar) bar.style.width = j && j.total ? Math.round(100 * (j.bytes_total ? j.bytes / j.bytes_total : j.done / j.total)) + "%" : "0";
  $("#locBar").classList.toggle("hidden", !L.busy);
  if (LASTBUSY && !L.busy && TAB === "local") { LASTBUSY = false; showLocal(); }
  LASTBUSY = L.busy;
}
function paintLocalRows() {
  const q = LQ.trim().toLowerCase();
  const rows = LOC.rows.filter(r => (LF === "all" || r.status === LF) && (!LC || (LC === "F" ? r.featured : r.cat === LC)) && (!q || (r.name + " " + r.file).toLowerCase().includes(q)));
  $("#lN").textContent = rows.length + T(" titre(s)", " title(s)");
  const per = 100, pages = Math.max(1, Math.ceil(rows.length / per)); LPAGE = Math.min(LPAGE, pages - 1);
  const sl = rows.slice(LPAGE * per, LPAGE * per + per);
  const M = LMARK();
  $("#lT").innerHTML = `<tr><th></th><th>B</th><th>${T("Titre","Title")}</th><th>Machine</th><th>${T("Rayon","Shelf")}</th><th>${T("Fichier","File")}</th><th class="num">${T("Taille","Size")}</th><th>${T("État","State")}</th><th></th></tr>` + sl.map(r => {
    const mk = M[r.status] || M[""];
    return `<tr class="row"><td>${esc(mk[0])}</td><td>${r.boot ? "B" : ""}</td><td>${esc(r.name)}${r.retired ? ` <span class='mute'>(${T("retiré d'a2cogs","dropped by a2cogs")})</span>` : ""}</td>
      <td class="nowrap">${r.host === "gs" ? "IIGS" : "8-bit" + (r.need === 4 ? " (//e enh.)" : r.need === 3 ? " (//e)" : "")}${r.gsalso ? " + GS" : ""}</td><td>${esc(r.cat)}</td>
      <td class="mute">${esc(r.file)}</td><td class="num">${mb(r.bytes)}</td><td class="${r.status === "newer" ? "warnc" : ""}">${esc(mk[1])}</td>
      <td class="nowrap"><button class="btn" data-dl="${esc(r.file)}">${T("Télécharger","Download")}</button><button class="btn needs-user" data-mine="${esc(r.file)}" title="${T("Une copie rien qu'à vous dans votre dossier perso : vos sauvegardes y restent", "A copy just for you in your personal folder: your saves stay on it")}">${T("Ma copie","My copy")}</button>${r.status === "yours" || r.status === "newer" ? `<button class="btn needs-admin" data-rs="${esc(r.file)}">${T("Réinitialiser","Reset")}</button>` : ""}</td></tr>`;
  }).join("");
  $$("#lT [data-dl]").forEach(b => b.onclick = () => location.href = "/dl/local/" + encodeURIComponent(b.dataset.dl));
  $$("#lT [data-mine]").forEach(b => b.onclick = () => myCopy({local: b.dataset.mine}));
  $$("#lT [data-rs]").forEach(b => b.onclick = async () => { if (await confirmBox(T("Réinitialiser ?", "Reset?"), T(`<p>« ${esc(b.dataset.rs)} » sera remplacée par une copie neuve d'a2cogs. Ce que vous y avez écrit sera perdu.</p>`, `<p>“${esc(b.dataset.rs)}” will be replaced by a fresh copy from a2cogs. What you wrote to it will be lost.</p>`), T("Réinitialiser", "Reset"))) act("local", {what: "reset", file: b.dataset.rs}, "OK"); });
  $("#lP").innerHTML = pages > 1 ? `<button class="btn" id="lPrev" ${LPAGE ? "" : "disabled"}>◄</button> ${LPAGE + 1} / ${pages} <button class="btn" id="lNext" ${LPAGE < pages - 1 ? "" : "disabled"}>►</button>` : "";
  if (pages > 1) { $("#lPrev").onclick = () => { LPAGE--; paintLocalRows(); }; $("#lNext").onclick = () => { LPAGE++; paintLocalRows(); }; }
}

/* ============================================================ ASIMOV */
/* The whole Asimov archive as one list, like the Catalog Local: CoED walks
   its folders once a week and keeps the list on the NAS. */
let AQ = "", AM = "", AC = "", AF = "", APAGE = 0, ADEST = null, ATIMER = null, ASRC = localStorage.coedASrc || "asi";
const ASRCS = {all: T("Partout", "Everywhere"), local: "CoGS Catalog Local", asi: "Asimov", bdx: "Brutal Deluxe", w2gs: "What is the 2gs?", a3: "Apple ///", a2doc: "Doc Project"};
const ANAME = () => ASRCS[ASRC] || "Asimov";
const ATITLE = () => ({all: T("Chercher partout : toutes les archives et le CoGS Catalog Local", "Search everywhere: every archive and the CoGS Catalog Local"), bdx: T("Brutal Deluxe : collections IIGS, éditeurs français, underground", "Brutal Deluxe: IIGS collections, French publishers, underground"),
  w2gs: T("What is the 2gs? : jeux et logiciels du IIGS, avec leurs boîtes et manuels", "What is the 2gs?: IIGS games and software, with boxes and manuals"),
  a3: T("Apple /// : la bibliothèque de disques du Washington Apple Pi (apple3.org)", "Apple ///: the Washington Apple Pi disk library (apple3.org)"),
  a2doc: T("Apple II Documentation Project : manuels, livres, schémas", "Apple II Documentation Project: manuals, books, schematics")}[ASRC] || T("Asimov : la grande archive Apple II", "Asimov: the big Apple II archive"));
const ATIP = () => ({all: tip(`Une recherche dans <b>toutes les listes à la fois</b> : Asimov, Brutal Deluxe, What is the 2gs?, Doc Project, et la copie <b>CoGS Catalog Local</b> du NAS. CoED lit seulement les listes déjà construites (onglet de chaque archive) : rien ne part sur Internet pendant la recherche. La colonne <b>Source</b> dit d'où vient chaque réponse ; ✓ <b>déjà chez vous</b> marque un titre que votre bibliothèque a déjà. Le menu des dossiers filtre par source.`,
             `One search through <b>every list at once</b>: Asimov, Brutal Deluxe, What is the 2gs?, Doc Project, and the NAS's <b>CoGS Catalog Local</b> copy. CoED only reads the lists already built (each archive's tab): nothing goes to the Internet while you search. The <b>Source</b> column says where each answer comes from; ✓ <b>already yours</b> marks a title your library already has. The folder menu filters by source.`),
  w2gs: tip(`<b>What is the 2gs?</b> (whatisthe2gs.apple2.org.za) présente les logiciels du IIGS un par un : année, éditeur, scan de la boîte, souvent le manuel en PDF, et une archive <b>2image</b> (un .zip qui contient un .2mg : CoED l'ouvre à l'import, la carte monte le .2mg). CoED lit les pages de catégories puis la page de chaque titre, une à la fois avec une pause (≈ 15 à 30 minutes), garde la liste et repasse chaque semaine. Un disque importé d'ici reçoit tout seul son année, son éditeur, son genre et son manuel dans sa fiche.`,
            `<b>What is the 2gs?</b> (whatisthe2gs.apple2.org.za) presents IIGS software one title at a time: year, publisher, box scan, often the manual as a PDF, and a <b>2image</b> archive (a .zip holding a .2mg: CoED unpacks it on import, the card mounts the .2mg). CoED reads the category pages then each title's page, one at a time with a pause (≈ 15 to 30 minutes), keeps the list and comes back weekly. A disk imported from here gets its year, publisher, genre and manual in its card by itself.`),
  a3: tip(`Le catalogue <b>Apple ///</b> : la bibliothèque de disques SOS du <b>Washington Apple Pi</b>, conservée par apple3.org (Business BASIC, Pascal, jeux, utilitaires, démos…). CoED lit sa page de catégories puis chaque catégorie, une page à la fois (≈ 1 minute), garde la liste et repasse chaque semaine. <b>Importer</b> range le disque dans le dossier <b>iii</b> (créé au besoin) : c'est là que la carte, sur l'Apple ///, va chercher Your source. Les .dsk deviennent des .po tout seuls. Les disques à deux faces arrivent en deux fichiers (side 1, side 2).`,
             `The <b>Apple ///</b> catalog: the <b>Washington Apple Pi</b> SOS disk library, kept by apple3.org (Business BASIC, Pascal, games, utilities, demos…). CoED reads its category page then each category, one page at a time (≈ 1 minute), keeps the list and comes back weekly. <b>Import</b> puts the disk in the <b>iii</b> folder (made if needed): that is where the card, on the Apple ///, looks for Your source. .dsk files become .po by themselves. Two-sided disks come as two files (side 1, side 2).`),
  a2doc: tip(`L'<b>Apple II Documentation Project</b> (miroir mirrors.apple2.org.za) rassemble manuels, livres, schémas et notices de cartes. Il publie la liste de tous ses fichiers (index.txt) : CoED la lit en une seule requête, chaque semaine. <b>Ouvrir</b> lit le document dans le navigateur, depuis le miroir. Les manuels dont le nom contient celui d'un de vos jeux apparaissent aussi dans sa fiche.`,
             `The <b>Apple II Documentation Project</b> (mirrors.apple2.org.za mirror) gathers manuals, books, schematics and card notes. It publishes the list of all its files (index.txt): CoED reads it in a single request, every week. <b>Open</b> reads the document in the browser, from the mirror. Manuals whose name holds one of your games' names also show in its card.`)}[ASRC] || "");
const AFIT = () => ({ok: ["✓", T("La carte la monte telle quelle", "The card mounts it as is")],
                     maybe: ["~", T("Utilisable si c'est du ProDOS : CoED convertit le .dsk / .do, ouvre le .zip / .gz et les archives ShrinkIt (.shk, .sdk, .bxy)", "Usable if it holds ProDOS: CoED converts the .dsk / .do, unpacks the .zip / .gz and ShrinkIt archives (.shk, .sdk, .bxy)")],
                     no: ["✗", T("Pas pour la carte (.bny, .dc…) : ▶ Lancer ici ou CiderPress II", "Not for the card (.bny, .dc…): ▶ Run here or CiderPress II")],
                     doc: ["📖", T("Document : s'ouvre dans le navigateur", "Document: opens in the browser")]});
async function showAsimov() {
  if (!LIB) await loadLib();
  if (ADEST === null) ADEST = ME.home || (LIB.folders.find(f => f.path === "Imports") ? "Imports" : "");
  $("#main").innerHTML = win("w-asi", ATITLE(), `
    <div class="toolbar asrc"><span class="mute">${T("Archive :", "Archive:")}</span>
      <button class="btn${ASRC === "all" ? " on" : ""}" data-src="all">🔎 ${T("Partout", "Everywhere")}</button>
      <button class="btn${ASRC === "asi" ? " on" : ""}" data-src="asi">Asimov</button>
      <button class="btn${ASRC === "bdx" ? " on" : ""}" data-src="bdx">Brutal Deluxe</button>
      <button class="btn${ASRC === "w2gs" ? " on" : ""}" data-src="w2gs">What is the 2gs?</button>
      <button class="btn${ASRC === "a3" ? " on" : ""}" data-src="a3">Apple /// (apple3.org)</button>
      <button class="btn${ASRC === "a2doc" ? " on" : ""}" data-src="a2doc">Doc Project</button></div>
    ${ATIP()}
    ${ASRC === "bdx" ? tip(`<b>Brutal Deluxe</b> (brutaldeluxe.fr) conserve trois grandes collections : <b>IIGS</b> (les collections GS), <b>France</b> (≈ 150 éditeurs français, un dossier chacun) et <b>Underground</b> (≈ 100 groupes de crackers et de démos). Même principe qu'Asimov : CoED parcourt les dossiers en douceur (requêtes sortantes seulement, rien n'est ouvert sur le NAS), garde la liste et la rafraîchit chaque semaine. Le menu des dossiers filtre par collection, ou par éditeur / groupe.`,
          `<b>Brutal Deluxe</b> (brutaldeluxe.fr) keeps three big collections: <b>IIGS</b> (the GS collections), <b>France</b> (≈ 150 French publishers, one folder each) and <b>Underground</b> (≈ 100 crack and demo groups). Same idea as Asimov: CoED walks the folders gently (outbound requests only, nothing on the NAS is opened), keeps the list and refreshes it weekly. The folder menu filters by collection, or by publisher / group.`) : ""}
    <div ${ASRC !== "asi" ? 'style="display:none"' : ""}>
    ${tip(`<b>Asimov</b> (ftp.apple.asimov.net, miroir mirrors.apple2.org.za) garde des dizaines de milliers d'images disque Apple II. Il n'a pas de catalogue : CoED parcourt ses dossiers une fois (≈ 20 à 40 minutes, sans le surcharger), garde la liste sur le NAS (quelques Mo, pas les disques) et la rafraîchit chaque semaine. Cherchez, filtrez, puis <b>Importer</b> : le NAS télécharge le fichier dans le dossier choisi, comme « Depuis le web ». Colonne <b>Carte</b> : ✓ la carte le monte tel quel (.po, .2mg, .hdv) ; ~ utilisable si c'est du ProDOS (CoED convertit les .dsk / .do, ouvre les .zip et les archives ShrinkIt .shk / .sdk / .bxy, lit les .woz / .nib non protégés) ; ✗ pas pour la carte (.bny, .dc…), mais ▶ Lancer ici peut souvent le lancer.`,
          `<b>Asimov</b> (ftp.apple.asimov.net, mirror mirrors.apple2.org.za) holds tens of thousands of Apple II disk images. It has no catalog: CoED walks its folders once (≈ 20 to 40 minutes, gently), keeps the list on the NAS (a few MB, not the disks) and refreshes it every week. Search, filter, then <b>Import</b>: the NAS downloads the file into the folder you pick, like “From the web”. <b>Card</b> column: ✓ the card mounts it as is (.po, .2mg, .hdv); ~ usable if it holds ProDOS (CoED converts .dsk / .do, unpacks .zip and ShrinkIt .shk / .sdk / .bxy archives, reads unprotected .woz / .nib); ✗ not for the card (.bny, .dc…), though ▶ Run here can often run it.`)}</div>
    <div id="asiSum"></div>
    <div class="toolbar">
      <input type="text" id="aQ" placeholder="${T("Rechercher (ex. : lode runner)", "Search (e.g. lode runner)")}" value="${esc(AQ)}" style="width:220px">
      <select id="aM"><option value="">${T("Toutes machines", "All machines")}</option><option value="gs" ${AM === "gs" ? "selected" : ""}>IIGS</option><option value="8" ${AM === "8" ? "selected" : ""}>8-bit</option><option value="iii" ${AM === "iii" ? "selected" : ""}>Apple ///</option></select>
      <select id="aC"><option value="">${T("Tous dossiers", "All folders")}</option></select>
      <select id="aF"><option value="">${T("Tous formats", "All formats")}</option>${Object.entries(AFIT()).map(([k, v]) => `<option value="${k}" ${AF === k ? "selected" : ""}>${v[0]} ${esc(v[1].split(/[:(]/)[0])}</option>`).join("")}</select>
      <span class="mute" id="aN"></span>
      <button class="btn" id="aWish">☆ ${T("Souhaits", "Wish list")}${S.wishes ? ` <b class="warnc">★ ${S.wishes}</b>` : ""}</button>
      <span class="spacer"></span>
      ${ASRC === "a3" ? `<span class="mute needs-user">${T("Importé dans le dossier <b>iii</b>", "Imported into the <b>iii</b> folder")}</span><select id="aD" class="hidden"></select>` : `<label class="needs-user">${T("Importer dans", "Import into")} <select id="aD">${folderOptions(ADEST)}</select></label>`}
    </div>
    <div class="listwrap"><table class="list" id="aT"></table></div><div class="pager" id="aP"></div>`);
  let deb = null;
  $("#aQ").oninput = e => { AQ = e.target.value; APAGE = 0; clearTimeout(deb); deb = setTimeout(paintAsimov, 250); };
  $("#aM").onchange = e => { AM = e.target.value; APAGE = 0; paintAsimov(); };
  $("#aC").onchange = e => { AC = e.target.value; APAGE = 0; paintAsimov(); };
  $("#aF").onchange = e => { AF = e.target.value; APAGE = 0; paintAsimov(); };
  $("#aD").onchange = e => { ADEST = e.target.value; };
  $("#aWish").onclick = wishDialog;
  $$(".asrc [data-src]").forEach(b => b.onclick = () => { if (ASRC === b.dataset.src) return; ASRC = localStorage.coedASrc = b.dataset.src; AC = ""; APAGE = 0; showAsimov(); });
  await paintAsimov();
}
/* Progress of the walk: folders done out of folders known so far (or the
   size of the last walk, when bigger), files found, time left at this pace. */
function asiProgress(j) {
  const known = Math.max(j.dirs + (j.todo || 0), j.last_dirs || 0, 1);
  const pct = Math.min(99, Math.round(100 * j.dirs / known));
  const el = Date.now() / 1000 - j.started;
  const left = j.dirs > 5 ? el * (known - j.dirs) / j.dirs : 0;
  const hm = sec => sec >= 3600 ? Math.floor(sec / 3600) + " h " + String(Math.round(sec % 3600 / 60)).padStart(2, "0") : Math.max(1, Math.round(sec / 60)) + " min";
  return `<div class="bar" style="margin:6px 0"><i style="width:${pct}%"></i></div>
    <b class="warnc">${T(`Parcours de ${ANAME()} : ${pct} %`, `Walking ${ANAME()}: ${pct}%`)}</b> · ${T(`${j.dirs} dossiers sur ≈ ${known}`, `${j.dirs} of ≈ ${known} folders`)} · ${T(`${j.files} fichiers trouvés`, `${j.files} files found`)}${left ? " · " + T(`encore ≈ ${hm(left)}`, `≈ ${hm(left)} left`) : ""}
    <br><span class="mute">${T("Dossier en cours : ", "Now in: ")}${esc(j.current || "/")} · ${T(`CoED marche en douceur pour ne pas surcharger ${ANAME()} ; vous pouvez fermer cette page.`, `CoED walks gently so as not to load ${ANAME()}; you can close this page.`)}</span>`;
}
async function paintAsimov() {
  if (TAB !== "asi" || !$("#aT")) return;
  let A;
  try { A = await api(`/api/asimov?src=${ASRC}&q=${encodeURIComponent(AQ)}&m=${AM}&cat=${encodeURIComponent(AC)}&fit=${AF}&page=${APAGE}`); } catch (e) { $("#asiSum").textContent = e.message; return; }
  const j = A.job || {};
  if (A.all) {
    $("#asiSum").innerHTML = (AQ.trim().length < 2 ? `<b>${T("Tapez au moins deux lettres pour chercher dans toutes les archives.", "Type at least two letters to search every archive.")}</b>` : T(`<b>${A.total}</b> réponse(s) dans ${A.cats.length} source(s)`, `<b>${A.total}</b> answer(s) from ${A.cats.length} source(s)`)) +
      (A.capped.length ? ` <span class="mute">· ${T(`seulement les ${400} premières par source (${A.capped.map(k => ASRCS[k]).join(", ")}) : précisez la recherche`, `only the first ${400} per source (${A.capped.map(k => ASRCS[k]).join(", ")}): narrow the search`)}</span>` : "") +
      (A.empty.length ? `<br><span class="mute">${T(`Listes pas encore construites : ${A.empty.map(k => ASRCS[k]).join(", ")} (ouvrez leur onglet pour les construire).`, `Lists not built yet: ${A.empty.map(k => ASRCS[k]).join(", ")} (open their tab to build them).`)}</span>` : "");
  } else
  $("#asiSum").innerHTML = (A.count ? T(`<b>${A.count}</b> fichiers dans <b>${A.dirs}</b> dossiers · liste du ${dt(A.built)}`, `<b>${A.count}</b> files in <b>${A.dirs}</b> folders · list of ${dt(A.built)}`)
      : `<span class="mute">${T("La liste n'est pas encore faite sur ce NAS.", "The list is not built on this NAS yet.")}</span>`) +
    (j.on ? asiProgress(j)
          : ` <button class="btn needs-admin" id="aBuild">${A.count ? T("Rafraîchir maintenant", "Refresh now") : ({bdx: T("Construire la liste (≈ 10 min)", "Build the list (≈ 10 min)"), w2gs: T("Construire la liste (≈ 20 min)", "Build the list (≈ 20 min)"), a2doc: T("Construire la liste (1 min)", "Build the list (1 min)"), a3: T("Construire la liste (1 min)", "Build the list (1 min)")}[ASRC] || T("Construire la liste (≈ 30 min)", "Build the list (≈ 30 min)"))}</button>`) +
    (j.error ? `<br><span class="mute">${T("Dernier souci : ", "Last hiccup: ")}${esc(j.error)}</span>` : "");
  if ($("#aBuild")) $("#aBuild").onclick = async () => { await act("asimov/build", {src: ASRC}); paintAsimov(); };
  clearTimeout(ATIMER); if (j.on) ATIMER = setTimeout(paintAsimov, 3000);
  const sel = $("#aC");
  const lab = c => A.all ? (ASRCS[c] || c) : A.labels ? (c.includes("/") ? "\u00a0\u00a0\u00a0" + c.split("/").slice(1).join("/") : "▸ " + (A.labels[c] || c)) : (c || "/");
  if (A.all) { sel.innerHTML = `<option value="">${T("Toutes sources", "All sources")}</option>` + A.cats.map(([c, n]) => `<option value="${esc(c)}" ${c === AC ? "selected" : ""}>${esc(lab(c))} (${n})</option>`).join(""); if (AC && !A.cats.some(([c]) => c === AC)) sel.innerHTML += `<option value="${esc(AC)}" selected>${esc(lab(AC))}</option>`; }
  else if (sel.options.length <= 1 && A.cats.length) sel.innerHTML += A.cats.map(([c, n]) => `<option value="${esc(c)}" ${c === AC ? "selected" : ""}>${esc(lab(c))} (${n})</option>`).join("");
  $("#aN").textContent = A.total + T(" fichier(s)", " file(s)");
  const F = AFIT(), pages = Math.max(1, Math.ceil(A.total / A.per));
  $("#aT").innerHTML = `<colgroup><col><col class="c-m"><col class="c-f"><col class="c-s"><col class="c-c"><col class="c-i"></colgroup><tr><th>${T("Nom", "Name")}</th><th>Machine</th><th>${A.all ? T("Source · dossier", "Source · folder") : T("Dossier " + ANAME(), ANAME() + " folder")}</th><th class="num">${T("Taille", "Size")}</th><th class="fitc">${T("Carte", "Card")}</th><th></th></tr>` +
    A.rows.map((r, i) => `<tr class="row${r.fit === "no" ? " skip" : ""}"><td>${esc(r.n)}${r.m === "iii" && r.what ? `<br><span class="mute">${esc(r.what)}</span>` : ""}</td><td class="nowrap">${r.m === "gs" ? "IIGS" : r.m === "iii" ? "Apple ///" : "8-bit"}</td><td class="mute apath">${A.all ? `<b>${esc(ASRCS[r.src] || r.src)}</b> · ` : ""}${esc(r.f)}${r.have ? ` <span class="warnc">✓ ${T("déjà chez vous", "already yours")}</span>` : ""}${r.pub || r.y ? `<br>${esc([r.pub, r.y].filter(Boolean).join(" · "))}` : ""}</td><td class="num">${r.s ? mb(r.s) : ""}</td>
      <td class="fitc" title="${esc(F[r.fit][1])}">${F[r.fit][0]}</td><td class="nowrap acts">${r.local ? `<span class="mute" title="${T("Déjà sur la carte : Browse Catalog Local", "Already on the card: Browse Catalog Local")}">${T("Sur la carte", "On the card")}</span>` : r.doc ? `<a class="btn" href="${esc(r.url)}" target="_blank" rel="noopener">${T("Ouvrir", "Open")}</a>` : `<button class="btn needs-user" data-ai="${i}">${T("Importer", "Import")}</button> <button class="btn needs-user" data-aw="${i}" title="${T("Ajouter ce titre à la liste de souhaits : CoED préviendra quand une version que la carte monte telle quelle apparaîtra", "Add this title to the wish list: CoED tells you when a version the card mounts as is turns up")}">☆</button>`}</td></tr>`).join("") +
    (A.count && !A.rows.length && !(A.all && AQ.trim().length < 2) ? `<tr><td colspan="6" class="mute">${T("Rien ne correspond.", "Nothing matches.")}</td></tr>` : "");
  /* the action column is as wide as its buttons, whatever the font and the language */
  const ci = $("#aT col.c-i");
  if (ci) { ci.style.width = ""; const w = Math.max(0, ...$$("#aT td.acts").map(td => [...td.children].reduce((w, b) => w + b.getBoundingClientRect().width, 0))); if (w) ci.style.width = Math.ceil(w + 24) + "px"; }
  $$("#aT [data-aw]").forEach(b => b.onclick = async () => {
    const r = A.rows[+b.dataset.aw];
    const t = await promptBox(T("Liste de souhaits", "Wish list"), T("Titre à guetter (raccourcissez-le pour trouver toutes les versions)", "Title to watch for (shorten it to catch every version)"), wishTitle(r.n), T("Ajouter", "Add"));
    if (!t || !t.trim()) return;
    await act("wish/add", {title: t.trim(), src: (r.f ? r.f + "/" : "") + r.n}, T(`« ${t.trim()} » ajouté aux souhaits.`, `“${t.trim()}” added to the wish list.`));
    b.textContent = "★"; b.disabled = true;
  });
  $$("#aT [data-ai]").forEach(b => b.onclick = async () => {
    const r = A.rows[+b.dataset.ai];
    const dest = (r.m === "iii" || ASRC === "a3") ? "iii" : ADEST || "";
    const res = await act("import", {url: r.url, folder: dest}, T(`Téléchargement de ${r.n} lancé : suivez-le dans l'onglet Disques.`, `Download of ${r.n} started: follow it in the Disks tab.`));
    JOBS = [res.job].concat(JOBS); b.textContent = "✓"; b.disabled = true;
  });
  $("#aP").innerHTML = pages > 1 ? `<button class="btn" id="aPrev" ${APAGE ? "" : "disabled"}>◄</button> ${APAGE + 1} / ${pages} <button class="btn" id="aNext" ${APAGE < pages - 1 ? "" : "disabled"}>►</button>` : "";
  if (pages > 1) { $("#aPrev").onclick = () => { APAGE--; paintAsimov(); }; $("#aNext").onclick = () => { APAGE++; paintAsimov(); }; }
}

/* ============================================================ LOG */
let LOGF = "";
function logClass(t) { return /fail|cannot|rejected|dropped|error|stopped/i.test(t) ? "e" : /\bPUT\b|written|yours now|web[ :]/.test(t) ? "w" : ""; }
function showLog() {
  $("#main").innerHTML = win("w-log", T("Journal d'ACIM", "ACIM log"), `
    ${tip("Tout ce que la carte demande au partage, en direct : pages de catalogue, blocs de disque lus (<code>GET … [début-fin]</code>), écritures (<code>PUT</code>), synchros, conversions, et les actions faites depuis cette page (<code>web</code>, avec le nom du compte).",
          "Everything the card asks the share for, live: catalog pages, disk blocks read (<code>GET … [start-end]</code>), writes (<code>PUT</code>), syncs, conversions, and actions made from this page (<code>web</code>, with the account name).")}
    <div class="toolbar"><input type="text" id="lgQ" placeholder="${T("Filtrer (ex. PUT, catalog, web)", "Filter (e.g. PUT, catalog, web)")}" value="${esc(LOGF)}" style="width:260px">
      <label><input type="checkbox" id="lgA" checked> ${T("Défilement auto", "Auto scroll")}</label><span class="spacer"></span><span class="mute">${T("Ambre : écritures et actions web. Rouge : erreurs.", "Amber: writes and web actions. Red: errors.")}</span></div>
    <div id="log"></div>`) + win("w-cards", T("Cartes CoGS vues", "CoGS cards seen"), `${tip("Chaque machine qui a parlé au partage depuis le démarrage d'ACIM, avec ce qu'elle a demandé en dernier.", "Every machine that talked to the share since ACIM started, with what it asked for last.")}<div id="cardsT"></div>`);
  $("#lgQ").oninput = e => { LOGF = e.target.value; redrawLog(); };
  redrawLog(); paintCards();
}
function redrawLog() {
  const q = LOGF.toLowerCase();
  $("#log").innerHTML = LOGLINES.filter(t => !q || t.toLowerCase().includes(q)).slice(-800).map(t => `<span class="${logClass(t)}">${esc(t)}</span>`).join("\n");
  const l = $("#log"); l.scrollTop = l.scrollHeight;
}
function appendLog(lines) {
  const l = $("#log"); if (!l || !lines.length) return;
  const q = LOGF.toLowerCase();
  lines.filter(x => !q || x.t.toLowerCase().includes(q)).forEach(x => l.insertAdjacentHTML("beforeend", (l.childNodes.length ? "\n" : "") + `<span class="${logClass(x.t)}">${esc(x.t)}</span>`));
  if ($("#lgA") && $("#lgA").checked) l.scrollTop = l.scrollHeight;
}
function paintCards() {
  const t = $("#cardsT"); if (!t) return;
  t.innerHTML = CARDS.length ? `<table class="list"><tr><th>${T("Adresse","Address")}</th><th>${T("Client","Client")}</th><th class="num">${T("Requêtes","Requests")}</th><th class="num">${T("Lectures","Reads")}</th><th class="num">${T("Écritures","Writes")}</th><th>${T("Dernière demande","Last request")}</th><th>${T("Il y a","Ago")}</th></tr>` +
    CARDS.map(c => `<tr><td>${esc(c.ip)}</td><td class="mute">${esc(c.ua || "?")}</td><td class="num">${c.requests}</td><td class="num">${c.reads}</td><td class="num">${c.writes}</td><td>${esc(c.path)}</td><td class="nowrap">${c.ago < 60 ? Math.round(c.ago) + " s" : Math.round(c.ago / 60) + " min"}</td></tr>`).join("") + `</table>` :
    `<p class="mute">${T("Aucune carte n'a encore parlé au partage depuis le démarrage d'ACIM.", "No card has talked to the share since ACIM started.")}</p>`;
}

/* ============================================================ NOW ON THE IIGS */
function ago(s) { return s == null ? "" : s < 60 ? Math.round(s) + " s" : s < 3600 ? Math.round(s / 60) + " min" : Math.round(s / 3600) + " h"; }
function nowHtml(full) {
  if (!NOW.length) return full ? `<p class="mute">${T("Rien depuis un quart d'heure : la carte n'a lu ni écrit aucun disque de ce partage.", "Nothing in the last quarter hour: the card has not read or written any disk from this share.")}</p>` : "";
  return NOW.map(n => {
    const w = n.write != null && n.write < 3, r = n.read != null && n.read < 3;
    const state = w ? T("écrit", "writing") : r ? T("lit", "reading") : (n.write != null && n.write <= (n.read == null ? 1e9 : n.read)) ? T("écrit il y a ", "wrote ") + ago(n.write) + T("", " ago") : T("lu il y a ", "read ") + ago(n.read) + T("", " ago");
    return `<span class="nowitem" data-rel="${esc(n.rel)}"><span class="led ${w ? "w" : r ? "r" : ""}"></span> <b>${esc(n.name)}</b> <span class="mute">${state}</span></span>`;
  }).join(full ? "<br>" : " · ");
}
function paintNow() {
  const el = $("#nowbar"); if (el) {
    el.innerHTML = NOW.length ? `<span class="nowt">${T("▶ EN CE MOMENT SUR LE IIGS", "▶ NOW ON THE IIGS")}</span> ${nowHtml(false)}` : "";
    $$(".nowitem", el).forEach(a => a.onclick = () => { const it = libItems().find(x => x.rel === a.dataset.rel); if (it) diskCard(it); });
  }
  const c = $("#nowFull"); if (c) c.innerHTML = nowHtml(true);
}

/* ============================================================ IMPORT FROM THE WEB */
function paintJobs() {
  const el = $("#jobs"); if (!el) return;
  const live = JOBS.filter(j => j.state === "run" || Date.now() / 1000 - j.started < 600);
  el.innerHTML = live.map(j => j.state === "run"
    ? `<div class="job">⇣ ${esc(j.name || j.url)} <span class="bar" style="display:inline-block;width:160px;vertical-align:middle"><i style="width:${j.total ? Math.min(100, j.got / j.total * 100) : 30}%"></i></span> <span class="mute">${mb(j.got)}${j.total ? " / " + mb(j.total) : ""}</span></div>`
    : j.state === "done" ? `<div class="job mute">✓ ${esc(j.files.join(", "))}</div>`
    : `<div class="job warnc">✗ ${esc(j.name || j.url)} : ${esc(j.error)}</div>`).join("");
}
async function webImport() {
  const r = await dialog(T("Importer depuis le web", "Import from the web"), `<div class="form">
      <label>${T("Adresse", "Address")}</label><input type="text" id="wUrl" placeholder="https://…/disk.po" autocomplete="off" inputmode="url">
      <label>${T("Dossier", "Folder")}</label><select id="wDir">${folderOptions(CUR || ME.home || "")}</select>
    </div>
    ${tip(`Collez le lien direct d'une image disque : <b>.po</b>, <b>.2mg</b>, <b>.hdv</b>, <b>.dsk</b> / <b>.do</b> (convertie toute seule si c'est du ProDOS), ou une archive <b>.zip</b> / <b>.gz</b> qui en contient. Le NAS la télécharge lui-même : rien ne passe par votre téléphone ou votre ordinateur.<br>
      Où trouver ? <b>Asimov</b> (mirrors.apple2.org.za, clic droit sur un fichier > copier le lien), <b>Internet Archive</b> (archive.org, « DOWNLOAD OPTIONS » > clic droit sur le fichier). Les archives <b>ShrinkIt</b> (.shk, .sdk, .bxy) sont décompressées toutes seules : un disque archivé redevient un .po, des fichiers archivés sont rangés sur un nouveau disque ProDOS .po (dossiers, types et forks de ressources gardés).`,
      `Paste the direct link to a disk image: <b>.po</b>, <b>.2mg</b>, <b>.hdv</b>, <b>.dsk</b> / <b>.do</b> (converted by itself if it is ProDOS), or a <b>.zip</b> / <b>.gz</b> archive holding one. The NAS downloads it itself: nothing goes through your phone or computer.<br>
      Where to look? <b>Asimov</b> (mirrors.apple2.org.za, right-click a file > copy link), <b>Internet Archive</b> (archive.org, “DOWNLOAD OPTIONS” > right-click the file). <b>ShrinkIt</b> archives (.shk, .sdk, .bxy) are unpacked by themselves: an archived disk becomes a .po again, archived files are put on a new ProDOS .po disk (folders, types and resource forks kept).`)}`,
    [{label:T("Annuler","Cancel"), value:null}, {label:T("Importer","Import"), primary:true, collect: () => {
      const u = $("#wUrl").value.trim(); if (!/^https?:\/\//i.test(u)) { $("#wUrl").style.outline = "2px solid red"; return false; }
      return {url: u, folder: $("#wDir").value}; }}]);
  if (!r) return;
  let pk;
  try { pk = (await act("import/peek", {url: r.url})).peek; } catch (e) { return; }
  if (pk.kind === "dir") return webPick(pk, r.folder);
  const res = await act("import", r, T("Téléchargement lancé : suivez-le au-dessus de la liste.", "Download started: follow it above the list."));
  JOBS = [res.job].concat(JOBS); paintJobs();
}
/* Asimov: start the folder picker on its disk images, with shortcuts. */
const ASIMOV = "https://mirrors.apple2.org.za/ftp.apple.asimov.net/images/";
const ASI_MARKS = [["", () => T("Tout", "All")], ["games/", () => T("Jeux", "Games")], ["gs/", () => "IIGS"], ["educational/", () => T("Éducatif", "Education")], ["utility/", () => T("Utilitaires", "Utilities")], ["non-english/french/", () => T("En français", "In French")]];
async function asimov(start) {
  const url = typeof start === "string" ? start : (localStorage.coedAsimov || ASIMOV);
  let pk;
  try { pk = (await act("import/peek", {url})).peek; } catch (e) { if (url !== ASIMOV) { localStorage.coedAsimov = ""; return asimov(ASIMOV); } return; }
  if (pk.kind === "dir") return webPick(pk, CUR || ME.home || "", true);
}
/* A web folder (Asimov, archive.org): pick the files, or open a sub-folder. */
async function webPick(pk, folder, asi) {
  const up = pk.url.replace(/[^/]+\/?$/, "");
  asi = asi || pk.url.startsWith(ASIMOV);
  if (asi) localStorage.coedAsimov = pk.url;
  const marks = asi ? `<div class="toolbar">${ASI_MARKS.map(([m, l]) => `<button class="btn" data-dir="${esc(ASIMOV + m)}">${esc(l())}</button>`).join(" ")}</div>` : "";
  const h = `${marks}<p class="mute" style="word-break:break-all">${esc(pk.url)}</p>
    <div class="picklist">
      ${up && up !== pk.url && /^https?:\/\/[^/]+\//.test(up) ? `<div><a href="#" data-dir="${esc(up)}">▲ ..</a></div>` : ""}
      ${pk.dirs.map(d => `<div><a href="#" data-dir="${esc(d.url)}">▸ ${esc(d.name)}/</a></div>`).join("")}
      ${pk.files.map((f, i) => `<label class="pick"><input type="checkbox" data-i="${i}" ${f.ok ? "" : "disabled"}> ${esc(f.name)}${f.ok ? "" : ` <span class="mute">(${T("pas pour la carte", "not for the card")})</span>`}</label>`).join("") || `<p class="mute">${T("Aucune image disque dans ce dossier.", "No disk image in this folder.")}</p>`}
    </div>
    ${tip("Cochez les fichiers à importer, ou ouvrez un sous-dossier. Les .dsk qui contiennent du ProDOS deviennent des .po tout seuls ; un vrai disque DOS 3.3 est importé mais la carte ne peut pas s'en servir : il apparaît grisé dans la liste, avec l'explication.",
          "Tick the files to import, or open a sub-folder. A .dsk holding ProDOS becomes a .po by itself; a real DOS 3.3 disk is imported but the card cannot use it: it shows greyed in the list, with the reason.")}`;
  const p = dialog(T("Choisir dans le dossier", "Pick from the folder"), h, [{label:T("Annuler","Cancel"), value:null},
    {label:T("Importer la sélection", "Import the selection"), primary:true, collect: () => $$("#dlgB input[data-i]:checked").map(c => pk.files[+c.dataset.i])}]);
  $$("#dlgB [data-dir]").forEach(a => a.onclick = async e => {
    e.preventDefault(); closeDialog(null);
    try { const n = (await act("import/peek", {url: a.dataset.dir})).peek; if (n.kind === "dir") webPick(n, folder, asi); } catch (er) {}
  });
  const sel = await p;
  if (!sel || !sel.length) return;
  for (const f of sel) { const res = await act("import", {url: f.url, folder}); JOBS = [res.job].concat(JOBS); }
  paintJobs(); toast(T(`${sel.length} téléchargement(s) lancé(s).`, `${sel.length} download(s) started.`));
}

/* Tidy up: suggest a folder for each disk of the current folder, from the
   Asimov path it came from or from its name. Nothing moves until you say so. */
async function tidyUp() {
  const plan = await act("tidy/plan", {folder: CUR});
  if (!plan.items.length) return toast(T("Aucun disque dans ce dossier.", "No disk in this folder."));
  const opts = sel => `<option value="">${T("(laisser ici)", "(leave here)")}</option>` + plan.folders.map(f => `<option ${f === sel ? "selected" : ""}>${esc(f)}</option>`).join("");
  const rows = plan.items.map((it, i) => `<tr><td>${esc(it.name)}</td><td><select data-t="${i}">${opts(it.guess)}</select></td></tr>`).join("");
  const r = await dialog(T("Ranger les disques", "Tidy up the disks"), `
    ${tip("CoED propose un dossier pour chaque disque de <b>" + esc(CUR || "(racine)") + "</b> : d'après le dossier Asimov d'où il vient, sinon d'après son nom. Changez ce qui ne va pas, ou laissez « (laisser ici) ». Les dossiers manquants sont créés. Notes, favoris et versions suivent le disque. Un disque déplacé ne se remonte plus depuis Récents sur l'Apple II : reprenez-le dans Your source.",
          "CoED suggests a folder for each disk in <b>" + esc(CUR || "(top level)") + "</b>: from the Asimov folder it came from, else from its name. Change what is wrong, or leave “(leave here)”. Missing folders are made. Notes, favorites and versions follow the disk. A moved disk no longer mounts from Recent on the Apple II: pick it again in Your source.")}
    <div class="picklist"><table class="list">${rows}</table></div>`,
    [{label: T("Annuler", "Cancel"), value: null}, {label: T("Ranger", "Tidy up"), primary: true, collect: () =>
      $$("#dlgB select[data-t]").map(sel => ({rel: plan.items[+sel.dataset.t].rel, folder: sel.value})).filter(m => m.folder)}]);
  if (!r || !r.length) return;
  const res = await act("tidy", {moves: r});
  toast(T(`${res.moved} disque(s) rangé(s).`, `${res.moved} disk(s) moved.`) + (res.errors.length ? " " + res.errors.join(" ; ") : ""));
  LIB = null; await showLib();
}

/* ============================================================ PARTY MODE */
/* A full-screen page for the TV: what the IIGS is playing right now, big,
   with its box; the most played games and the clock when it is idle.
   Open it with the Party button, or bookmark /#party on the TV's browser. */
let PARTY = null;
async function partyMode() {
  if (PARTY) return;
  if (!LIB) await loadLib();
  const el = document.createElement("div");
  el.id = "party"; el.className = "party";
  el.innerHTML = `<div class="ptop"><span class="plogo">${$("#menubar .logo") ? $("#menubar .logo").outerHTML : "CoED"}</span><span id="pClock"></span><button class="btn" id="pX" title="Esc">✕</button></div>
    <div class="pmain"><div class="pbox" id="pBox"></div><div class="pinfo" id="pInfo"></div></div>
    <div class="pfoot" id="pFoot"></div>`;
  document.body.appendChild(el);
  PARTY = {rel: null, timer: null, wake: null, idle: 0};
  $("#pX").onclick = partyExit;
  document.addEventListener("keydown", partyKey);
  try { if (el.requestFullscreen) await el.requestFullscreen(); } catch (e) {}
  try { if (navigator.wakeLock) PARTY.wake = await navigator.wakeLock.request("screen"); } catch (e) {}
  partyPaint();
  PARTY.timer = setInterval(partyPaint, 2000);
}
function partyKey(e) { if (e.key === "Escape") partyExit(); }
function partyExit() {
  if (!PARTY) return;
  clearInterval(PARTY.timer);
  try { if (PARTY.wake) PARTY.wake.release(); } catch (e) {}
  try { if (document.fullscreenElement) document.exitFullscreen(); } catch (e) {}
  document.removeEventListener("keydown", partyKey);
  const el = $("#party"); if (el) el.remove();
  PARTY = null;
  if (location.hash === "#party") history.replaceState(null, "", location.pathname);
}
async function partyArt(box, rel) {
  box.innerHTML = "";
  let c = null;
  try { c = await api("/api/card?rel=" + encodeURIComponent(rel)); } catch (e) {}
  if (!PARTY || PARTY.rel !== rel) return;
  if (c && c.shot) {
    box.innerHTML = `<img src="/api/shot?rel=${encodeURIComponent(rel)}" alt="">`;
  } else if (c && c.cover) {
    const cv = document.createElement("canvas"); box.appendChild(cv);
    fetch("/api/cover?rel=" + encodeURIComponent(rel)).then(r => r.arrayBuffer()).then(b => drawSHR(cv, b, b.byteLength >= 32768 ? 32256 : 32200));
  } else if (c && c.pic) {
    box.innerHTML = `<img src="/api/pic?rel=${encodeURIComponent(rel)}&t=${c.pic.at}" alt="">`;
  } else if (c && c.title) {
    box.innerHTML = `<img src="${diskPic(rel, c.title.file)}" alt="">`;
  } else {
    box.innerHTML = `<div class="pnoart">◘</div>`;
  }
}
function partyPaint() {
  if (!PARTY || !$("#party")) return;
  const d = new Date();
  $("#pClock").textContent = d.toLocaleTimeString(LANG === "fr" ? "fr-FR" : "en-US", {hour: "2-digit", minute: "2-digit"});
  const disks = LIB ? LIB.disks : [];
  const top = disks.filter(x => x.plays).sort((a, b) => b.plays - a.plays).slice(0, 5);
  const n = NOW.find(x => (x.read != null && x.read < 1800) || (x.write != null && x.write < 1800));
  const box = $("#pBox"), info = $("#pInfo");
  if (n) {
    const disk = disks.find(x => x.rel === n.rel) || {};
    if (PARTY.rel !== n.rel) { PARTY.rel = n.rel; partyArt(box, n.rel); }
    const w = n.write != null && n.write < 3, r = n.read != null && n.read < 3;
    info.innerHTML = `<div class="pnow">${T("▶ EN CE MOMENT SUR LE IIGS", "▶ NOW ON THE IIGS")}</div>
      <div class="ptitle">${esc(n.name)}</div>
      <div class="psub">${esc(disk.folder || "")}</div>
      <div class="pstate"><span class="led ${w ? "w" : r ? "r" : ""}"></span> ${w ? T("sauvegarde en cours…", "saving…") : r ? T("la carte lit le disque", "the card is reading the disk") : T("en jeu", "playing")}</div>
      ${disk.plays ? `<div class="psub">${T(`lancé ${disk.plays} fois`, `started ${disk.plays} time${disk.plays > 1 ? "s" : ""}`)}</div>` : ""}`;
  } else {
    if (PARTY.rel !== "") { PARTY.rel = ""; box.innerHTML = ""; }
    // idle: a slow wall of the boxes we have
    const withArt = disks.filter(x => x.cov || picUrl(x));
    if (withArt.length && (!PARTY.idle || Date.now() - PARTY.idle > 8000)) {
      PARTY.idle = Date.now();
      const pick = withArt[Math.floor(Math.random() * withArt.length)];
      if (picUrl(pick)) box.innerHTML = `<img src="${picUrl(pick)}" alt="">`;
      else {
        const cv = document.createElement("canvas"); box.innerHTML = ""; box.appendChild(cv);
        fetch("/api/cover?rel=" + encodeURIComponent(pick.rel)).then(r => r.arrayBuffer()).then(b => drawSHR(cv, b, b.byteLength >= 32768 ? 32256 : 32200));
      }
      box.dataset.name = pick.name;
    } else if (!withArt.length && !box.innerHTML) box.innerHTML = `<div class="pnoart">][</div>`;
    info.innerHTML = `<div class="pnow">${T("L'APPLE II ATTEND", "THE APPLE II IS WAITING")}</div>
      <div class="ptitle">${T("Qui joue ?", "Who's playing?")}</div>
      <div class="psub">${box.dataset.name ? esc(box.dataset.name) : ""}</div>
      <div class="psub">${S.disks || 0} ${T("disques sur le NAS", "disks on the NAS")}</div>`;
  }
  $("#pFoot").innerHTML = top.length ? `<b>${T("Les plus joués", "Most played")}</b> ` + top.map((x, i) => `<span class="ptop5">${i + 1}. ${esc(x.name)} <span class="mute">×${x.plays}</span></span>`).join("") : `<span class="mute">${T("Les jeux les plus joués s'afficheront ici.", "The most played games will show here.")}</span>`;
}

/* ============================================================ WISH LIST */
const wishTitle = n => n.replace(/\.(po|2mg|hdv|dsk|do|nib|woz|zip|gz|shk|sdk|bxy|bny)$/i, "").replace(/\s*[\(\[].*?[\)\]]/g, "").replace(/[_]+/g, " ")
  .replace(/^\s*\d+[a-z]?\s*-\s*/i, "").replace(/\s+v?\d+(\.\d+)+.*$/i, "").replace(/\s+(disk|side|disque|face)\s*[0-9a-d]\b.*$/i, "").trim();
async function wishDialog() {
  let V = await act("wish/list", {});
  const body = () => `
    ${tip(`Notez les jeux que vous cherchez. CoED les guette dans la liste d'<b>Asimov</b> (rafraîchie chaque semaine) et dans le <b>catalogue a2cogs</b>. Une étoile ★ s'allume, ici et sous les compteurs, quand une version que la carte monte telle quelle (.po, .2mg, .hdv) apparaît, ou quand le catalogue a2cogs a le titre (la carte le démarre alors depuis Browse Disks). Ajoutez un titre ici, ou avec ☆ sur une ligne de l'onglet Archives.`,
          `Note the games you are looking for. CoED watches for them in the <b>Asimov</b> list (refreshed weekly) and the <b>a2cogs catalog</b>. A star ★ lights up, here and under the counters, when a version the card mounts as is (.po, .2mg, .hdv) turns up, or when the a2cogs catalog has the title (the card then boots it from Browse Disks). Add a title here, or with ☆ on a row of the Archives tab.`)}
    <div class="toolbar needs-user"><input type="text" id="wT" placeholder="${T("Titre (ex. : Karateka)", "Title (e.g. Karateka)")}" style="width:260px"><button class="btn" id="wAdd">${T("Ajouter", "Add")}</button></div>
    ${V.asimov_built ? "" : `<p class="warnc">${T("La liste Asimov n'est pas encore faite : lancez-la dans l'onglet Archives.", "The Asimov list is not built yet: start it in the Archives tab.")}</p>`}
    ${V.items.length ? `<div class="picklist"><table class="list"><tr><th>${T("Titre", "Title")}</th><th>${T("Trouvé", "Found")}</th><th></th></tr>` + V.items.map((w, i) => `<tr><td><b>${esc(w.title)}</b><br><span class="mute">${esc(w.by || "")} · ${dt(w.at)}</span></td><td>
        ${w.cat_new ? `<span class="warnc">★ ${T("dans le catalogue a2cogs : Browse Disks sur la carte", "in the a2cogs catalog: Browse Disks on the card")}</span><br>` : w.catalog ? `<span class="mute">${T("dans le catalogue a2cogs", "in the a2cogs catalog")}</span><br>` : ""}
        ${w.found.filter(g => g.fit === "ok").slice(0, 6).map((g, j) => `${g.new ? `<span class="warnc">★ ${T("nouveau", "new")}</span> ` : ""}<span style="word-break:break-all">${esc(g.path)}</span> <button class="btn needs-user" data-wi="${i}:${j}">${T("Importer", "Import")}</button>`).join("<br>")}
        ${w.found.some(g => g.fit === "ok") || w.catalog ? "" : `<span class="mute">${w.count ? T(`${w.count} fichier(s) sur Asimov, aucun que la carte monte tel quel pour l'instant`, `${w.count} file(s) on Asimov, none the card mounts as is yet`) : T("rien pour l'instant", "nothing yet")}</span>`}
      </td><td class="nowrap">${w.new || w.cat_new ? `<button class="btn needs-user" data-ws="${i}" title="${T("Éteindre l'étoile : ce qui est là maintenant n'est plus nouveau", "Turn the star off: what is there now is no longer new")}">${T("Vu", "Seen")}</button> ` : ""}<button class="btn needs-user" data-wd="${i}">${T("Retirer", "Remove")}</button></td></tr>`).join("") + `</table></div>` : `<p class="mute">${T("Aucun souhait pour l'instant.", "No wish yet.")}</p>`}`;
  const p = dialog(T("Liste de souhaits", "Wish list"), body(), [{label: T("Fermer", "Close"), primary: true, value: null}]);
  const bind = () => {
    $("#wAdd").onclick = async () => { const t = $("#wT").value.trim(); if (!t) return; await act("wish/add", {title: t}); V = await act("wish/list", {}); repaint(); };
    $("#wT").onkeydown = e => { if (e.key === "Enter") $("#wAdd").click(); };
    $$("#dlgB [data-wd]").forEach(b => b.onclick = async () => { V = await act("wish/del", {id: V.items[+b.dataset.wd].id}); repaint(); });
    $$("#dlgB [data-ws]").forEach(b => b.onclick = async () => { V = await act("wish/seen", {id: V.items[+b.dataset.ws].id}); repaint(); });
    $$("#dlgB [data-wi]").forEach(b => b.onclick = async () => {
      const [i, j] = b.dataset.wi.split(":").map(Number), w = V.items[i], g = w.found.filter(x => x.fit === "ok")[j];
      const dest = ADEST !== null ? ADEST : (ME.home || "");
      const res = await act("import", {url: g.url, folder: dest}, T(`Téléchargement lancé : suivez-le dans l'onglet Disques.`, `Download started: follow it in the Disks tab.`));
      JOBS = [res.job].concat(JOBS); b.textContent = "✓"; b.disabled = true;
    });
  };
  const repaint = () => { $("#dlgB").innerHTML = body(); bind(); };
  bind();
  await p;
  refreshStatus();
}

/* ============================================================ DUPLICATES */
async function dupesDialog() {
  toast(T("Recherche des doublons…", "Looking for duplicates…"));
  const D = await act("dupes", {});
  const adm = can("admin");
  const all = [];
  const row = (d, checked, extra) => { all.push(d); const i = all.length - 1;
    return `<tr><td>${adm ? `<input type="checkbox" data-d="${i}" ${checked ? "checked" : ""}>` : ""}</td><td>${esc(d.name)}<br><span class="mute">${esc(d.rel)}</span></td><td class="num">${mb(d.bytes)}</td><td class="mute">${dt(d.mtime)}</td><td>${extra || ""}</td></tr>`; };
  const head = `<tr><th></th><th>${T("Disque", "Disk")}</th><th class="num">${T("Taille", "Size")}</th><th>${T("Modifié", "Changed")}</th><th></th></tr>`;
  const same = D.same.map(g => g.map((d, j) => row(d, j > 0, j ? T("copie", "copy") : `<b>${T("à garder", "keep")}</b>`)).join("")).join(`<tr><td colspan="5"><hr></td></tr>`);
  const name = D.name.map(g => g.map((d, j) => row(d, false, j ? "" : T("le plus récent", "newest"))).join("")).join(`<tr><td colspan="5"><hr></td></tr>`);
  const onl = D.online.map(d => row(d, false, [d.a2cogs ? T("catalogue a2cogs", "a2cogs catalog") : "", d.asimov ? `<span class="mute" title="${esc(d.asimov)}">Asimov</span>` : ""].filter(Boolean).join(" · "))).join("");
  const sec = (t, help, rows) => `<fieldset><legend>${t}</legend>${help}${rows ? `<div class="picklist"><table class="list">${head}${rows}</table></div>` : `<p class="mute">${T("Rien ici.", "Nothing here.")}</p>`}</fieldset>`;
  const r = dialog(T("Doublons", "Duplicates"), `
    <p>${T(`${D.disks} disques examinés. Catalogue a2cogs : ${D.catalog ? D.catalog + " titres" : "pas joint"} · Asimov : ${D.asimov ? D.asimov + " noms" : "liste pas encore faite (onglet Archives)"}.`,
           `${D.disks} disks checked. a2cogs catalog: ${D.catalog ? D.catalog + " titles" : "not reached"} · Asimov: ${D.asimov ? D.asimov + " names" : "list not built yet (Archives tab)"}.`)}</p>
    ${sec(T(`Copies identiques (${D.same.length})`, `Identical copies (${D.same.length})`),
          `<p class="mute">${T("Mêmes octets, quel que soit le nom. Les copies en trop sont cochées ; la plus ancienne est gardée.", "Same bytes, whatever the name. The extra copies are ticked; the oldest is kept.")}</p>`, same)}
    ${sec(T(`Même jeu, contenu différent (${D.name.length})`, `Same game, different content (${D.name.length})`),
          `<p class="mute">${T("Même nom, mais pas les mêmes octets : une sauvegarde, une autre version, un autre crack. Regardez avant de jeter : rien n'est coché.", "Same name but not the same bytes: a save, another version, another crack. Look before you throw away: nothing is ticked.")}</p>`, name)}
    ${sec(T(`Aussi en ligne (${D.online.length})`, `Also online (${D.online.length})`),
          `<p class="mute">${T("Ces noms sont dans le catalogue a2cogs (la carte peut les démarrer depuis Browse Disks sans copie ici) ou sur Asimov. Gardez votre copie si vous y sauvegardez des parties : celles du catalogue a2cogs en ligne sont en lecture seule.", "These names are in the a2cogs catalog (the card can boot them from Browse Disks without a copy here) or on Asimov. Keep your copy if you save games on it: the online a2cogs ones are read-only.")}</p>`, onl)}
    ${adm ? `<p class="mute">${T("Les disques cochés vont à la <b>corbeille</b> : récupérables tant qu'elle n'est pas vidée.", "Ticked disks go to the <b>trash</b>: recoverable until it is emptied.")}</p>` : ""}`,
    adm ? [{label: T("Fermer", "Close"), value: null}, {label: T("Mettre à la corbeille", "Move to trash"), primary: true, collect: () => $$("#dlgB input[data-d]:checked").map(c => all[+c.dataset.d].rel)}]
        : [{label: T("Fermer", "Close"), primary: true, value: null}]);
  const v = await r;
  if (!v || !v.length) return;
  if (!await confirmBox(T("Corbeille", "Trash"), T(`<p>Mettre ${v.length} disque(s) à la corbeille ?</p>`, `<p>Move ${v.length} disk(s) to the trash?</p>`), T("Corbeille", "Trash"))) return;
  let n = 0;
  for (const rel of v) { try { await act("delete", {rel}); n++; } catch (e) {} }
  toast(T(`${n} disque(s) à la corbeille.`, `${n} disk(s) moved to the trash.`));
  LIB = null; await refreshStatus(); show();
}

/* ============================================================ COMPILATION */
/* Several ProDOS games on one bootable .hdv: ProDOS 2.4 at the root (its
   Bitsy Bye menu starts by itself), one folder per game. */
const CWHY = () => ({gsos: T("GS/OS : ne démarre pas depuis un dossier", "GS/OS: will not start from a folder"),
                     nosystem: T("pas de programme .SYSTEM : ce disque se lance seul (▶ Lancer ici), pas depuis une compilation", "no .SYSTEM program: start this disk by itself (▶ Run here), not from a compilation"),
                     notprodos: T("pas un disque ProDOS", "not a ProDOS disk")});
async function compileDisk() {
  const P = await act("compile/plan", {});
  const ok = P.games.filter(g => g.ok);
  const kb = b => b >= 2048 ? (b / 2048).toFixed(1).replace(".", T(",", ".")) + T(" Mo", " MB") : Math.ceil(b / 2) + T(" Ko", " KB");
  const rows = P.games.map((g, i) => `<tr class="${g.ok ? "" : "mute"}"><td><input type="checkbox" data-g="${i}" ${g.ok ? "" : "disabled"}></td><td>${esc(g.name)}<br><span class="mute">${esc(g.folder || T("(racine)", "(top level)"))}</span></td><td class="num">${kb(g.blocks)}</td><td>${g.ok ? T("lancer ", "start ") + "<b>" + esc(g.start) + "</b>" : esc(CWHY()[g.why] || g.why)}</td></tr>`).join("");
  const noBoot = !P.boots.length;
  const dp = dialog(T("Compilation de jeux", "Games compilation"), `
    ${tip(`Choisissez des jeux ProDOS de la bibliothèque : CoED les réunit sur <b>un seul disque dur .hdv</b> (32 Mo au plus) que la carte monte d'un coup. Au démarrage, <b>ProDOS 2.4</b> ouvre son menu <b>Bitsy Bye</b> : un dossier par jeu, entrez dedans avec ${kbd("Return")} et lancez le programme <b>.SYSTEM</b> indiqué. Pour revenir au menu, quittez le jeu ou faites Ctrl-Reset. Les disques d'origine ne sont pas modifiés. Limites : les jeux GS/OS et les disques protégés ou sans fichiers (démarrage direct) ne marchent pas depuis un dossier ; la plupart des jeux ProDOS 8 oui.`,
          `Pick ProDOS games from the library: CoED gathers them on <b>one .hdv hard disk</b> (32 MB at most) that the card mounts in one go. At start-up, <b>ProDOS 2.4</b> opens its <b>Bitsy Bye</b> menu: one folder per game, step in with ${kbd("Return")} and start the <b>.SYSTEM</b> program shown. To get back to the menu, quit the game or press Ctrl-Reset. The original disks are left untouched. Limits: GS/OS games and copy-protected or file-less (self-booting) disks do not work from a folder; most ProDOS 8 games do.`)}
    ${noBoot ? `<p class="warnc">${T("Il faut d'abord un disque <b>ProDOS 2.4</b> dans la bibliothèque : c'est lui qui fournit le démarrage et le menu. On le trouve sur Asimov (dossier images/masters/prodos).", "First you need a <b>ProDOS 2.4</b> disk in the library: it provides the start-up and the menu. Asimov has it (folder images/masters/prodos).")}</p>
      <p><button class="btn" id="kAsi">${T("Chercher ProDOS 2.4 dans Asimov", "Find ProDOS 2.4 in Asimov")}</button></p>` : `
    <div class="form">
      <label>${T("Démarrage", "Start-up")}</label><select id="kBoot">${P.boots.map(b => `<option value="${esc(b.rel)}">ProDOS ${esc(b.version)} · ${esc(b.name)}</option>`).join("")}</select>
      <label>${T("Nom du volume", "Volume name")}</label><input type="text" id="kVol" value="COMPIL" maxlength="15">
      <label>${T("Taille", "Size")}</label><select id="kFull"><option value="">${T("Juste ce qu'il faut", "Just what it takes")}</option><option value="1">${T("32 Mo (place pour la suite)", "32 MB (room to spare)")}</option></select>
    </div>
    <div class="bar" id="kBar" style="margin:8px 0 2px"><i style="width:0"></i></div><div id="kSum" class="mute"></div>
    <div class="picklist"><table class="list"><tr><th></th><th>${T("Disque", "Disk")}</th><th class="num">${T("Taille", "Size")}</th><th>${T("Au menu", "On the menu")}</th></tr>${rows}</table></div>
    <p class="mute">${T(`Le fichier va dans <b>${esc(P.home || "Compilations")}</b>.`, `The file goes into <b>${esc(P.home || "Compilations")}</b>.`)}</p>`}`,
    noBoot ? [{label: T("Fermer", "Close"), primary: true, value: null}] :
    [{label: T("Annuler", "Cancel"), value: null}, {label: T("Créer le disque", "Build the disk"), primary: true, collect: () => {
      const games = $$("#dlgB input[data-g]:checked").map(c => P.games[+c.dataset.g].rel);
      if (!games.length) { toast(T("Cochez au moins un jeu.", "Tick at least one game.")); return false; }
      return {games, boot: $("#kBoot").value, volume: $("#kVol").value.trim().toUpperCase(), full: $("#kFull").value};
    }}]);
  if (noBoot) {
    $("#kAsi").onclick = () => { closeDialog(null); AQ = "prodos 2.4"; AM = ""; AC = ""; AF = ""; APAGE = 0; go("asi"); };
  } else {
    const paint = () => {
      const sel = $$("#dlgB input[data-g]:checked").map(c => P.games[+c.dataset.g]);
      const need = sel.reduce((a, g) => a + g.blocks, 0) + 150;
      const pct = Math.min(100, Math.round(100 * need / P.max)), over = need > P.max || sel.length > P.slots;
      $("#kBar i").style.width = pct + "%";
      $("#kSum").innerHTML = `<span class="${over ? "warnc" : ""}">${T(`${sel.length} jeu${sel.length > 1 ? "x" : ""} · ≈ ${kb(need)} sur 32 Mo (${pct} %)`, `${sel.length} game${sel.length > 1 ? "s" : ""} · ≈ ${kb(need)} of 32 MB (${pct}%)`)}${over ? " · " + T("trop : retirez des jeux", "too much: untick some games") : ""}</span>`;
    };
    $$("#dlgB input[data-g]").forEach(c => c.onchange = paint); paint();
  }
  const r = await dp;
  if (!r) return;
  const res = await act("compile", r);
  toast(T(`Disque /${res.volume} créé : ${res.games.length} jeu(x), ${kb(res.blocks)}.`, `Disk /${res.volume} built: ${res.games.length} game(s), ${kb(res.blocks)}.`));
  LIB = null; await showLib();
}

/* ============================================================ DISK CARD */
function drawHGR(cv, buf) {
  const d = new Uint8Array(buf); cv.width = 280; cv.height = 192;
  const c = cv.getContext("2d"); const img = c.createImageData(280, 192); const o = img.data;
  const fg = getComputedStyle(document.body).getPropertyValue("--fg").trim() || "#33ff33";
  const rgb = [parseInt(fg.slice(1, 3), 16), parseInt(fg.slice(3, 5), 16), parseInt(fg.slice(5, 7), 16)];
  for (let y = 0; y < 192; y++) {
    const base = (y & 7) * 1024 + ((y >> 3) & 7) * 128 + (y >> 6) * 40;
    for (let xb = 0; xb < 40; xb++) {
      const b = d[base + xb] || 0;
      for (let k = 0; k < 7; k++) {
        const on = (b >> k) & 1, p = (y * 280 + xb * 7 + k) * 4;
        o[p] = on ? rgb[0] : 0; o[p + 1] = on ? rgb[1] : 0; o[p + 2] = on ? rgb[2] : 0; o[p + 3] = 255;
      }
    }
  }
  c.putImageData(img, 0, 0);
}
const diskPic = (rel, file) => "/api/pic/disk?rel=" + encodeURIComponent(rel) + "&file=" + encodeURIComponent(file);
const PICSRC = {disk: ["Sur le disque", "On the disk"], tr: ["Total Replay", "Total Replay"], w2gs: ["What is the 2gs?", "What is the 2gs?"], ia: ["Internet Archive", "Internet Archive"]};
const picWhat = w => ({title: T("écran titre", "title screen"), box: T("boîte", "box"), game: T("en jeu", "in the game"), screen: T("écran", "screen"), disk: ""})[w] || "";
/* "Choose a picture": everything the sources have for this name, or another one. */
async function pickPicture(c, name, done) {
  dialog(T("Choisir une image", "Choose a picture") + " · " + name, `<form class="toolbar" id="ppF"><input type="text" id="ppQ" placeholder="${T("Titre du jeu ou de l'application", "Title of the game or application")}" style="flex:1;min-width:160px"><button class="btn" type="submit">${T("Chercher", "Search")}</button></form>
    <div id="ppR" class="mosaic picks"></div><p class="mute" id="ppM"></p>`, [{label: T("Fermer", "Close"), primary: true, value: null}]);
  let turn = 0;
  const go = async q => {
    const me = ++turn, box = $("#ppR"), msg = $("#ppM");
    box.innerHTML = ""; msg.textContent = T("Recherche…", "Searching…");
    let r;
    try { r = await api("/api/pic/search", {rel: c.rel, q}); } catch (e) { if (me === turn && msg.isConnected) msg.textContent = e.message; return; }
    if (me !== turn || !box.isConnected) return;
    if (!$("#ppQ").value) $("#ppQ").value = r.q;
    box.innerHTML = r.rows.map(p => `<div class="tile" role="button" tabindex="0" data-id="${esc(p.id)}" title="${esc(p.label)}"><img loading="lazy" src="/api/pic/candidate?id=${encodeURIComponent(p.id)}" alt=""><div class="cap">${esc(p.label)}</div><div class="mute">${esc([T(...(PICSRC[p.src] || [p.src, p.src])), picWhat(p.what)].filter(Boolean).join(" · "))}</div></div>`).join("");
    msg.textContent = (r.rows.length ? T("Cliquez une image : elle devient celle du disque.", "Click a picture: it becomes the disk's.") : T("Rien sous ce nom. Essayez un titre plus court.", "Nothing under this name. Try a shorter title."))
      + (r.errors.length ? " " + T("N'a pas répondu : ", "Did not answer: ") + r.errors.join(", ") + "." : "");
    $$(".tile", box).forEach(el => {
      $("img", el).onerror = () => el.remove();
      el.onclick = async () => { try { await act("pic/choose", {rel: c.rel, id: el.dataset.id}, T("Image choisie.", "Picture chosen.")); } catch (e) { return; } done(); };
      el.onkeydown = e => { if (e.key === "Enter") el.click(); };
    });
  };
  $("#ppF").onsubmit = e => { e.preventDefault(); go($("#ppQ").value.trim()); };
  go("");
}
async function diskCard(x) {
  const c = await api("/api/card?rel=" + encodeURIComponent(x.rel));
  const main = c.shot ? "" : c.cover ? "cover" : c.pic && c.pic.src !== "disk" ? "pic" : "";
  const ro = !can("user"), mounts = x.kind !== "other";       // other: DOS 3.3, .woz... run in the emulator only
  const vers = c.versions.map(v => `<tr><td>${esc(v.when.replace(/(\d+)\.(\d+)\.(\d+)$/, "$1:$2"))}</td><td class="num">${mb(v.bytes)}</td><td class="nowrap"><button class="btn" data-vd="${esc(v.id)}">${T("Télécharger","Download")}</button> <button class="btn needs-admin" data-vr="${esc(v.id)}">${T("Restaurer","Restore")}</button></td></tr>`).join("");
  const p = dialog("◘ " + x.name, `<div class="cardgrid">
      <div class="titlebox">${main ? `${main === "cover" ? `<canvas class="big" id="cCover"></canvas>` : `<img id="cCover" src="/api/pic?rel=${encodeURIComponent(c.rel)}&t=${c.pic.at}" alt="">`}<div class="mute">${main === "cover" ? T("Jaquette du catalogue a2cogs", "Box cover from the a2cogs catalog") + (c.on_iigs ? " · " + T("aussi sur le IIGS", "on the IIGS too") : "") : `${esc(T(...(PICSRC[c.pic.src] || ["", ""])))} · ${esc(c.pic.label)}${picWhat(c.pic.what) ? " · " + picWhat(c.pic.what) : ""}`}${c.title ? ` <button class="btn" id="cSwap">${T("Écran titre", "Title screen")}</button>` : ""}</div>` : ""}<div id="cTBox" ${main ? 'class="hidden"' : ""}>${c.shot ? `<img id="cShot" src="/api/shot?rel=${encodeURIComponent(c.rel)}&t=${Date.now()}" alt="">` : c.title ? `<img id="cTitle" alt=""><div class="mute"><span id="cTFile">${T("Trouvé sur le disque : ", "Found on the disk: ")}${esc(c.title.file)}</span>${c.titles.length > 1 ? ` <span class="nowrap"><button class="btn" id="cTPrev" title="${T("Image précédente trouvée sur le disque", "Previous picture found on the disk")}">◂</button> <span id="cTN"></span> <button class="btn" id="cTNext" title="${T("Autre image trouvée sur le disque. CoED retient votre choix.", "Another picture found on the disk. CoED remembers your pick.")}">${T("Autre image", "Other picture")} ▸</button></span>` : ""}</div>` : `<div class="notitle">${canTry(x) && can("user") ? T("Pas d'écran titre.<br>▶ Lancer ici, puis 📸 Capturer l'écran.", "No title screen.<br>▶ Run here, then 📸 Capture the screen.") : T("Pas d'écran titre.<br>Ajoutez une photo de l'écran !", "No title screen.<br>Add a photo of the screen!")}</div>`}</div>
        <div class="toolbar" style="margin-top:6px"><button class="btn needs-user" id="cPick" title="${T("Voir les images trouvées sur le disque, dans Total Replay, What is the 2gs? et Internet Archive, et en choisir une", "See the pictures found on the disk, in Total Replay, What is the 2gs? and the Internet Archive, and choose one")}">🖼 ${T("Choisir une image…", "Choose a picture…")}</button><button class="btn needs-user" id="cAddShot">${T("Ajouter une photo…", "Add a photo…")}</button>${c.cover ? (c.on_iigs ? "" : `<button class="btn needs-user" id="cIIGS" title="${T("Copier la jaquette dans le dossier Covers : la carte la montre comme boîte du disque dans Browse Disks", "Copy the cover into the Covers folder: the card shows it as the disk's box in Browse Disks")}">${T("Jaquette sur le IIGS", "Cover on the IIGS")}</button>`) : `<button class="btn needs-user" id="cFind" title="${T("Chercher de nouveau, partout, une image pour ce disque", "Look again, everywhere, for a picture of this disk")}">${T("Chercher", "Search again")}</button>`}${c.shot ? `<button class="btn needs-user" id="cDelShot">${T("Retirer", "Remove")}</button>` : ""}</div></div>
      <div>
        ${canTry(x) ? `<p><button class="btn runhere" id="cTry" title="${esc(runTip(x))}">▶ ${T("Lancer ici (émulateur)", "Run here (emulator)")}</button> <label class="nowrap">${T("sur", "on")} <select id="cEmu"><option value="">${T("Automatique", "Automatic")} (${EMUS[emuGuess(x)]})</option>${Object.keys(EMUS).filter(k => k !== "a2" || ME.emu).map(k => `<option value="${k}"${k === x.emu ? " selected" : ""}>${EMUS[k]}</option>`).join("")}</select></label></p>` : ""}
        <p><button class="btn" id="cFav">${c.fav ? "★ " + T("Favori", "Favorite") : "☆ " + T("Ajouter aux favoris", "Add to favorites")}</button> <button class="btn needs-user${mounts ? "" : " hidden"}" id="cNext" title="${T("Rien ne s'ouvre ici : le disque va dans « > A JOUER », la liste que la carte montre sur le vrai Apple II", "Nothing opens here: the disk goes in “> A JOUER”, the list the card shows on the real Apple II")}">${c.next ? "📲 " + T("✓ Dans la liste de l'Apple II", "✓ In the Apple II's list") : "📲 " + T("À jouer sur l'Apple II", "Play on the Apple II")}</button> ${c.favs > (c.fav ? 1 : 0) ? `<span class="mute">${T("aussi favori de ", "also a favorite of ")}${c.favs - (c.fav ? 1 : 0)}</span>` : ""}</p>
        <p>${c.volume ? `<b>/${esc(c.volume)}</b> · ` : ""}${mb(x.bytes)}${c.total ? ` · ${c.total - c.free} / ${c.total} ${T("blocs utilisés", "blocks used")}` : ""}${x.boot ? " · " + T("démarre tout seul", "boots by itself") : ""}<br>${c.plays ? `<span>${T(`Lancé ${c.plays} fois par la carte, la dernière le ${dt(c.played)}`, `Started ${c.plays} time${c.plays > 1 ? "s" : ""} by the card, last on ${dt(c.played)}`)}</span><br>` : ""}${c.src ? `<span class="mute" style="word-break:break-all">${T("Venu de ", "From ")}${esc(decodeURIComponent(c.src.replace(/^https?:\/\//, "")))}</span><br>` : ""}<span class="mute">${esc(x.folder || T("(racine)", "(top level)"))}${x.mtime ? " · " + dt(x.mtime) : ""}</span></p>
        <label for="cNote"><b>${T("Notes", "Notes")}</b> <span class="mute">${c.note_by ? T("(par ", "(by ") + esc(c.note_by) + ")" : ""}</span></label>
        <textarea id="cNote" rows="5" ${ro ? "readonly" : ""} placeholder="${T("Mot de passe du jeu, touches, où on en est…", "Game password, keys, where you got to…")}">${esc(c.note)}</textarea>
        ${ro ? "" : `<div class="toolbar"><button class="btn" id="cSave">${T("Enregistrer les notes", "Save notes")}</button><span id="cMsg" class="mute"></span></div>`}
      </div></div>
    ${infoHtml(c)}
    <fieldset class="${mounts ? "" : "hidden"}"><legend>${T("Versions", "Versions")}</legend>
      ${tip(`Avant la <b>première écriture de la journée</b> par la carte sur ce disque (une sauvegarde, un score), CoED garde une copie du disque tel qu'il était. Les ${c.keep} dernières restent. <b>Restaurer</b> remet le disque dans cet état (l'état actuel est gardé avant, au cas où). Éjectez d'abord le disque sur l'Apple II.`,
             `Before the card's <b>first write of the day</b> to this disk (a save, a high score), CoED keeps a copy of the disk as it was. The last ${c.keep} stay. <b>Restore</b> puts the disk back in that state (the current state is kept first, just in case). Eject the disk on the Apple II first.`)}
      ${vers ? `<table class="list" id="cVers"><tr><th>${T("Date","Date")}</th><th class="num">${T("Taille","Size")}</th><th></th></tr>${vers}</table>` : `<p class="mute">${T("Pas encore de version : la carte n'a pas encore écrit sur ce disque.", "No version yet: the card has not written to this disk yet.")}</p>`}
      <div class="toolbar" style="margin-top:6px"><button class="btn needs-user" id="cKeep">${T("Garder une version maintenant", "Keep a version now")}</button></div>
    </fieldset>`, (mounts ? [{label: "Catalog", value: "cat"}] : []).concat([{label:T("Fermer","Close"), primary:true, value:null}]));
  if ($("#cTry")) $("#cTry").onclick = () => closeDialog("try");
  if ($("#cEmu")) $("#cEmu").onchange = async e => { await setEmu(x, e.target.value); $("#cTry").title = runTip(x); };
  if (main) {
    if (main === "cover") fetch("/api/cover?rel=" + encodeURIComponent(c.rel)).then(r => r.arrayBuffer()).then(b => { const cv = $("#cCover"); if (cv) drawSHR(cv, b, b.byteLength >= 32768 ? 32256 : 32200); });
    if ($("#cSwap")) $("#cSwap").onclick = () => { $("#cCover").classList.toggle("hidden"); $("#cTBox").classList.toggle("hidden"); $("#cSwap").textContent = $("#cCover").classList.contains("hidden") ? (main === "cover" ? T("Jaquette", "Box cover") : T("Image trouvée", "Found picture")) : T("Écran titre", "Title screen"); };
  }
  if ($("#cFind")) $("#cFind").onclick = async () => { try { await act("pic/find", {rel: c.rel}, T("Image trouvée.", "Picture found.")); refresh(); } catch (e) {} };
  if ($("#cIIGS")) $("#cIIGS").onclick = async () => { await act("cover/iigs", {rel: c.rel}, T("Copiée dans Covers : la carte la montre comme boîte de ce disque.", "Copied to Covers: the card shows it as this disk's box.")); refresh(); };
  if (c.title && !c.shot) {
    let ti = Math.max(0, c.titles.findIndex(t => t.file === c.title.file));
    const show = save => {
      const t = c.titles[ti] || c.title;
      $("#cTitle").src = diskPic(c.rel, t.file);
      $("#cTFile").textContent = T("Trouvé sur le disque : ", "Found on the disk: ") + t.file;
      if ($("#cTN")) $("#cTN").textContent = (ti + 1) + "/" + c.titles.length;
      if (save && can("user")) act("title", {rel: c.rel, file: t.file}).catch(() => {});
    };
    show(false);
    if ($("#cTNext")) {
      $("#cTNext").onclick = () => { ti = (ti + 1) % c.titles.length; show(true); };
      $("#cTPrev").onclick = () => { ti = (ti + c.titles.length - 1) % c.titles.length; show(true); };
    }
  }
  const refresh = () => { closeDialog(null); LIB = null; loadLib().then(() => { if (TAB === "lib") { paintList(); } diskCard(libItems().find(y => y.rel === x.rel) || x); }); };
  $("#cFav").onclick = async () => { await act("fav", {rel: c.rel}); refresh(); };
  $("#cNext").onclick = async () => { await playNext(c.rel, x.name); refresh(); };
  bindInfo(c, refresh);
  if ($("#cSave")) $("#cSave").onclick = async () => { await act("note", {rel: c.rel, note: $("#cNote").value}); $("#cMsg").textContent = T("Enregistré.", "Saved."); LIB = null; };
  $("#cPick").onclick = () => pickPicture(c, x.name, refresh);
  $("#cAddShot").onclick = () => {
    const f = document.createElement("input"); f.type = "file"; f.accept = "image/*";
    f.onchange = async () => { if (!f.files[0]) return; try { await putFile("/api/upload?to=shot&rel=" + encodeURIComponent(c.rel), f.files[0], () => {}); refresh(); } catch (e) { toast(e.message || e); } };
    f.click();
  };
  if ($("#cDelShot")) $("#cDelShot").onclick = async () => { await act("shot/clear", {rel: c.rel}); refresh(); };
  $("#cKeep").onclick = async () => { await act("version/keep", {rel: c.rel}, T("Version gardée.", "Version kept.")); refresh(); };
  $$("#cVers [data-vd]").forEach(b => b.onclick = () => location.href = "/dl/version?rel=" + encodeURIComponent(c.rel) + "&id=" + encodeURIComponent(b.dataset.vd));
  $$("#cVers [data-vr]").forEach(b => b.onclick = async () => {
    closeDialog(null);
    if (!await confirmBox(T("Restaurer cette version ?", "Restore this version?"), T(`<p>Le disque <b>${esc(x.name)}</b> revient à son état du ${esc(b.dataset.vr)}. Son état actuel est gardé comme une nouvelle version.</p><p class="warnc">Éjectez-le d'abord sur l'Apple II : la carte garde des blocs en cache.</p>`,
      `<p>The disk <b>${esc(x.name)}</b> goes back to its state of ${esc(b.dataset.vr)}. Its current state is kept as a new version.</p><p class="warnc">Eject it on the Apple II first: the card keeps blocks in its cache.</p>`), T("Restaurer", "Restore"))) return diskCard(x);
    await act("version/restore", {rel: c.rel, id: b.dataset.vr}, T("Version restaurée.", "Version restored."));
    diskCard(x);
  });
  const pv = await p; if (pv === "cat") catalog(c.rel, ""); else if (pv === "try") tryDisk(x);
}

/* ============================================================ CARD */
/* Firmware: the card says its version in every request (User-Agent
   "CoGS/1.51 … id/…"); the latest one comes from a2cogs.com's documentation. */
function fwHtml() {
  const W = S.watch || {};
  const when = W.fw_checked ? dt(W.fw_checked) : "";
  const latest = `<b>${esc(W.fw_latest || "?")}</b>${W.fw_date ? ` (${esc(W.fw_date)})` : ""}`;
  const src = W.fw_from_web ? T(`vérifié sur a2cogs.com le ${when}`, `checked on a2cogs.com on ${when}`)
                            : T("d'après la documentation livrée avec CoED (a2cogs.com pas encore joint)", "from the documentation shipped with CoED (a2cogs.com not reached yet)");
  const cards = (W.cards || []).map(c => `<li>${T("Carte", "Card")} ${c.id ? "<b>" + esc(c.id) + "</b>" : esc(c.ip)} ${c.board ? `<span class="mute">(${esc(c.board)})</span>` : ""}${T(" :", ":")} firmware <b>${esc(c.fw)}</b> ${c.old
      ? `<span class="warnc">★ ${T(`la ${esc(W.fw_latest)} est sortie. Sur l'Apple II : CoGS Config > 0 About / Update > U, choisissez la version, Return.`, `${esc(W.fw_latest)} is out. On the Apple II: CoGS Config > 0 About / Update > U, pick the version, Return.`)}</span>`
      : `<span class="mute">${T("à jour", "up to date")}</span>`} <span class="mute">· ${T("vue le", "seen")} ${dt(c.seen)}</span></li>`).join("");
  return `<p><b>${T("Firmware de la carte", "Card firmware")}</b> · ${T("dernier publié", "latest published")} ${latest} <span class="mute">${src}</span>
    <button class="btn needs-admin" id="fwChk">${T("Vérifier maintenant", "Check now")}</button></p>
    ${cards ? `<ul>${cards}</ul>` : `<p class="mute">${T("Aucune carte vue pour l'instant : la version s'affichera dès que la carte aura lu un disque sur ce partage.", "No card seen yet: its version shows as soon as the card reads a disk from this share.")}</p>`}`;
}
async function watchCheck(btn) {
  btn.disabled = true; btn.textContent = T("Vérification…", "Checking…");
  try { S.watch = await act("watch/check", {}); } catch (e) {}
  paintUpdates();
  if ($("#fwBox")) { $("#fwBox").innerHTML = fwHtml(); bindFw(); }
  if ($("#locChk")) $("#locChk").outerHTML = localChkHtml();
  bindLocChk();
}
function bindFw() { if ($("#fwChk")) $("#fwChk").onclick = e => watchCheck(e.target); }
/* Catalog Local compared with a2cogs.com's catalog-all.json (every 6 hours). */
function localChkHtml() {
  const lc = (S.watch || {}).local || {};
  let t;
  if (!lc.checked) t = T("Comparaison avec a2cogs.com : pas encore faite (toutes les 6 heures).", "Compared with a2cogs.com: not done yet (every 6 hours).");
  else if (lc.error) t = T("a2cogs.com n'a pas répondu : ", "a2cogs.com did not answer: ") + esc(lc.error);
  else if (lc.stale) t = T("Synchronisé depuis la dernière comparaison : nouvelle comparaison en cours…", "Synced since the last comparison: comparing again…");
  else if (lc.uptodate) t = `✓ ${T(`À jour avec a2cogs.com : ${lc.remote_titles} titres en ligne, ${lc.local_titles} ici.`, `Up to date with a2cogs.com: ${lc.remote_titles} titles online, ${lc.local_titles} here.`)}`;
  else t = `<span class="warnc">★ ${T(`a2cogs.com a du nouveau : ${lc.new_titles} titre(s) nouveau(x), ${lc.missing_images} image(s) à télécharger${lc.dropped ? `, ${lc.dropped} retiré(s)` : ""}. Cliquez Synchroniser.`, `New on a2cogs.com: ${lc.new_titles} new title(s), ${lc.missing_images} image(s) to fetch${lc.dropped ? `, ${lc.dropped} dropped` : ""}. Click Sync.`)}</span>${lc.new_names && lc.new_names.length ? `<br><span class="mute">${lc.new_names.map(esc).join(" · ")}${lc.new_titles > lc.new_names.length ? " …" : ""}</span>` : ""}`;
  return `<p id="locChk">${t} ${lc.checked ? `<span class="mute">(${dt(lc.checked)})</span>` : ""} <button class="btn needs-admin" id="locChkB">${T("Vérifier maintenant", "Check now")}</button></p>`;
}
function bindLocChk() { if ($("#locChkB")) $("#locChkB").onclick = e => watchCheck(e.target); }
/* COED.SYSTEM: CoED on the Apple II itself (1.18). */
function a2Html(A) {
  if (!A) return T("Chargement…", "Loading…");
  const pin = !A.accounts ? `<p class="mute">${T("Pas de compte CoED pour l'instant : l'Apple II entre sans code, depuis le réseau local seulement.", "No CoED account yet: the Apple II gets in without a code, from the local network only.")}</p>`
    : `<p><b>${T("Votre code Apple II", "Your Apple II code")}</b> · ${A.pin ? T("✓ déjà fait", "✓ already set") : `<span class="warnc">${T("pas encore fait", "not set yet")}</span>`}<br>
       <input type="password" id="a2pin" inputmode="numeric" maxlength="8" placeholder="1234" style="width:8em">
       <button class="btn" id="a2pinB">${T("Enregistrer", "Save")}</button>
       ${A.pin ? `<button class="btn" id="a2pinX">${T("Supprimer", "Remove")}</button>` : ""}</p>
       <p class="mute">${T("4 à 8 chiffres. Sur l'Apple, vous tapez votre nom de compte puis ce code, une seule fois : la disquette s'en souvient. Changer le code déconnecte l'Apple.", "4 to 8 digits. On the Apple you type your account name and this code, once: the floppy remembers it. Changing the code signs the Apple out.")}</p>`;
  const where = A.in_library
    ? T(`Le disque <b>${esc(A.file)}</b> est dans votre bibliothèque : sur l'Apple II, Browse Disks, choisissez-le, Return.`, `The disk <b>${esc(A.file)}</b> is in your library: on the Apple II, Browse Disks, pick it, Return.`)
    : A.prodos_error ? `<span class="warnc">${T(`Le disque n'est pas encore prêt : CoED doit télécharger ProDOS 2.4.3 (dépôt officiel du projet ProDOS-8 sur GitHub) et n'y arrive pas (${esc(A.prodos_error)}). Il réessaie toutes les 10 minutes. Vous pouvez aussi importer ProDOS 2.4.3 depuis les Archives.`, `The disk is not ready yet: CoED has to download ProDOS 2.4.3 (the ProDOS-8 project's official GitHub repository) and cannot (${esc(A.prodos_error)}). It tries again every 10 minutes. You can also import ProDOS 2.4.3 from the Archives.`)}</span>`
    : T("Le disque arrive dans la bibliothèque d'ici quelques minutes (CoED y met ProDOS 2.4.3, téléchargé une fois depuis le dépôt officiel du projet ProDOS-8).", "The disk lands in your library within a few minutes (CoED puts ProDOS 2.4.3 on it, downloaded once from the ProDOS-8 project's official repository).");
  return `<p>${T("Un vrai programme Apple II qui parcourt CoED depuis la machine : bibliothèque de A à Z, dossiers, favoris, À JOUER, fiches de jeu, disque du jour, recherche, et Return démarre le disque choisi. Il tourne sur ][+, //e et IIGS, et tient sur une disquette de 140 Ko.", "A real Apple II program that browses CoED from the machine: library A to Z, folders, favorites, PLAY NEXT, game sheets, disk of the day, search, and Return starts the chosen disk. It runs on the ][+, the //e and the IIGS, and fits on a 140 KB floppy.")}</p>
    <p>${where}</p>
    <p><button class="btn" onclick="location.href='/dl/a2/COED.po'">${T("Télécharger la disquette COED.po (140 Ko)", "Download the COED.po floppy (140 KB)")}</button>
       <span class="mute">${T("NAS :", "NAS:")} ${esc(A.host)}</span></p>
    <p><b>${T("Sur un IIGS : CoED en Super Hi-Res, avec la souris", "On a IIGS: CoED in Super Hi-Res, with the mouse")}</b><br>
       ${T("La même bibliothèque avec les jaquettes en couleurs, un aperçu du disque choisi, des boutons et des menus à cliquer.", "The same library with the box covers in color, a preview of the chosen disk, and buttons and menus to click.")}
       ${A.gs && A.gs.in_library ? T(`Le disque <b>${esc(A.gs.file)}</b> est dans votre bibliothèque.`, `The disk <b>${esc(A.gs.file)}</b> is in your library.`) : ""}</p>
    <p><button class="btn" onclick="location.href='/dl/gs/COEDGS.po'">${T("Télécharger le disque COEDGS.po (800 Ko)", "Download the COEDGS.po disk (800 KB)")}</button></p>
    ${pin}
    ${tip(`Avec une carte 80 colonnes, l'écran passe en 80 colonnes (cadres MouseText, choix numérotés de 1 à 9). Touches : ${kbd("↑")} ${kbd("↓")} (sur un ][+ : ${kbd("←")} ${kbd("→")}) pour la barre, ${kbd("Return")} pour ouvrir, ${kbd("Esc")} pour revenir. Sur une fiche : ${kbd("D")} démarre, ${kbd("F")} favori, ${kbd("J")} À JOUER. Pour une vraie disquette, écrivez COED.po avec ADTPro ou un Floppy Emu. Toutes les pages viennent du NAS : une nouvelle version de CoED apporte de nouvelles pages sans refaire la disquette.`,
          `With an 80-column card the screen goes to 80 columns (MouseText frames, choices numbered 1 to 9). Keys: ${kbd("↑")} ${kbd("↓")} (on a ][+: ${kbd("←")} ${kbd("→")}) move the bar, ${kbd("Return")} opens, ${kbd("Esc")} goes back. On a sheet: ${kbd("S")} starts, ${kbd("F")} favorite, ${kbd("N")} PLAY NEXT. For a real floppy, write COED.po with ADTPro or a Floppy Emu. Every page comes from the NAS: a new CoED brings new pages without a new floppy.`)}`;
}
async function paintA2() {
  if (!$("#a2Box")) return;
  let A; try { A = await api("/api/a2"); } catch (e) { return; }
  $("#a2Box").innerHTML = a2Html(A);
  const save = async pin => {
    try { const r = await api("/api/a2/pin", {pin}); toast(pin ? T("Code enregistré.", "Code saved.") : T("Code supprimé.", "Code removed.")); $("#a2Box").innerHTML = a2Html(r.a2); bindA2(); }
    catch (e) { alertBox(T("Erreur", "Error"), esc(e.message)); }
  };
  function bindA2() {
    if ($("#a2pinB")) $("#a2pinB").onclick = () => save($("#a2pin").value.trim());
    if ($("#a2pinX")) $("#a2pinX").onclick = () => save("");
  }
  bindA2();
}
/* Weather, news and messages, shown on the Apple II (coed/bulletin.py, 1.25). */
let BUL = null, BPLACES = null;
function bulHtml() {
  if (!BUL) return T("Chargement…", "Loading…");
  const B = BUL, P = B.place;
  const wx = P ? `<p><b>${esc(P.name)}</b> <span class="mute">${esc(P.area)}</span> <button class="btn needs-admin" id="bNoTown">${T("Retirer", "Remove")}</button><br>
      ${B.wx_error ? `<span class="warnc">${T("Open-Meteo n'a pas répondu : ", "Open-Meteo did not answer: ")}${esc(B.wx_error)}</span>` : esc(T(B.now, B.now_en)) || T("La météo arrive…", "The weather is on its way…")}
      ${B.wx_at ? `<span class="mute">(${dt(B.wx_at)})</span>` : ""}</p>`
    : `<p class="mute">${T("Aucune ville pour l'instant : pas de météo.", "No town yet: no weather.")}</p>`;
  const found = BPLACES ? (BPLACES.length ? `<p>${BPLACES.map((r, i) => `<button class="btn" data-bp="${i}">${esc(r.name)}</button> <span class="mute">${esc(r.area)}</span>`).join("<br>")}</p>`
      : `<p class="warnc">${T("Aucune ville trouvée.", "No town found.")}</p>`) : "";
  const left = B.presets.filter(p => !B.feeds.some(f => f.url === p.url)), room = B.feeds.length < B.feeds_max;
  const feeds = B.feeds.map((f, i) => `<li><b>${esc(f.name)}</b> <span class="mute">${f.error ? "" : f.at ? T(`${f.count} titres, ${dt(f.at)}`, `${f.count} titles, ${dt(f.at)}`) : ""}</span>
      ${f.error ? `<span class="warnc">${esc(f.error)}</span>` : ""} <button class="btn needs-admin" data-bfd="${i}">${T("Retirer", "Remove")}</button></li>`).join("");
  const msgs = B.messages.map(m => `<li><span class="mute">${dt(m.at)} · ${esc(m.by || (m.from === "apple" ? "Apple II" : T("Console web", "Web console")))}</span>
      ${can("admin") || (ME.user && m.by === ME.user) ? `<button class="btn" data-bmd="${esc(m.id)}">${T("Supprimer", "Delete")}</button>` : ""}<br><span style="overflow-wrap:anywhere">${esc(m.text)}</span></li>`).join("");
  return `<p>${T("Dans COED.SYSTEM et sur le disque IIGS, le menu a une ligne <b>Météo, actus, messages</b>. Le NAS va chercher les informations et l'Apple II les affiche : rien à refaire sur la disquette.", "In COED.SYSTEM and on the IIGS disk, the menu has a <b>Weather, news, messages</b> line. The NAS fetches the information and the Apple II shows it: nothing to redo on the floppy.")}</p>
    <p><b>${T("Météo", "Weather")}</b></p>${wx}
    <div class="needs-admin"><p><input type="text" id="bTown" placeholder="${T("Ville", "Town")}" style="width:14em"> <button class="btn" id="bFind">${T("Chercher la ville", "Find the town")}</button>
      <select id="bUnit"><option value="c" ${B.unit === "c" ? "selected" : ""}>°C, km/h</option><option value="f" ${B.unit === "f" ? "selected" : ""}>°F, mph</option></select></p>${found}</div>
    <p><b>${T("Actus", "News")}</b> <span class="mute">(${B.feeds.length}/${B.feeds_max})</span></p>
    ${feeds ? `<ul>${feeds}</ul>` : `<p class="mute">${T("Aucune source pour l'instant.", "No source yet.")}</p>`}
    ${room ? `<div class="needs-admin">${left.length ? `<p>${left.map(p => `<button class="btn" data-bfa="${esc(p.url)}" data-bfn="${esc(p.name)}">+ ${esc(p.name)}</button>`).join(" ")}</p>` : ""}
      <p><input type="text" id="bUrl" placeholder="${T("Adresse d'un flux RSS (https://…)", "Address of an RSS feed (https://…)")}" style="width:22em;max-width:100%"> <button class="btn" id="bAdd">${T("Ajouter", "Add")}</button></p></div>` : ""}
    <p><b>Messages</b></p>
    <p class="needs-user"><input type="text" id="bMsg" maxlength="${B.msg_len}" placeholder="${T("Un mot à lire sur l'Apple II", "A word to read on the Apple II")}" style="width:22em;max-width:100%"> <button class="btn" id="bSay">${T("Envoyer", "Send")}</button></p>
    ${msgs ? `<ul>${msgs}</ul>` : `<p class="mute">${T("Aucun message.", "No message.")}</p>`}
    ${tip("Tant que vous n'avez rien choisi ici, CoED ne contacte personne. La météo vient d'<b>Open-Meteo.com</b> (gratuit, sans compte, données CC BY 4.0), qui reçoit les coordonnées de la ville au kilomètre près. Les actus sont les titres et résumés que les sites publient dans leur flux RSS. CoED ne demande que lorsque quelqu'un regarde, et au plus une fois par demi-heure. Les messages restent sur le NAS : tout le monde ici les voit, et on peut aussi en écrire depuis l'Apple II.",
          "Until you choose something here, CoED contacts nobody. The weather comes from <b>Open-Meteo.com</b> (free, no account, CC BY 4.0 data), which receives the town's coordinates to about a kilometer. The news are the titles and summaries that sites publish in their RSS feed. CoED only asks when somebody is looking, and at most once per half hour. Messages stay on the NAS: everyone here sees them, and you can also write one from the Apple II.")}`;
}
async function paintBul() {
  try { BUL = (await api("/api/bul", {})).bul; } catch (e) { return; }
  drawBul();
}
function drawBul() {
  if (!$("#bulBox")) return;
  $("#bulBox").innerHTML = bulHtml();
  const run = (sel, fn) => $$("#bulBox " + sel).forEach(b => b.onclick = async () => { b.disabled = true; try { await fn(b); drawBul(); } catch (e) { b.disabled = false; } });
  const save = async (name, body, ok) => { BUL = (await act(name, body, ok)).bul; };
  run("#bFind", async () => { BPLACES = (await act("bul/find", {name: $("#bTown").value.trim()})).places; });
  run("[data-bp]", async b => { const place = BPLACES[+b.dataset.bp]; await save("bul/set", {place}, T(`Météo de ${place.name} : c'est réglé.`, `Weather for ${place.name}: done.`)); BPLACES = null; });
  run("#bNoTown", () => save("bul/set", {place: null}));
  run("[data-bfa]", b => save("bul/feed/add", {url: b.dataset.bfa, name: b.dataset.bfn}));
  run("#bAdd", () => save("bul/feed/add", {url: $("#bUrl").value.trim()}));
  run("[data-bfd]", b => save("bul/feed/del", {url: BUL.feeds[+b.dataset.bfd].url}));
  run("#bSay", () => save("bul/msg/add", {text: $("#bMsg").value}, T("Message envoyé.", "Message sent.")));
  run("[data-bmd]", b => save("bul/msg/del", {id: b.dataset.bmd}));
  if ($("#bUnit")) $("#bUnit").onchange = async e => { try { await save("bul/set", {unit: e.target.value}); } catch (x) {} drawBul(); };
  [["#bTown", "#bFind"], ["#bUrl", "#bAdd"], ["#bMsg", "#bSay"]].forEach(([i, b]) => { if ($(i)) $(i).onkeydown = e => { if (e.key === "Enter") $(b).click(); }; });
}
function showCard() {
  $("#main").innerHTML = win("w-guide", T("Premier démarrage de la carte CoGS", "First start of the CoGS card"), `<div class="help" id="guide">${guideHtml()}</div>`) +
    win("w-checks", T("Vérification avec la vraie carte", "Check with the real card"), `<div class="help"><div id="checks">${T("Chargement…", "Loading…")}</div></div>`) +
    win("w-a2", T("CoED sur l'Apple II", "CoED on the Apple II"), `<div class="help" id="a2Box">${a2Html(null)}</div>`) +
    win("w-bul", T("Météo, actus et messages sur l'Apple II", "Weather, news and messages on the Apple II"), `<div class="help" id="bulBox">${T("Chargement…", "Loading…")}</div>`) +
    win("w-act", T("Activité en direct", "Live activity"), `<div class="help"><div id="act">${T("Chargement…", "Loading…")}</div>
    ${tip(`Ce que la carte demande au NAS, seconde par seconde : chaque lecture de blocs (la carte en prend 16 Ko d'un coup) et chaque écriture. <b>Réponse du NAS</b> : le temps que met le NAS à lire le disque et à envoyer les blocs. <b>Rythme de la carte</b> : l'écart habituel entre deux demandes de la carte pendant un chargement. Si le NAS répond vite mais que la carte demande lentement, le frein est plutôt du côté de son Wi-Fi (2,4 GHz, distance, murs ; un câble Ethernet aide) ou de l'Apple II lui-même. Si le NAS met plus de 2 secondes, c'est lui : souvent ses disques qui se réveillent. CoED ne voit que le côté NAS : il ne mesure pas le signal Wi-Fi de la carte.`,
          `What the card asks of the NAS, second by second: each block read (the card takes 16 KB at a time) and each write. <b>NAS answer</b>: how long the NAS takes to read the disk and send the blocks. <b>Card's pace</b>: the usual gap between two requests from the card while it loads. If the NAS answers fast but the card asks slowly, the brake is more likely its Wi-Fi (2.4 GHz, distance, walls; an Ethernet cable helps) or the Apple II itself. If the NAS takes over 2 seconds, it is the NAS: often its disks waking up. CoED only sees the NAS side: it does not measure the card's Wi-Fi signal.`)}</div>`) +
    win("w-card", T("Brancher la carte CoGS sur ce partage", "Point the CoGS card at this share"), `<div class="help">
    <div id="fwBox">${fwHtml()}</div>
    <p><b>${T("▶ En ce moment sur le IIGS", "▶ Now on the IIGS")}</b></p><p id="nowFull"></p>
    <p>${T("Adresse à donner à la carte :", "Address for the card:")} <b>${esc(S.url || "")}</b> · Bonjour : <b>${esc(S.name || "")}</b> (${esc(S.bonjour || "")})</p>
    <ol>
      <li>${T(`Allumez l'Apple II en tenant ${kbd("M")} (ou ouvrez CoGS Config), puis ${kbd("7")} <b>Image/Audio Source</b>.`, `Power on the Apple II holding ${kbd("M")} (or open CoGS Config), then ${kbd("7")} <b>Image/Audio Source</b>.`)}</li>
      <li>${T(`${kbd("S")} cherche les partages du réseau : choisissez « ${esc(S.name || "CoGS NAS")} ».`, `${kbd("S")} scans the network for shares: pick “${esc(S.name || "CoGS NAS")}”.`)}</li>
      <li>${T(`${kbd("B")} pour les disques, sons et images, ou ${kbd("T")} pour aussi le Catalogue Local. Si S ne trouve rien, tapez l'adresse ci-dessus avec ${kbd("D")} (disques), ${kbd("A")} (sons), ${kbd("P")} (images) ou ${kbd("C")} (Catalogue Local).`, `${kbd("B")} for disks, audio and pictures, or ${kbd("T")} to add Catalog Local too. If S finds nothing, type the address above with ${kbd("D")} (disks), ${kbd("A")} (audio), ${kbd("P")} (pictures) or ${kbd("C")} (Catalog Local).`)}</li>
      <li>${T(`Ensuite Browse Disks, Browse Audio ou Browse Pictures, puis ${kbd("Y")} : vos catégories. ${kbd("A")} liste tout de A à Z.`, `Then Browse Disks, Browse Audio or Browse Pictures, and ${kbd("Y")}: your categories. ${kbd("A")} lists everything A to Z.`)}</li>
    </ol>
    ${tip("La carte doit être sur le <b>même réseau local</b> que le NAS : ce partage n'est pas fait pour Internet. Vos amis à distance utilisent cette console (gestion, téléchargement), mais leur propre carte CoGS a besoin d'un partage chez eux, ou du catalogue a2cogs.com.", "The card must be on the <b>same local network</b> as the NAS: this share is not meant for the internet. Remote friends use this console (management, downloads), but their own CoGS card needs a share at their place, or the a2cogs.com catalog.")}
    <p><b>${T("Ce que CoED règle", "What CoED controls")}</b> ${T("(tout ce que fait ACIM / Image Manager) : partage marche/arrêt, écriture et cadenas (firmware 1.26+), catégories ][ et libellés (1.13+), images disque, sons et images à convertir, dossier files, Catalogue Local R/W (1.42+, filtres par machine 1.51+), journal et voyants.",
      "(everything ACIM / Image Manager does): sharing on/off, writes and the lock badge (firmware 1.26+), ][ categories and labels (1.13+), disk images, sound and pictures to convert, the files folder, Catalog Local R/W (1.42+, per-machine filters 1.51+), log and drive lights.")}</p>
    <p><b>${T("Ce qu'il ne peut pas faire", "What it cannot do")}</b>, ${T("parce que la carte se pilote depuis l'Apple II et n'a aucune interface réseau d'administration :", "because the card is driven from the Apple II and has no network admin interface:")}</p>
    <ul>
      <li>${T("choisir le Wi-Fi, l'Ethernet ou l'heure de la carte ;", "choose the card's Wi-Fi, Ethernet or clock;")}</li>
      <li>${T("monter un disque, démarrer dessus ou l'éjecter (Browse, Disk Drives) ;", "mount, boot or eject a disk (Browse, Disk Drives);")}</li>
      <li>${T(`vider le cache de blocs de la carte (touche ${kbd("w")} de sa console USB) ;`, `clear the card's block cache (key ${kbd("w")} on its USB console);`)}</li>
      <li>${T("mettre à jour le firmware ou faire un Factory Reset ;", "update the firmware or do a Factory Reset;")}</li>
      <li>${T("régler le volume, l'égaliseur ou la radio du lecteur audio.", "set the audio player's volume, equalizer or radio.")}</li>
    </ul>
    <p class="mute">ACIM ${esc(S.version || "")} (cim.py, Rob Perissi, MIT) · CoED ${esc(S.web || "")} · ${esc(S.root || "")}</p>
  </div>`);
  bindFw();
  paintNow();
  bindGuide();
  paintA2();
  paintBul();
  paintActivity(); paintChecks();
  clearInterval(ACT_T);
  ACT_T = setInterval(() => { if (TAB !== "card" || !$("#act")) return clearInterval(ACT_T); paintActivity(); }, 1500);
  clearInterval(GUIDE_T);
  GUIDE_T = setInterval(async () => {
    if (TAB !== "card" || !$("#guide")) return clearInterval(GUIDE_T);
    if (dlgResolve) return;
    try { S = await api("/api/status"); } catch (e) { return; }
    const open = $$("#guide details[open]").map(d => d.dataset.s);
    $("#guide").innerHTML = guideHtml(open); bindGuide(); paintUpdates(); paintChecks();
  }, 5000);
}

/* ============================================================ CARD CHECKS */
const CHECKS = () => ({
  seen: [T("La carte parle au NAS", "The card talks to the NAS"), T(`${kbd("7")} Image/Audio Source, ${kbd("S")}, choisir ce NAS.`, `${kbd("7")} Image/Audio Source, ${kbd("S")}, pick this NAS.`)],
  hub: [T("Catégories des disques", "Disk categories"), T(`${kbd("3")} Browse Disks, puis ${kbd("Y")} : vos dossiers marqués ][.`, `${kbd("3")} Browse Disks, then ${kbd("Y")}: your folders marked ][.`)],
  boot: [T("Lecture d'un disque", "A disk read"), T(`Dans Y, ${kbd("Return")} sur un disque : la carte démarre dessus.`, `In Y, ${kbd("Return")} on a disk: the card boots it.`)],
  write: [T("Écriture sur un disque", "A write to a disk"), T("Sauvegardez une partie, ou copiez un fichier sur un disque depuis le Finder du IIGS (le partage doit être en écriture).", "Save a game, or copy a file onto a disk from the IIGS Finder (the share must be writable).")],
  next: [T("La catégorie « > A JOUER »", "The “> A JOUER” category"), T("Ajoutez un disque à « À jouer » depuis la console, puis Browse Disks, Y, « > A JOUER » (la carte relit les catégories quand on rechoisit la source, touche 7).", "Add a disk to “Play next” from the console, then Browse Disks, Y, “> A JOUER” (the card reads the categories again when you pick the source again, key 7).")],
  audio_hub: [T("Catégories des sons", "Sound categories"), T("IIGS : CoGS Config, Browse Audio, Y.", "IIGS: CoGS Config, Browse Audio, Y.")],
  playlist: [T("Une playlist « PL … »", "A “PL …” playlist"), T("Créez une playlist dans l'onglet Sons, puis Browse Audio, Y, « PL … ».", "Make a playlist in the Sound tab, then Browse Audio, Y, “PL …”.")],
  audio: [T("Un morceau joué", "A track played"), T("Browse Audio, un morceau, Return.", "Browse Audio, a track, Return.")],
  stations: [T("Les radios de CoED", "CoED's stations"), T("Enregistrez une radio dans l'onglet Sons, puis Browse Audio, R.", "Save a station in the Sound tab, then Browse Audio, R.")],
  pictures: [T("Une image affichée", "A picture shown"), T("IIGS : Browse Pictures, Y, une image, Return.", "IIGS: Browse Pictures, Y, a picture, Return.")],
  local: [T("Le CoGS Catalog Local", "The CoGS Catalog Local"), T(`Browse Disks, ${kbd("C")} (la source C doit pointer sur ce NAS).`, `Browse Disks, ${kbd("C")} (source C must point at this NAS).`)],
  files: [T("Le dossier files", "The files folder"), T("Un programme qui lit le dossier files du partage (RetroWrite II, CoGS Web…).", "A program that reads the share's files folder (RetroWrite II, CoGS Web…).")],
  a2: [T("COED.SYSTEM sur l'Apple II", "COED.SYSTEM on the Apple II"), T("Démarrez la disquette « CoED Apple II » et parcourez la bibliothèque.", "Boot the “CoED Apple II” floppy and browse the library.")],
  gs: [T("CoED sur le IIGS, en Super Hi-Res", "CoED on the IIGS, in Super Hi-Res"), T("Sur un IIGS, démarrez le disque « CoED IIGS » et parcourez la bibliothèque à la souris.", "On a IIGS, boot the “CoED IIGS” disk and browse the library with the mouse.")],
});
async function paintChecks() {
  const el = $("#checks"); if (!el) return;
  let V; try { V = await api("/api/checks"); } catch (e) { return; }
  if (!$("#checks")) return;
  const L = CHECKS();
  el.innerHTML = `<p>${V.done === V.total ? `<b>${T("Tout a été vu au moins une fois avec la vraie carte.", "Everything has been seen at least once with the real card.")}</b>` : T(`<b>${V.done} / ${V.total}</b> fonctions déjà utilisées par une vraie carte. Elles se cochent toutes seules : il suffit de se servir de la carte.`, `<b>${V.done} / ${V.total}</b> features already used by a real card. They tick themselves: just use the card.`)}</p>
    <table class="list">${V.items.map(x => { const l = L[x.key] || [x.key, ""]; return `<tr><td class="nowrap">${x.done ? "✓" : "○"}</td><td><b>${l[0]}</b>${x.done ? ` <span class="mute">· ${T("la première fois le", "first on")} ${dt(x.first)}, ${x.n}×</span>` : `<br><span class="mute">${l[1]}</span>`}</td></tr>`; }).join("")}</table>
    ${tip("Seules les demandes d'une vraie carte comptent (elles se présentent comme « CoGS/… ») : ouvrir la console ou l'émulateur ne coche rien. Si une ligne reste vide alors que vous l'avez essayée, c'est un bug : notez l'heure, l'onglet Journal montre ce que la carte a demandé.", "Only requests from a real card count (they introduce themselves as “CoGS/…”): opening the console or the emulator ticks nothing. If a line stays empty after you tried it, that is a bug: note the time, the Log tab shows what the card asked for.")}
    <p><button class="btn needs-admin" id="chkReset">${T("Tout décocher", "Clear all")}</button></p>`;
  $("#chkReset").onclick = async () => { if (await confirmBox(T("Tout décocher ?", "Clear all?"), T("<p>Les coches repartent de zéro, pour refaire le tour après une mise à jour.</p>", "<p>The ticks start over, to go round again after an update.</p>"), T("Décocher", "Clear"))) { await act("checks/reset", {}); paintChecks(); } };
}

/* ============================================================ LIVE ACTIVITY */
let ACT_T = null;
function kbps(b) { return b >= 1048576 ? (b / 1048576).toFixed(1) + T(" Mo/s", " MB/s") : Math.round(b / 1024) + T(" Ko/s", " KB/s"); }
function msTxt(v) { return v == null ? "–" : v < 10 ? v.toFixed(1) + " ms" : Math.round(v) + " ms"; }
async function paintActivity() {
  const el = $("#act"); if (!el) return;
  let A; try { A = await api("/api/activity"); } catch (e) { return; }
  if (!$("#act")) return;
  const peak = Math.max(1, ...A.secs.map(s => s.b));
  const bars = A.secs.map(s => `<i title="${kbps(s.b)} · ${s.n}" style="display:inline-block;width:${100 / A.window}%;height:${Math.max(s.b ? 4 : 1, Math.round(46 * s.b / peak))}px;background:currentColor;opacity:${s.b ? 0.9 : 0.25};vertical-align:bottom"></i>`).join("");
  const p95 = A.ms.p95, gap = A.gap_ms;
  let verdict;
  if (!A.count) verdict = A.idle == null ? T("La carte n'a encore rien lu depuis le démarrage de CoED.", "The card has not read anything since CoED started.")
                                         : T(`La carte ne lit rien en ce moment (dernière demande il y a ${Math.round(A.idle)} s).`, `The card is not reading right now (last request ${Math.round(A.idle)} s ago).`);
  else if (A.slow_count) verdict = `<span class="warnc">${T(`Le NAS a mis plus de 2 s à répondre ${A.slow_count} fois en 10 minutes : ses disques sortaient sans doute de veille (voir « Si ça coince » ci-dessus).`, `The NAS took over 2 s to answer ${A.slow_count} time(s) in 10 minutes: its disks were probably waking up (see “If something goes wrong” above).`)}</span>`;
  else if (p95 != null && p95 < 50 && gap != null && gap > 400) verdict = T("Le NAS répond vite, mais la carte demande lentement : regardez plutôt son Wi-Fi (ou ce que fait l'Apple II entre deux lectures).", "The NAS answers fast but the card asks slowly: look at its Wi-Fi instead (or at what the Apple II does between reads).");
  else if (p95 != null && p95 < 50) verdict = T("Tout va vite côté NAS.", "All fast on the NAS side.");
  else verdict = T("Le NAS répond un peu lentement (disque occupé ?).", "The NAS answers a bit slowly (busy volume?).");
  el.innerHTML = `<div style="height:48px;display:flex;align-items:flex-end;border-bottom:1px solid currentColor;margin:4px 0">${bars}</div>
    <p class="mute" style="margin:0">${T("60 dernières secondes, octets envoyés par le NAS", "last 60 seconds, bytes sent by the NAS")}</p>
    <p><b>${T("Débit", "Throughput")}</b> ${kbps(A.rate)} · <b>${T("Demandes", "Requests")}</b> ${A.reqs.toFixed(1)}/s · <b>${T("Réponse du NAS", "NAS answer")}</b> ${msTxt(A.ms.p50)} ${T("en général", "typical")}, ${msTxt(p95)} ${T("au pire 1 fois sur 20", "worst 1 in 20")}, max ${msTxt(A.ms.max)} · <b>${T("Rythme de la carte", "Card's pace")}</b> ${msTxt(gap)} · <b>${T("Sur 60 s", "Over 60 s")}</b> ${A.reads} ${T("lecture(s)", "read(s)")}, ${A.writes} ${T("écriture(s)", "write(s)")}, ${mb(A.bytes)}</p>
    <p>${verdict}</p>
    ${A.last.length ? `<table class="list"><tr><th>${T("Il y a", "Ago")}</th><th></th><th>${T("Fichier", "File")}</th><th class="num">${T("Octets", "Bytes")}</th><th class="num">NAS</th></tr>${A.last.map(r => `<tr><td class="nowrap mute">${r.ago < 1 ? "<1" : Math.round(r.ago)} s</td><td>${r.kind === "w" ? T("écrit", "write") : T("lit", "read")}</td><td style="word-break:break-all">${esc(r.path)}</td><td class="num">${r.bytes}</td><td class="num nowrap">${msTxt(r.ms)}</td></tr>`).join("")}</table>` : ""}`;
}

/* ============================================================ FIRST START GUIDE */
/* Six steps from the box to the first game, each ticked by what CoED sees:
   the card's first request, its first disk read, its firmware. */
let GUIDE_T = null;
function guideSteps() {
  const W = S.watch || {}, cards = W.cards || [], c = cards[0], B = S.backup || {};
  const lr = S.lastread, name = esc(S.name || "CoGS NAS");
  const manual = `<a href="https://a2cogs.com/manual" target="_blank" rel="noopener">${T("le manuel CoGS", "the CoGS manual")}</a>`;
  const oa = T("Pomme", "OpenApple");
  return [
    {k: "install", done: !!c, title: T("Installer la carte", "Install the card"),
     body: T(`Apple II <b>éteint et débranché</b>, tenez la carte par les bords. <b>Slot 7</b> conseillé (tout slot de 1 à 7 marche ; en slot 3 la carte n'offre que 4 lecteurs au lieu de 8 ; avec une carte HDMI A2FPGA, prenez le slot 5). <b class="warnc">Sens : la prise Ethernet et la grande flèche imprimée vers le clavier.</b> La carte entre dans les deux sens, et montée à l'envers elle est abîmée dès la mise sous tension. Enfoncez bien droit, refermez, rebranchez. Détails : ${manual}, chapitre 3.`,
             `Apple II <b>off and unplugged</b>, hold the card by its edges. <b>Slot 7</b> is the usual choice (any slot 1 to 7 works; in slot 3 the card offers 4 drives instead of 8; with an A2FPGA HDMI card, use slot 5). <b class="warnc">Orientation: the Ethernet jack and the big printed arrow toward the keyboard.</b> The card fits either way, and powered up backwards it is damaged at once. Press straight down, close the lid, plug back in. Details: ${manual}, chapter 3.`)},
    {k: "slot", done: !!c, title: T("Régler le slot (IIGS)", "Set the slot (IIGS)"),
     body: T(`Sur un IIGS seulement (rien à faire sur un //e ou un ][+) : ${kbd("Ctrl")}-${kbd(oa)}-${kbd("Esc")}, <b>Control Panel</b>, <b>Slots</b>. Mettez le slot de la carte sur <b>Your Card</b> (sinon la carte reste invisible), et <b>Startup Slot</b> sur le même numéro pour démarrer dessus. ${kbd("Return")}, ${kbd("Esc")} jusqu'au menu, puis redémarrez avec ${kbd("Ctrl")}-${kbd(oa)}-${kbd("Reset")}.`,
             `On a IIGS only (nothing to do on a //e or ][+): ${kbd("Ctrl")}-${kbd(oa)}-${kbd("Esc")}, <b>Control Panel</b>, <b>Slots</b>. Set the card's slot to <b>Your Card</b> (otherwise the card stays invisible), and <b>Startup Slot</b> to the same number to boot from it. ${kbd("Return")}, ${kbd("Esc")} back to the menu, then restart with ${kbd("Ctrl")}-${kbd(oa)}-${kbd("Reset")}.`)},
    {k: "wifi", done: !!c, title: T("Rejoindre le réseau", "Join the network"),
     body: T(`Au premier démarrage la carte affiche son menu (plus tard : tenez ${kbd("M")} ou ${kbd("C")} à l'allumage). ${kbd("1")} <b>Wi-Fi/Network</b>, ${kbd("Return")} pour chercher, le numéro de votre réseau, le mot de passe (majuscules comptées), ${kbd("Return")}. La carte affiche son adresse quand elle est connectée, et retient le réseau. Wi-Fi <b>2,4 GHz</b> seulement, en WPA2 ou WPA2/WPA3 mixte (un réseau WPA3 seul ne marche pas). Avec un câble Ethernet branché, rien à régler : la carte le préfère. Même réseau local que le NAS. ${kbd("9")} <b>Clock & Time</b>, ${kbd("O")} : décalage horaire (+1 à Paris l'hiver).`,
             `On the first start the card shows its menu (later: hold ${kbd("M")} or ${kbd("C")} at power-on). ${kbd("1")} <b>Wi-Fi/Network</b>, ${kbd("Return")} to scan, the number of your network, the password (case sensitive), ${kbd("Return")}. The card shows its address once connected, and remembers the network. <b>2.4 GHz</b> Wi-Fi only, WPA2 or WPA2/WPA3 mixed (a WPA3-only network will not join). With an Ethernet cable plugged in, nothing to set: the card prefers it. Same local network as the NAS. ${kbd("9")} <b>Clock & Time</b>, ${kbd("O")}: UTC offset (-5 in Miami in winter).`)},
    {k: "source", done: !!c, title: T("Ce NAS comme source", "This NAS as the source"),
     live: c ? T(`✓ Carte vue : ${esc(c.id || c.ip)}, firmware ${esc(c.fw || "?")}, le ${dt(c.seen)}`, `✓ Card seen: ${esc(c.id || c.ip)}, firmware ${esc(c.fw || "?")}, on ${dt(c.seen)}`)
               : (S.sharing ? T("En attente de la carte… (cette page se met à jour toute seule)", "Waiting for the card… (this page updates by itself)")
                            : `<span class="warnc">${T("Le partage est ARRÊTÉ : allumez-le en haut de la page.", "Sharing is OFF: turn it on at the top of the page.")}</span>`),
     body: T(`${kbd("7")} <b>Image/Audio Source</b>, puis ${kbd("S")} : la carte cherche les partages du réseau, choisissez « ${name} ». Puis ${kbd("T")} (disques, sons, images et Catalogue Local) ou ${kbd("B")} (sans le Catalogue Local). Si ${kbd("S")} ne trouve rien, tapez <b>${esc(S.url || "")}</b> avec ${kbd("D")}.`,
             `${kbd("7")} <b>Image/Audio Source</b>, then ${kbd("S")}: the card scans for shares, pick “${name}”. Then ${kbd("T")} (disks, audio, pictures and Catalog Local) or ${kbd("B")} (without Catalog Local). If ${kbd("S")} finds nothing, type <b>${esc(S.url || "")}</b> with ${kbd("D")}.`)},
    {k: "boot", done: !!lr || S.played > 0, title: T("Premier jeu", "First game"),
     live: lr ? T(`✓ La carte a lu « ${esc(lr.rel)} » le ${dt(lr.at)}`, `✓ The card read “${esc(lr.rel)}” on ${dt(lr.at)}`) : "",
     body: T(`${kbd("3")} <b>Browse Disks</b>, puis ${kbd("Y")} : vos dossiers (${kbd("A")} : tout de A à Z). Flèches (ou ${kbd("K")} / ${kbd("J")}), puis ${kbd("Return")} : la carte met le disque en lecteur 1 et démarre dessus. Aux démarrages suivants elle relance ce disque ; tenez ${kbd("M")} pour revenir au menu. ${S.bootable ? `Vous avez ${S.bootable} disques démarrables.` : `<span class="warnc">Aucun disque démarrable pour l'instant : importez-en un (onglet Disques, Asimov…).</span>`} Sur un IIGS de moins de 1 Mo, prenez un jeu 8 bits.`,
             `${kbd("3")} <b>Browse Disks</b>, then ${kbd("Y")}: your folders (${kbd("A")}: everything A to Z). Arrows (or ${kbd("K")} / ${kbd("J")}), then ${kbd("Return")}: the card puts the disk in drive 1 and boots it. On later starts it boots that disk again; hold ${kbd("M")} to get back to the menu. ${S.bootable ? `You have ${S.bootable} bootable disks.` : `<span class="warnc">No bootable disk yet: import one (Disks tab, Asimov…).</span>`} On a IIGS with less than 1 MB, pick an 8-bit game.`)},
    {k: "fw", done: !!c && !W.fw_old, title: T("Firmware à jour", "Firmware up to date"),
     live: c ? (W.fw_old ? `<span class="warnc">★ ${T(`${esc(c.fw)} sur la carte, ${esc(W.fw_latest)} disponible`, `${esc(c.fw)} on the card, ${esc(W.fw_latest)} available`)}</span>` : T(`✓ ${esc(c.fw)}, la dernière version connue (${esc(W.fw_latest || "?")})`, `✓ ${esc(c.fw)}, the latest known (${esc(W.fw_latest || "?")})`)) : "",
     body: T(`CoED compare la version de la carte avec la dernière publiée sur a2cogs.com. Pour mettre à jour : ${kbd("0")} <b>About / Update</b>, ${kbd("U")}, choisissez la version, ${kbd("Return")}. Restez sur la page jusqu'à ce qu'elle dise de redémarrer l'Apple II. Les réglages sont gardés. Une carte en 1.31 ou avant passe d'abord par la 1.42.`,
             `CoED compares the card's version with the latest published on a2cogs.com. To update: ${kbd("0")} <b>About / Update</b>, ${kbd("U")}, pick the version, ${kbd("Return")}. Stay on the page until it tells you to restart the Apple II. Settings are kept. A card on 1.31 or older goes through 1.42 first.`)},
    {k: "backup", done: !!B.on, title: T("Sauvegardes automatiques", "Automatic backups"),
     live: B.on ? T(`✓ Activées vers ${esc(B.dir)}`, `✓ On, into ${esc(B.dir)}`) : "",
     body: T(`Vos parties sauvegardées et vos scores vivent dans les images disque. Activez la sauvegarde : CoED copie chaque disque modifié par la carte dans un dossier que Hyper Backup peut garder. <button class="btn needs-admin" data-gb>Sauvegarde…</button>`,
             `Your saved games and high scores live in the disk images. Turn on backups: CoED copies each disk the card changes into a folder Hyper Backup can keep. <button class="btn needs-admin" data-gb>Backup…</button>`)},
  ];
}
function guideHtml(open) {
  const st = guideSteps();
  const next = st.findIndex(x => !x.done);
  const n = st.filter(x => x.done).length;
  return `<p>${n === st.length ? `<b>${T("Tout est prêt. Bon jeu !", "All set. Have fun!")}</b>` : T(`<b>${n} / ${st.length}</b> étapes faites. Les coches se mettent toutes seules quand CoED voit la carte.`, `<b>${n} / ${st.length}</b> steps done. The ticks appear by themselves when CoED sees the card.`)}</p>` +
    st.map((x, i) => `<details class="gstep${x.done ? " done" : ""}" data-s="${x.k}" ${(open ? open.includes(x.k) : i === next) ? "open" : ""}>
      <summary>${x.done ? "✓" : i + 1 + "."} <b>${x.title}</b>${x.live ? ` <span class="${x.done ? "mute" : ""}">· ${x.live}</span>` : ""}</summary><p>${x.body}</p></details>`).join("") +
    `<details class="gstep" data-s="help" ${open && open.includes("help") ? "open" : ""}><summary>? <b>${T("Si ça coince", "If something goes wrong")}</b> <span class="mute">· ${T("les pannes les plus courantes, d'après le manuel CoGS", "the most common snags, from the CoGS manual")}</span></summary>${troubleHtml()}</details>`;
}
function troubleHtml() {
  const rows = [
    [T("Rien ne se passe en tenant M", "Nothing happens when holding M"),
     T(`Avec une <b>CFFA3000</b> dans la machine, la touche ${kbd("M")} est à elle : tenez ${kbd("C")} à la place. Sur un <b>//e ou un ][+</b>, la carte ne démarre toute seule que si elle est dans le <b>slot le plus haut</b> parmi ceux qui ont un contrôleur de disque ; sinon tapez <code>PR#7</code> (le numéro de son slot). Sur un IIGS : slot sur <b>Your Card</b>.`,
       `With a <b>CFFA3000</b> in the machine, the ${kbd("M")} key is taken: hold ${kbd("C")} instead. On a <b>//e or ][+</b>, the card only boots by itself from the <b>highest slot</b> holding a disk controller; otherwise type <code>PR#7</code> (its slot number). On a IIGS: slot set to <b>Your Card</b>.`)],
    [T("Le Wi-Fi ne se connecte pas", "Wi-Fi will not join"),
     T(`La carte ne voit que le <b>2,4 GHz</b> (un réseau 5 GHz seul n'apparaît pas) et refuse le WPA3 seul : WPA2 ou WPA2/WPA3 mixte. Mot de passe : majuscules comptées. ${kbd("F")} sur la page Wi-Fi oublie le réseau pour recommencer. Un câble Ethernet branché passe avant le Wi-Fi.`,
       `The card only sees <b>2.4 GHz</b> (a 5 GHz-only network does not show up) and will not join WPA3-only: use WPA2 or WPA2/WPA3 mixed. Passwords are case sensitive. ${kbd("F")} on the Wi-Fi page forgets the network to start over. A plugged-in Ethernet cable wins over Wi-Fi.`)],
    [T("Une pause de plusieurs secondes, ou une erreur de lecture, en plein démarrage", "A pause of several seconds, or a read error, mid-boot"),
     T(`Le NAS n'a pas répondu à temps : la carte attend 8 secondes, redemande, puis signale une erreur. Et si le partage se tait une quinzaine de secondes, elle <b>vide ses lecteurs</b> (l'icône grisée sur le bureau). Sur un Synology, la cause la plus probable est la <b>mise en veille des disques</b> : DSM, Panneau de configuration, Matériel et alimentation, hibernation des disques. Désactivez-la, ou mettez un long délai. L'encadré « Activité en direct » ci-dessous montre les réponses lentes du NAS. Ensuite, remontez le disque depuis ${kbd("R")} (récents) ou ${kbd("Y")}.`,
       `The NAS did not answer in time: the card waits 8 seconds, asks again, then reports an error. And if the share stays silent for about fifteen seconds, it <b>empties its drives</b> (the dimmed icon on the desktop). On a Synology the likely cause is <b>disk hibernation</b>: DSM, Control Panel, Hardware & Power, HDD Hibernation. Turn it off or set a long delay. The “Live activity” box below shows the NAS's slow answers. Then mount the disk again from ${kbd("R")} (recent) or ${kbd("Y")}.`)],
    [T("Un jeu IIGS sur un //e ou un ][+", "A IIGS title on a //e or ][+"),
     T(`Il ne démarrera pas. Dans l'onglet Disques, le filtre <b>Pour //e et ][+</b> ne garde que les disques ProDOS 8 ; « //e enh. » veut dire ProDOS 2.0, qui demande un //e amélioré (pas de ][+).`,
       `It will not start. In the Disks tab, the <b>For //e and ][+</b> filter keeps only ProDOS 8 disks; “//e enh.” means ProDOS 2.0, which needs an enhanced //e (not a ][+).`)],
    [T("IIGS : <code>system error $0201</code> au démarrage de GS/OS", "IIGS: <code>system error $0201</code> while GS/OS starts"),
     T(`Moins de 1 Mo de mémoire : GS/OS ne tient pas. La carte va bien. Démarrez un disque 8 bits (Total Replay, par exemple) ou ajoutez une carte mémoire.`,
       `Less than 1 MB of memory: GS/OS does not fit. The card is fine. Boot an 8-bit disk (Total Replay, say) or add a memory card.`)],
    [T("Le disque est monté mais n'apparaît pas sur le bureau GS/OS", "The disk is mounted but not on the GS/OS desktop"),
     T(`C'est un disque qui n'est ni ProDOS ni HFS (un jeu 5,25" avec son propre chargeur, par exemple). Il faut <b>démarrer</b> dessus : ${kbd("Return")} sur sa ligne dans Disk Drives le met en lecteur 1, puis redémarrez.`,
       `It is neither ProDOS nor HFS (a 5.25" game with its own loader, say). <b>Boot</b> it instead: ${kbd("Return")} on its row in Disk Drives makes it drive 1, then restart.`)],
    [T("Un programme 8 bits réclame une Uthernet", "An 8-bit program asks for an Uthernet"),
     T(`ADTPro, les programmes IP65 et quelques autres cherchent la puce de l'Uthernet. La carte CoGS ne se fait pas passer pour elle, et aucun réglage n'y change rien.`,
       `ADTPro, the IP65 programs and a few others look for the Uthernet's chip. The CoGS card does not pretend to be one, and no setting changes that.`)],
    [T("Demander de l'aide", "Asking for help"),
     T(`${kbd("0")} <b>About / Update</b>, puis ${kbd("D")} : le <b>Support Snapshot</b> tient sur un écran (firmware, identifiant, réseau, erreurs). Prenez-le en photo juste après le problème et envoyez-le à info@a2cogs.com avec une phrase sur ce que vous faisiez.`,
       `${kbd("0")} <b>About / Update</b>, then ${kbd("D")}: the <b>Support Snapshot</b> fits on one screen (firmware, card ID, network, errors). Take a photo right after the problem and send it to info@a2cogs.com with a sentence on what you were doing.`)],
  ];
  return `<dl class="trouble">${rows.map(([q, a]) => `<dt><b>${q}</b></dt><dd>${a}</dd>`).join("")}</dl>`;
}
function bindGuide() { $$("#guide [data-gb]").forEach(b => b.onclick = backupDialog); }

/* ============================================================ BACKUP */
async function backupDialog() {
  let B = S.backup || {};
  const r = dialog(T("Sauvegarde automatique", "Automatic backup"), `
    ${tip(`Toutes les 10 minutes, CoED copie dans le dossier choisi chaque disque que la carte a <b>modifié</b> (sauvegarde, score), quand elle n'y a plus écrit depuis 5 minutes. Le dossier reprend les mêmes sous-dossiers et noms que la bibliothèque : des fichiers simples. Dans DSM, ajoutez ce dossier à une tâche <b>Hyper Backup</b> : elle gardera l'historique (versions, autre disque, cloud). Par défaut : <b>coed-backup</b> dans le dossier cache de CoED (sur le NAS : <code>docker/coed/cache/coed-backup</code>). Pour un autre dossier du NAS, montez-le sur <code>/backup</code> dans docker-compose.yml.`,
          `Every 10 minutes, CoED copies into the chosen folder each disk the card has <b>changed</b> (a save, a high score), once it has not written to it for 5 minutes. The folder keeps the library's subfolders and names: plain files. In DSM, add this folder to a <b>Hyper Backup</b> task: it keeps the history (versions, another drive, the cloud). Default: <b>coed-backup</b> in CoED's cache folder (on the NAS: <code>docker/coed/cache/coed-backup</code>). For another NAS folder, mount it on <code>/backup</code> in docker-compose.yml.`)}
    <div class="form">
      <label>${T("Sauvegarde", "Backup")}</label><select id="bkOn"><option value="1" ${B.on ? "selected" : ""}>${T("Activée", "On")}</option><option value="" ${B.on ? "" : "selected"}>${T("Arrêtée", "Off")}</option></select>
      <label>${T("Quoi", "What")}</label><select id="bkSc"><option value="written" ${B.scope !== "all" ? "selected" : ""}>${T("Les disques modifiés par la carte", "The disks the card changed")}</option><option value="all" ${B.scope === "all" ? "selected" : ""}>${T("Toute la bibliothèque (disques)", "The whole library (disks)")}</option></select>
      <label>${T("Dossier", "Folder")}</label><select id="bkDir">${(B.choices || []).map(d => `<option ${d === B.dir ? "selected" : ""}>${esc(d)}</option>`).join("")}</select>
    </div>
    <p class="mute" id="bkSt"></p>
    <p><b>${T("Les réglages de CoED", "CoED's own settings")}</b> : ${T("comptes, fiches, notes, favoris, fiches de jeu, playlists, radios, « À jouer », mur, catégories de la bibliothèque, écrans titres. Chaque passage de la sauvegarde en laisse une copie, <code>coed-settings.zip</code>, dans le dossier ci-dessus.", "accounts, disk cards, notes, favorites, game sheets, playlists, stations, “Play next”, wall, library categories, title screens. Every backup pass leaves a copy, <code>coed-settings.zip</code>, in the folder above.")}</p>
    <p><button class="btn needs-admin" id="bkSetDl">${T("Télécharger les réglages", "Download the settings")}</button> <button class="btn needs-admin" id="bkSetUp">${T("Restaurer des réglages…", "Restore settings…")}</button></p>
    <p class="mute">${T("Le fichier contient les mots de passe des comptes (chiffrés) : gardez-le pour vous.", "The file holds the accounts' passwords (hashed): keep it to yourself.")}</p>`,
    [{label: T("Fermer", "Close"), value: null}, {label: T("Sauvegarder maintenant", "Back up now"), value: "now"},
     {label: T("Enregistrer", "Save"), primary: true, collect: () => ({on: !!$("#bkOn").value, scope: $("#bkSc").value, dir: $("#bkDir").value})}]);
  const paint = () => {
    const el = $("#bkSt"); if (!el) return;
    const rows = (B.copied || []).slice().reverse().map(([rel, t]) => `${esc(rel)} <span class="mute">(${dt(t)})</span>`);
    el.innerHTML = (B.error ? `<span class="warnc">${esc(B.error)}</span><br>` : "") +
      (B.last ? T(`Dernier passage : ${dt(B.last)}. `, `Last pass: ${dt(B.last)}. `) : T("Pas encore de passage. ", "No pass yet. ")) +
      T(`${B.watched || 0} disque(s) modifié(s) par la carte connus.`, `${B.watched || 0} disk(s) known to be changed by the card.`) +
      (B.free ? " " + T("Libre : ", "Free: ") + mb(B.free) + "." : "") +
      (rows.length ? "<br>" + T("Dernières copies : ", "Last copies: ") + rows.join(" · ") : "");
  };
  paint();
  $("#bkSetDl").onclick = () => location.href = "/dl/settings";
  $("#bkSetUp").onclick = () => restoreSettings();
  const v = await r;
  if (!v) return;
  if (v === "now") {
    B = await act("backup/run", {}, T("Sauvegarde lancée.", "Backup started."));
    S.backup = B; return;
  }
  S.backup = await act("backup/config", v, v.on ? T("Sauvegarde activée.", "Backup on.") : T("Sauvegarde arrêtée.", "Backup off."));
  if ($("#guide")) { $("#guide").innerHTML = guideHtml(); bindGuide(); }
}

function restoreSettings() {
  const f = $("#filePick"); f.value = "";
  f.onchange = async () => {
    const file = f.files[0]; if (!file) return;
    if (!await confirmBox(T("Restaurer ces réglages ?", "Restore these settings?"), T(`<p>Les comptes, fiches, playlists, radios et catégories de « ${esc(file.name)} » remplacent ceux d'aujourd'hui. Les disques ne bougent pas. Les réglages actuels sont d'abord gardés dans <code>settings-before-restore.zip</code> (dossier de CoED). CoED redémarre ensuite : rechargez la page dans quelques secondes.</p>`, `<p>The accounts, cards, playlists, stations and categories in “${esc(file.name)}” replace today's. Disks are not touched. The current settings are kept first in <code>settings-before-restore.zip</code> (CoED's folder). CoED then restarts: reload the page in a few seconds.</p>`), T("Restaurer", "Restore"))) return;
    try {
      const r = await putFile("/api/upload?to=settings&name=settings.zip", file, () => {});
      toast(T(`${r.files} fichier(s) remis en place. CoED redémarre…`, `${r.files} file(s) put back. CoED restarts…`));
      setTimeout(() => location.reload(), 6000);
    } catch (e) { toast(T("Restauration refusée : ", "Restore refused: ") + e.message); }
  };
  f.click();
}

/* ============================================================ ACCOUNTS */
async function showUsers() {
  const list = await api("/api/users");
  const roleName = r => ({admin: "Admin", user: T("Utilisateur", "User"), guest: T("Invité", "Guest")}[r] || r);
  $("#main").innerHTML = win("w-users", T("Comptes", "Accounts"), `
    ${tip(`Tant qu'il n'y a <b>aucun compte</b>, CoED reste ouvert sans mot de passe, mais seulement depuis votre réseau local. Dès le premier compte créé, <b>tout le monde doit se connecter</b>, et CoED peut alors être ouvert à des amis à distance (voir l'onglet Aide, « Accès à distance »).<br>
      <b>Admin</b> : tout, y compris les comptes, le partage, l'écriture, les catégories, la corbeille et le Catalogue Local. <b>Utilisateur</b> : regarder, télécharger, écouter, et ajouter (envoyer des fichiers, créer une image vierge, faire un instantané), sans rien supprimer ni écraser. <b>Invité</b> : regarder, télécharger et écouter seulement.`,
          `While there is <b>no account</b>, CoED stays open with no password, but only from your local network. As soon as the first account exists, <b>everyone must log in</b>, and CoED can then be opened to remote friends (see Help, “Remote access”).<br>
      <b>Admin</b>: everything, including accounts, sharing, writes, categories, trash and Catalog Local. <b>User</b>: browse, download, play, and add (upload, create a blank disk, take a snapshot), without deleting or overwriting anything. <b>Guest</b>: browse, download and play only.`)}
    ${list.length ? "" : `<p class="warnc">${T("Aucun compte : créez d'abord le vôtre, en Admin. Vous serez ensuite invité à vous connecter.", "No account yet: create yours first, as Admin. You will then be asked to log in.")}</p>`}
    <table class="list" id="uT"><tr><th>${T("Nom","Name")}</th><th>${T("Rôle","Role")}</th><th>${T("Créé","Created")}</th><th>${T("Dernière connexion","Last login")}</th><th></th></tr>
    ${list.map((u, i) => `<tr><td>${esc(u.name)}${u.name === ME.user ? ` <span class="badge">${T("vous","you")}</span>` : ""}</td><td>${roleName(u.role)}${u.home ? ` <span class="mute">· ${esc(u.home)}</span>` : ""}</td><td class="mute">${dt(u.created)}</td><td class="mute">${dt(u.last)}</td>
      <td class="nowrap"><button class="btn" data-e="${i}">${T("Modifier","Edit")}</button><button class="btn" data-x="${i}">${T("Supprimer","Delete")}</button></td></tr>`).join("")}</table>
    <div class="toolbar" style="margin-top:8px"><button class="btn" id="uNew">${T("Nouveau compte", "New account")}</button></div>`);
  const edit = async u => {
    const v = await dialog(u ? T("Modifier ", "Edit ") + u.name : T("Nouveau compte", "New account"), `<div class="form">
      <label>${T("Nom","Name")}</label><input type="text" id="uN" value="${esc(u ? u.name : "")}" ${u ? "disabled" : ""} autocomplete="off">
      <label>${T("Mot de passe","Password")}</label><input type="password" id="uP" placeholder="${u ? T("(inchangé si vide)", "(unchanged if empty)") : T("6 caractères minimum", "6 characters minimum")}" autocomplete="new-password">
      <label>${T("Rôle","Role")}</label><select id="uR">${["admin","user","guest"].map(r => `<option value="${r}" ${(u ? u.role : (list.length ? "guest" : "admin")) === r ? "selected" : ""}>${roleName(r)}</option>`).join("")}</select>
      <label>${T("Dossier perso","Personal folder")}</label><input type="text" id="uH" value="${esc(u ? u.home || "" : "")}" placeholder="${T("ex. Amis/Carlos (vide : aucun)", "e.g. Friends/Carlos (empty: none)")}">
    </div>${tip("Un <b>dossier perso</b> est créé dans la bibliothèque s'il n'existe pas. Un compte <b>Utilisateur</b> qui en a un n'ajoute des fichiers (envoi, image vierge, instantané, import web) que dans ce dossier, et la Bibliothèque s'ouvre dessus. Pratique pour chaque ami : chacun range ses jeux et ses sauvegardes chez lui.", "A <b>personal folder</b> is created in the library if it does not exist. A <b>User</b> account that has one only adds files (upload, blank disk, snapshot, web import) inside that folder, and the Library opens on it. Handy for each friend: everyone keeps their games and saves in their own place.")}${tip("Choisissez un vrai mot de passe si CoED est ouvert sur Internet : au moins 12 caractères, pas un mot du dictionnaire. Changer le mot de passe déconnecte les sessions ouvertes de ce compte.", "Pick a real password if CoED is open to the internet: at least 12 characters, not a dictionary word. Changing the password logs out that account's open sessions.")}`,
      [{label:T("Annuler","Cancel"), value:null}, {label:T("Enregistrer","Save"), primary:true, collect: () => ({name: $("#uN").value.trim(), password: $("#uP").value, role: $("#uR").value, home: $("#uH").value.trim()})}]);
    if (!v) return;
    const first = !list.length;
    await act("users/set", v, T("Compte enregistré.", "Account saved."));
    if (first) { toast(T("Connectez-vous avec ce compte.", "Log in with this account.")); return boot(); }
    showUsers();
  };
  $("#uNew").onclick = () => edit(null);
  $$("#uT [data-e]").forEach(b => b.onclick = () => edit(list[+b.dataset.e]));
  $$("#uT [data-x]").forEach(b => b.onclick = async () => { const u = list[+b.dataset.x]; if (await confirmBox(T("Supprimer le compte ?", "Delete the account?"), `<p>${esc(u.name)}</p>`, T("Supprimer", "Delete"))) { await act("users/delete", {name: u.name}, "OK"); showUsers(); } });
}

/* ============================================================ HELP */
function showHelp() {
  $("#main").innerHTML = win("w-help", T("Aide", "Help"), `<div class="help">
    <p>${T(`<b>${esc(S.app || "CoED")}</b> est une console web pour <b>ACIM</b>, le serveur de disques de la carte <b>CoGS</b> qui tourne sur ce NAS. La carte CoGS, dans un Apple II, démarre des disques par le réseau, bloc par bloc ; ACIM lui sert vos propres disques, sons et images. CoED permet de tout gérer depuis un navigateur, dans le style de l'Apple II. Projet non officiel, compagnon de la carte CoGS.`,
      `<b>${esc(S.app || "CoED")}</b> is a web console for <b>ACIM</b>, the CoGS card's disk server running on this NAS. The CoGS card, inside an Apple II, boots disks over the network, block by block; ACIM serves it your own disks, sound and pictures. CoED lets you manage all of it from a browser, Apple II style. Unofficial companion to the CoGS card.`)}</p>
    <dl class="faq">
      <dt>${T("Les onglets", "The tabs")}</dt>
      <dd>${T("<b>Disques</b> : la bibliothèque, créer, envoyer, lire le CATALOG, sauvegarder. <b>Catégories</b> : ce que la carte montre sous Y. <b>Sons & Images</b> : musique et images pour le IIGS. <b>files/</b> : documents échangés avec l'Apple. <b>Catalogue Local</b> : la copie inscriptible d'a2cogs.com. <b>Journal</b> : ce que fait la carte, en direct. <b>Carte CoGS</b> : comment la brancher sur ce partage. <b>Comptes</b> (admin) : qui peut entrer.",
           "<b>Disks</b>: the library; create, upload, read the CATALOG, back up. <b>Categories</b>: what the card shows under Y. <b>Sound & Pictures</b>: music and pictures for the IIGS. <b>files/</b>: documents exchanged with the Apple. <b>Catalog Local</b>: the writable copy of a2cogs.com. <b>Log</b>: what the card does, live. <b>CoGS card</b>: how to point it at this share. <b>Accounts</b> (admin): who can get in.")}</dd>
      <dt>${T("Mon disque n'a pas de B", "My disk has no B")}</dt>
      <dd>${T("Le B veut dire que le volume contient un système (PRODOS ou un fichier .SYSTEM). Un disque de données ou une image vierge n'en a pas : montez-le depuis un autre disque qui démarre.", "The B means the volume holds a system (PRODOS or a .SYSTEM file). A data disk or a blank image has none: mount it after booting another disk.")}</dd>
      <dt>${T("Mon fichier .dsk n'apparaît pas", "My .dsk file does not show")}</dt>
      <dd>${T("La carte ne monte que des images en ordre ProDOS : .po, .2mg, .hdv. CoED convertit tout seul les .dsk / .do qui contiennent du ProDOS, les archives ShrinkIt et les .woz / .nib non protégés. Ce qui reste (DOS 3.3, disquettes protégées) est listé dans « Ignorés », avec la raison.", "The card mounts ProDOS-order images only: .po, .2mg, .hdv. CoED converts by itself .dsk / .do holding ProDOS, ShrinkIt archives and unprotected .woz / .nib. What is left (DOS 3.3, copy-protected floppies) is listed under “Skipped”, with the reason.")}</dd>
      <dt>${T("J'ai remplacé un disque et la carte voit l'ancien", "I replaced a disk and the card sees the old one")}</dt>
      <dd>${T(`Même nom et même taille : la carte peut garder les anciens blocs en cache. Éteignez-la un moment, ou utilisez un autre nom.`, `Same name and same size: the card may keep the old blocks cached. Power it off for a while, or use a new name.`)}</dd>
      <dt>${T("Sauvegarder avant un essai", "Back up before trying something")}</dt>
      <dd>${T("Sélectionnez le disque, <b>Instantané</b> : une copie datée apparaît à côté. Et la corbeille garde ce que vous supprimez jusqu'à ce que vous la vidiez. Pensez aussi à Hyper Backup sur le dossier du NAS.", "Select the disk, <b>Snapshot</b>: a dated copy appears beside it. The trash keeps what you delete until you empty it. Hyper Backup on the NAS folder is a good idea too.")}</dd>
      <dt>${T("Accès à distance (amis hors de chez vous)", "Remote access (friends away from home)")}</dt>
      <dd>${T(`1. Créez des comptes (onglet Comptes) : sans compte, CoED refuse tout accès venant d'Internet. 2. Le plus simple et le plus sûr : <b>Tailscale</b> sur le NAS et chez vos amis (réseau privé chiffré, rien à ouvrir sur la box). 3. Sinon, un <b>proxy inversé HTTPS</b> du NAS (DSM : Portail de connexion > Avancé > Proxy inversé) vers le port 8272, avec un certificat Let's Encrypt. N'ouvrez <b>jamais</b> le port 8271 d'ACIM sur Internet. Le détail est dans le README du projet.`,
           `1. Create accounts (Accounts tab): with no account, CoED refuses every connection from the internet. 2. Simplest and safest: <b>Tailscale</b> on the NAS and at your friends' (encrypted private network, nothing to open on the router). 3. Otherwise, an <b>HTTPS reverse proxy</b> on the NAS (DSM: Login Portal > Advanced > Reverse Proxy) to port 8272, with a Let's Encrypt certificate. <b>Never</b> open ACIM's port 8271 to the internet. Details are in the project README.`)}</dd>
      <dt>${T("Styles", "Looks")}</dt>
      <dd>${T("En haut à droite : <b>Aa</b>, <b>//e</b> ou <b>IIGS</b> (ou le logo) ouvre le choix d'apparence : <b>Moderne</b> (sobre et lisible, clair ou sombre selon l'appareil), l'écran vert de l'<b>Apple //e</b> ou le Finder du <b>IIGS</b> ; VERT / AMBRE / BLANC change le phosphore du //e ; FR / EN change la langue ; ? AIDE masque ces explications.", "Top right: <b>Aa</b>, <b>//e</b> or <b>IIGS</b> (or the logo) opens the look picker: <b>Modern</b> (plain and readable, light or dark like the device), the <b>Apple //e</b> green screen or the <b>IIGS</b> Finder; GREEN / AMBER / WHITE changes the //e phosphor; FR / EN switches language; ? TIPS hides these explanations.")}</dd>
    </dl>
  </div>`);
}

/* ------------------------------------------------------------ boot */
function splash() {
  if (sessionStorage.coedSplash || (localStorage.coedTheme || "8") !== "8") return;
  sessionStorage.coedSplash = 1;
  const s = $("#splash"); s.style.display = "block";
  const lines = ["", "            APPLE ][  +  CoGS", "", "  SLOT CHECK ... $A2 FOUND", "  ACIM IMAGE MANAGER ... OK", "  LOADING " + (ME.app || "CoED").toUpperCase() + " ...", "", "]RUN COED"];
  let i = 0; const t = setInterval(() => { s.textContent += lines[i++] + "\n"; if (i >= lines.length) { clearInterval(t); setTimeout(() => s.style.display = "none", 450); } }, 110);
  s.onclick = () => { clearInterval(t); s.style.display = "none"; };
}
let timers = false;
/* The close box of a IIGS title bar (1.12.1): closes a dialog like Esc;
   on a tab's window it goes back to the Disks window, the "desktop". */
document.addEventListener("click", e => {
  const b = e.target.closest(".title .box:not(.zoom)");
  if (!b) return;
  if (b.closest("#dlg")) { closeDialog(null); return; }
  if (b.closest(".win") && TAB !== "lib") go("lib");
});
async function boot() {
  let w;
  try { w = await (await fetch("/api/whoami")).json(); } catch (e) { w = {}; }
  ME = Object.assign({}, w);
  LANG = w.lang || (navigator.language || "en").toLowerCase().startsWith("fr") ? (w.lang || "fr") : "en";
  LANG = w.lang || LANG;
  document.documentElement.lang = LANG;
  setTheme(localStorage.coedTheme || "8"); setPhos(localStorage.coedPhos || "green"); setTips(localStorage.coedTips !== "0");
  if (w.accounts && !w.user) return showLogin();
  ME.ok = true;
  document.body.className = document.body.className.replace(/\brole-\w+/g, "") + " role-" + (ME.role || "guest");
  $("#statusbar").classList.remove("hidden");
  splash();
  renderTabs();
  await refreshStatus();
  await pollLive();
  show();
  if (location.hash === "#party") partyMode();
  if (!timers) { timers = true; setInterval(pollLive, 1500); setInterval(() => ME.ok && refreshStatus(), 6000); }
}
boot();

/* The menu bar sticks to the top and can wrap to two rows: sticky table
   headers and the folder tree sit just below it. */
(function () {
  const mb = document.getElementById("menubar");
  if (!mb || !window.ResizeObserver) return;
  new ResizeObserver(() => document.documentElement.style.setProperty("--mbh", mb.offsetHeight + "px")).observe(mb);
})();

/* Narrow screens: label every cell of the wide tables so CSS can show each
   row as a card ("Size 800 KB" ...). The library list keeps its own layout. */
function cardify(t) {
  const hdr = t.querySelector("tr");
  if (!hdr || !hdr.querySelector("th")) return;
  const labels = [...hdr.children].map(th => th.textContent.trim());
  t.classList.add("cards");
  t.querySelectorAll("tr").forEach(tr => {
    if (tr === hdr || tr.dataset.cd) return;
    tr.dataset.cd = 1;
    let first = true;
    [...tr.children].forEach((td, i) => {
      if (td.tagName !== "TD") return;
      const txt = td.textContent.trim();
      if (td.querySelector("button, input, select")) { td.classList.add("act"); return; }
      if (first && txt.length > 1) { td.classList.add("c1"); first = false; return; }
      if (labels[i] && txt && labels[i].length > 1) td.dataset.cl = labels[i];
    });
  });
}
(function () {
  const narrow = matchMedia("(max-width:900px)");
  let queued = false;
  const run = () => { queued = false; document.querySelectorAll(".win table.list:not(#list), #dlgB table.list").forEach(t => { if (t.rows.length !== +t.dataset.cdn) { t.dataset.cdn = t.rows.length; cardify(t); } }); };
  new MutationObserver(() => { if (narrow.matches && !queued) { queued = true; requestAnimationFrame(run); } })
    .observe(document.body, {childList: true, subtree: true});
  narrow.addEventListener("change", () => narrow.matches && run());
})();

/* ============================================================ 1.11: DISK OF THE DAY */
/* A bootable disk the card has never started, the same all day. */
async function paintDaily() {
  let box = $("#daily");
  if (!box) return;
  const day = new Date().toISOString().slice(0, 10);
  if (localStorage.coedDailyHide === day) { box.innerHTML = ""; return; }
  let d = null;
  try { d = (await api("/api/daily", {})).daily; } catch (e) { return; }
  box = $("#daily");
  if (!box) return;
  if (!d) { box.innerHTML = ""; return; }
  if (d.disc) return paintDiscovery(box, d, day);
  const x = (LIB && LIB.disks.find(y => y.rel === d.rel)) || {rel: d.rel, name: d.name, kind: "disk", ext: d.rel.split(".").pop().toLowerCase()};
  x.kind = "disk";
  const inf = d.info || {}, bits = [inf.year, inf.pub, LANG === "fr" ? inf.genre : inf.genre_en].filter(Boolean);
  box.innerHTML = `<button class="btn dhide" id="dHide" title="${T("Masquer jusqu'à demain", "Hide until tomorrow")}">✕</button><div class="dailyart">${picUrl(x) ? `<img src="${picUrl(x)}" alt="">` : d.cov ? `<canvas id="dCov" width="320" height="200"></canvas>` : `<span class="ico">${iconFor(x)}</span>`}</div>
    <div class="dailytxt"><div class="mute">☀ ${T("Disque du jour", "Disk of the day")} · ${d.fresh ? T("jamais lancé par la carte", "never started by the card") : T("parmi les moins joués", "among the least played")}</div>
      <b class="dname">${esc(d.name)}</b>${bits.length ? `<div class="mute">${esc(bits.join(" · "))}</div>` : ""}
      <div class="toolbar"><button class="btn" id="dOther">↻ ${T("Un autre", "Another")}</button><button class="btn" id="dCard">${T("Fiche", "Card")}</button>${canTry(x) ? `<button class="btn" id="dTry">▶ ${T("Lancer ici", "Run here")}</button>` : ""}<button class="btn needs-user" id="dNext" title="${T("Rien ne s'ouvre ici : le disque va dans « > A JOUER », la liste que la carte montre sur le vrai Apple II", "Nothing opens here: the disk goes in “> A JOUER”, the list the card shows on the real Apple II")}">📲 ${T("À jouer sur l'Apple II", "Play on the Apple II")}</button></div></div>`;
  if ($("#dCov")) fetch("/api/cover?rel=" + encodeURIComponent(d.rel)).then(r => r.arrayBuffer()).then(b => { const cv = $("#dCov"); if (cv) drawSHR(cv, b, b.byteLength >= 32768 ? 32256 : 32200); });
  $("#dCard").onclick = () => diskCard(x);
  if ($("#dTry")) $("#dTry").onclick = () => tryDisk(x);
  $("#dNext").onclick = () => playNext(x.rel, x.name);
  $("#dOther").onclick = async () => {
    if ((d.pool || 0) <= 1) { toast(T("Rien d'autre à proposer pour l'instant : construisez une liste dans l'onglet Archives pour découvrir d'autres titres.", "Nothing else to offer yet: build a list in the Archives tab to discover more titles.")); return; }
    await api("/api/daily/next", {}).catch(() => {}); paintDaily();
  };
  $("#dHide").onclick = () => { localStorage.coedDailyHide = day; box.innerHTML = ""; };
}

/* 1.14: after your own disks, "Another" offers titles to discover: the CoGS
   Catalog Local copy on the NAS, then the archives CoED listed. */
const DSRC = {local: "CoGS Catalog Local", w2gs: "What is the 2gs?", asi: "Asimov", bdx: "Brutal Deluxe"};
function paintDiscovery(box, d, day) {
  const x = d.disc, bits = [x.y, x.pub, x.m === "gs" ? "IIGS" : x.m === "8" ? "Apple II" : ""].filter(Boolean);
  const where = x.src === "local"
    ? `<div class="mute">${T(`Déjà sur la carte : <b>Browse Catalog Local</b> › ${esc(x.where)}. Rien à importer.`, `Already on the card: <b>Browse Catalog Local</b> › ${esc(x.where)}. Nothing to import.`)}</div>`
    : `<div class="mute">${esc(x.where)}${x.fit === "~" ? " · " + T("CoED le convertit à l'import", "CoED converts it on import") : ""}</div>`;
  box.innerHTML = `<button class="btn dhide" id="dHide" title="${T("Masquer jusqu'à demain", "Hide until tomorrow")}">✕</button><div class="dailyart"><span class="ico">✧</span></div>
    <div class="dailytxt"><div class="mute">☀ ${T("Disque du jour", "Disk of the day")} · ${T("à découvrir", "to discover")} · ${esc(DSRC[x.src] || x.src)} · ${d.n}/${d.pool}</div>
      <b class="dname">${esc(x.n.replace(/\.(po|2mg|hdv|dsk|do|zip)$/i, ""))}</b>${bits.length ? `<div class="mute">${esc(bits.join(" · "))}</div>` : ""}${where}
      <div class="toolbar"><button class="btn" id="dOther">↻ ${T("Un autre", "Another")}</button>${x.src !== "local" ? `<button class="btn needs-user" id="dImp">⇩ ${T("Importer", "Import")}</button>${x.page ? `<a class="btn" href="${esc(x.page)}" target="_blank" rel="noopener">${T("Sa page", "Its page")}</a>` : ""}<button class="btn needs-user" id="dWish" title="${T("Ajouter à la liste de souhaits", "Add to the wish list")}">☆</button>` : ""}</div></div>`;
  if ($("#dImp")) $("#dImp").onclick = async () => {
    const res = await act("import", {url: x.url, folder: ""}, T(`Téléchargement de ${x.n} lancé : suivez-le dans l'onglet Disques.`, `Download of ${x.n} started: follow it in the Disks tab.`));
    if (res && res.job) JOBS = [res.job].concat(JOBS);
    $("#dImp").textContent = "✓"; $("#dImp").disabled = true;
  };
  if ($("#dWish")) $("#dWish").onclick = async () => {
    await act("wish/add", {title: wishTitle(x.n), src: (x.where ? x.where + "/" : "") + x.n}, T(`« ${wishTitle(x.n)} » ajouté aux souhaits.`, `“${wishTitle(x.n)}” added to the wish list.`));
    $("#dWish").textContent = "★"; $("#dWish").disabled = true;
  };
  $("#dOther").onclick = async () => { await api("/api/daily/next", {}).catch(() => {}); paintDaily(); };
  $("#dHide").onclick = () => { localStorage.coedDailyHide = day; box.innerHTML = ""; };
}

/* ============================================================ 1.11: PLAY NEXT (from the iPhone) */
async function playNext(rel, name) {
  const r = await act("next/add", {rel});
  toast(T(`« ${name} » est dans > A JOUER (${r.next.length}/${r.max}). Sur l'Apple II : Browse Disks, ${"Y"}, > A JOUER.`,
          `“${name}” is in > A JOUER (${r.next.length}/${r.max}). On the Apple II: Browse Disks, Y, > A JOUER.`));
  paintNextCount(r.next.length);
}
function paintNextCount(n) { const b = $("#bNext"); if (b) b.innerHTML = "📲 " + T("À jouer", "Play next") + (n ? ` <b>${n}</b>` : ""); }
async function nextDialog() {
  let V = await act("next/list", {});
  let q = "";
  const pool = () => (LIB ? LIB.disks : []).filter(d => d.boot && (!q || (d.name + " " + d.folder).toLowerCase().includes(q.toLowerCase()))).slice(0, 30);
  const body = () => `
    ${tip(`La carte ne se pilote pas à distance : c'est l'Apple II qui choisit ses disques. CoED prépare donc une catégorie <b>> A JOUER</b> en tête de votre partage. Choisissez ici (depuis l'iPhone, le canapé…), puis sur l'Apple II : <b>Browse Disks</b>, ${kbd("Y")}, <b>> A JOUER</b>, ${kbd("Return")} sur le jeu. ${V.max} disques au plus, le dernier choisi en premier. La carte lit la liste des catégories une fois par session : si la ligne n'apparaît pas, rechoisissez la source (touche ${kbd("7")}) ou redémarrez.`,
          `The card cannot be driven remotely: the Apple II picks its own disks. So CoED prepares a <b>> A JOUER</b> category at the top of your share. Pick here (from the iPhone, the sofa…), then on the Apple II: <b>Browse Disks</b>, ${kbd("Y")}, <b>> A JOUER</b>, ${kbd("Return")} on the game. ${V.max} disks at most, the latest pick first. The card reads the category list once per session: if the row does not show, pick the source again (key ${kbd("7")}) or restart.`)}
    <h4>${T("Sur la liste", "On the list")} (${V.next.length}/${V.max})</h4>
    ${V.next.length ? `<div class="nextlist">` + V.next.map((n, i) => `<div class="nextrow"><span class="nnum">${i + 1}</span><span class="nname"><b>${esc(n.name)}</b><br><span class="mute">${esc(n.by || "")} · ${dt(n.at)}</span></span><button class="btn needs-user" data-nd="${i}">${T("Retirer", "Remove")}</button></div>`).join("") + `</div>` : `<p class="mute">${T("Vide pour l'instant.", "Empty for now.")}</p>`}
    <h4 class="needs-user">${T("Ajouter un jeu", "Add a game")}</h4>
    <div class="toolbar needs-user"><input type="text" id="nQ" placeholder="${T("Chercher un disque qui démarre", "Find a bootable disk")}" value="${esc(q)}" style="width:100%;max-width:340px"></div>
    <div class="nextlist needs-user" id="nPool">${poolHtml()}</div>`;
  const poolHtml = () => pool().map((d, i) => `<div class="nextrow"><span class="nname">${esc(d.name)}<br><span class="mute">${esc(d.folder || "/")}</span></span>${V.next.some(n => n.rel === d.rel) ? `<span class="mute">✓ ${T("sur la liste", "on the list")}</span>` : `<button class="btn" data-na="${esc(d.rel)}">📲 ${T("Ajouter", "Add")}</button>`}</div>`).join("") || `<p class="mute">${T("Rien ne correspond.", "Nothing matches.")}</p>`;
  const p = dialog("📲 " + T("À jouer sur l'Apple II", "Play next on the Apple II"), body(), [{label: T("Fermer", "Close"), primary: true, value: null}]);
  const bindPool = () => $$("#nPool [data-na]").forEach(b => b.onclick = async () => { V = await act("next/add", {rel: b.dataset.na}); repaint(); });
  const bind = () => {
    $$("#dlgB [data-nd]").forEach(b => b.onclick = async () => { V = await act("next/del", {rel: V.next[+b.dataset.nd].rel}); repaint(); });
    $("#nQ").oninput = e => { q = e.target.value; $("#nPool").innerHTML = poolHtml(); bindPool(); };
    bindPool();
  };
  const repaint = () => { $("#dlgB").innerHTML = body(); bind(); paintNextCount(V.next.length); };
  if (!LIB) { await loadLib(); repaint(); } else bind();
  await p;
}

/* ============================================================ 1.11: THE WEEKLY WALL */
let WALLDAYS = 7;
/* ============================================================ APPLE /// (1.21) */
/* Straight to the apple3.org disks in Archives, with no filter left over. The
   list takes about a minute to read: the first visit of an admin starts it. */
async function apple3Archive() {
  ASRC = localStorage.coedASrc = "a3"; AQ = AM = AC = AF = ""; APAGE = 0;
  go("asi");
  if (!can("admin")) return;
  try {
    const A = await api("/api/asimov?src=a3");
    if ((!A.count || A.old) && !A.job.on) { await api("/api/asimov/build", {src: "a3"}); paintAsimov(); }
  } catch (e) {}
}
/* The same CoGS card boots SOS on an Apple /// (a2cogs.com/iii/). There,
   Browse Disks > Your source shows the disks in the share's "iii" folder,
   and a blank volume named WORK in it keeps your files. This box gets the
   share ready and gathers the SOS disks found elsewhere. */
async function apple3Dialog() {
  let V;
  try { V = (await api("/api/iii", {})).iii; } catch (e) { return alertBox(T("Erreur", "Error"), esc(e.message)); }
  const ok = b => b ? "✓" : "○";
  const steps = [
    [!!V.folder, V.folder ? T(`Le dossier <b>${esc(V.folder)}</b> existe : ${V.all_iii} image(s) dedans.`, `The <b>${esc(V.folder)}</b> folder is there: ${V.all_iii} image(s) in it.`)
                          : T("Pas encore de dossier <b>iii</b> à la racine du partage.", "No <b>iii</b> folder at the top of the share yet.")],
    [!!V.work, V.work ? T(`Disque de travail <b>/WORK</b> : ${esc(V.work)}.`, `Work disk <b>/WORK</b>: ${esc(V.work)}.`)
                      : T("Pas encore de disque <b>/WORK</b> pour enregistrer vos fichiers.", "No <b>/WORK</b> disk to save your files yet.")],
    [!V.outside.length, V.outside.length ? T(`<b>${V.outside.length}</b> disque(s) SOS hors du dossier iii : la carte ne les montre pas sur l'Apple ///.`, `<b>${V.outside.length}</b> SOS disk(s) outside the iii folder: the card does not show them on the Apple ///.`)
                                         : T("Aucun disque SOS égaré hors du dossier iii.", "No SOS disk astray outside the iii folder.")]];
  const h = `<ul class="iiisteps">${steps.map(([d, t]) => `<li><b class="${d ? "okc" : "warnc"}">${ok(d)}</b> ${t}</li>`).join("")}</ul>
    ${V.outside.length ? `<p class="mute">${V.outside.slice(0, 12).map(o => esc(o.rel)).join("<br>")}${V.outside.length > 12 ? "<br>…" : ""}</p>` : ""}
    ${V.inside.length ? `<p><b>${T("Disques Apple /// dans iii", "Apple /// disks in iii")}</b> (${V.inside.length}) : <span class="mute">${V.inside.slice(0, 30).map(d => esc(d.rel.split("/").pop()) + (d.boot ? " <b>B</b>" : "")).join(" · ")}${V.inside.length > 30 ? " …" : ""}</span></p>` : ""}
    <div class="toolbar">
      <button class="btn needs-user" id="iSetup" ${V.folder && V.work ? "disabled" : ""}>${T("Préparer pour l'Apple ///", "Get ready for the Apple ///")}</button>
      <select id="iSize" class="needs-user" ${V.work ? "disabled" : ""} title="${T("Taille du disque WORK", "Size of the WORK disk")}"><option value="280">140K</option><option value="1600">800K</option><option value="10240" selected>5 ${T("Mo", "MB")} (ProFile)</option><option value="20480">10 ${T("Mo", "MB")}</option><option value="65535">32 ${T("Mo", "MB")}</option></select>
      <button class="btn needs-user" id="iGather" ${V.outside.length ? "" : "disabled"}>${T("Ranger les disques SOS dans iii", "Move the SOS disks into iii")}</button>
      <button class="btn" id="iArch">${T("Catalogue Apple ///…", "Apple /// catalog…")}</button>
    </div>
    ${tip(`<b>Sur l'Apple ///</b> (même carte CoGS que sur l'Apple II, en slot 1 à 4) : avec la ROM <b>SOSHDBoot</b> de Rob Justice, la carte démarre seule ; avec la ROM d'origine, laissez la <b>disquette de démarrage CoGS</b> dans le lecteur interne (${kbd("Solid Apple")} au démarrage pour le menu). Dans le menu CoGS : ${kbd("3")} Browse Disks, ${kbd("Y")} pour <b>Your source</b> (ce NAS), choisissez un disque, ${kbd("Return")} deux fois : SOS démarre dessus. Pour enregistrer, mettez <b>WORK</b> sur D2 avec ${kbd("2")} : vos fichiers vont dans <code>/WORK/…</code>, sur le NAS. ${kbd("9")} Clock &amp; Time donne l'heure du réseau à SOS.<br>
      CoED reconnaît un disque <b>SOS</b> à son <code>SOS.KERNEL</code> (étiquette « Apple /// » dans la liste, filtre <b>Apple ///</b>), et dit à la carte qu'un disque du dossier iii qui a <code>SOS.KERNEL</code> et <code>SOS.INTERP</code> <b>démarre</b> (B). Les .dsk Apple /// en ordre DOS deviennent des .po tout seuls, comme pour l'Apple II.`,
      `<b>On the Apple ///</b> (the same CoGS card as on the Apple II, in slot 1 to 4): with Rob Justice's <b>SOSHDBoot</b> ROM the card boots by itself; with the original ROM, keep the <b>CoGS startup floppy</b> in the internal drive (${kbd("Solid Apple")} at power-on for the menu). In the CoGS menu: ${kbd("3")} Browse Disks, ${kbd("Y")} for <b>Your source</b> (this NAS), pick a disk, ${kbd("Return")} twice: SOS boots it. To save, put <b>WORK</b> on D2 with ${kbd("2")}: your files go to <code>/WORK/…</code>, on the NAS. ${kbd("9")} Clock &amp; Time gives SOS the network time.<br>
      CoED tells a <b>SOS</b> disk by its <code>SOS.KERNEL</code> (“Apple ///” tag in the list, <b>Apple ///</b> filter), and tells the card that a disk in the iii folder with <code>SOS.KERNEL</code> and <code>SOS.INTERP</code> <b>boots</b> (B). DOS-order Apple /// .dsk files become .po by themselves, as for the Apple II.`)}`;
  const p = dialog("Apple ///", h, [{label: T("Fermer", "Close"), primary: true, value: null}]);
  $("#iSetup").onclick = async () => { const r = await act("iii/setup", {blocks: +$("#iSize").value}); toast(r.made ? T(`Prêt : ${r.made} créé.`, `Ready: ${r.made} created.`) : T("Dossier iii prêt.", "iii folder ready.")); LIB = null; $("#overlay").classList.remove("show"); if (dlgResolve) dlgResolve(null); await showLib(); apple3Dialog(); };
  $("#iGather").onclick = async () => { const r = await act("iii/gather", {}); toast(T(`${r.moved.length} disque(s) rangé(s) dans iii`, `${r.moved.length} disk(s) moved into iii`) + (r.skipped.length ? T(` · ${r.skipped.length} déjà présent(s) sous ce nom`, ` · ${r.skipped.length} already there under that name`) : "")); LIB = null; $("#overlay").classList.remove("show"); if (dlgResolve) dlgResolve(null); await showLib(); apple3Dialog(); };
  $("#iArch").onclick = () => { $("#overlay").classList.remove("show"); if (dlgResolve) dlgResolve(null); apple3Archive(); };
  await p;
}

async function wallDialog() {
  let W = (await act("wall", {days: WALLDAYS})).wall;
  const when = t => new Date(t * 1000).toLocaleString(loc(), {weekday: "short", hour: "2-digit", minute: "2-digit"});
  const body = () => `
    ${tip(`Ce que les Apple II de la maison ont fait, vu depuis le NAS. Une <b>partie</b> = la carte démarre un disque (pas relu depuis 30 minutes). Une <b>sauvegarde</b> = la carte réécrit le disque après 30 minutes de calme : une partie gardée, un score, un niveau. Chaque carte est reconnue par son numéro ; donnez-lui un nom (« IIGS salon », « //e de Carlos »).`,
          `What the Apple IIs in the house did, as seen from the NAS. A <b>play</b> = the card starts a disk (not read for 30 minutes). A <b>save</b> = the card writes the disk again after 30 quiet minutes: a saved game, a score, a level. Each card is known by its number; give it a name (“Living room IIGS”, “Carlos's //e”).`)}
    <div class="toolbar"><select id="wD">${[[7, T("Cette semaine", "This week")], [30, T("Ce mois-ci", "This month")], [120, T("4 mois", "4 months")]].map(([d, l]) => `<option value="${d}" ${d === WALLDAYS ? "selected" : ""}>${l}</option>`).join("")}</select>
      <span class="mute">${T(`${W.plays} partie(s) · ${W.saves} sauvegarde(s)`, `${W.plays} play(s) · ${W.saves} save(s)`)}</span></div>
    ${W.rows.length ? `<h4>🏆 ${T("Les jeux", "The games")}</h4><table class="list wall"><tr><th>#</th><th>${T("Jeu", "Game")}</th><th class="num">${T("Parties", "Plays")}</th><th class="num">${T("Sauv.", "Saves")}</th><th>${T("Sur", "On")}</th></tr>` +
      W.rows.map((g, i) => `<tr><td>${i < 3 ? ["🥇", "🥈", "🥉"][i] : i + 1}</td><td><b>${esc(g.name)}</b><br><span class="mute">${when(g.last)}</span></td><td class="num">${g.plays}</td><td class="num">${g.saves}</td><td>${esc(g.cards.join(", "))}</td></tr>`).join("") + `</table>` : `<p class="mute">${T("Rien sur cette période. Les parties s'afficheront ici dès que la carte démarre un disque.", "Nothing in this period. Plays show up here as soon as the card starts a disk.")}</p>`}
    ${W.who.length ? `<h4>👾 ${T("Qui a joué", "Who played")}</h4><table class="list wall"><tr><th>${T("Carte", "Card")}</th><th class="num">${T("Parties", "Plays")}</th><th class="num">${T("Sauv.", "Saves")}</th><th class="num">${T("Jeux", "Games")}</th><th></th></tr>` +
      W.who.map((w, i) => `<tr><td><b>${esc(w.name || w.card)}</b>${w.name ? `<br><span class="mute">${esc(w.card)}</span>` : ""}</td><td class="num">${w.plays}</td><td class="num">${w.saves}</td><td class="num">${w.games}</td><td><button class="btn needs-admin" data-wn="${i}">${T("Nommer", "Name")}</button></td></tr>`).join("") + `</table>` : ""}
    ${W.recent.length ? `<h4>⏱ ${T("Derniers événements", "Latest events")}</h4><div class="wallrecent">` + W.recent.map(e => `<div>${e.kind === "save" ? "💾" : "▶"} <span class="mute">${when(e.at)}</span> ${esc(e.name)}${e.card ? ` <span class="mute">· ${esc(e.card)}</span>` : ""}</div>`).join("") + `</div>` : ""}`;
  const p = dialog("🏆 " + T("Le mur de la semaine", "The weekly wall"), body(), [{label: T("Fermer", "Close"), primary: true, value: null}]);
  const bind = () => {
    $("#wD").onchange = async e => { WALLDAYS = +e.target.value; W = (await act("wall", {days: WALLDAYS})).wall; repaint(); };
    $$("#dlgB [data-wn]").forEach(b => b.onclick = async () => {
      const w = W.who[+b.dataset.wn];
      closeDialog(null);
      const n = await promptBox(T("Nommer la carte", "Name the card"), T("Nom de cette carte (vide pour effacer)", "Name for this card (empty to clear)"), w.name || "", "OK");
      if (n !== null) await act("card/name", {card: w.card, name: n, days: WALLDAYS});
      wallDialog();
    });
  };
  const repaint = () => { $("#dlgB").innerHTML = body(); bind(); };
  bind();
  await p;
}

/* ============================================================ 1.11: MUSIC FOR THE IIGS */
async function musicDialog() {
  let M = await act("music", {});
  let edit = null;                    // {id, name, tracks:[served]}
  const name = s => (M.tracks.find(t => t.served === s) || {}).name || s;
  const body = () => edit ? `
    <div class="form"><label>${T("Nom de la playlist", "Playlist name")}</label><input type="text" id="mN" value="${esc(edit.name)}" maxlength="21"></div>
    <p class="mute">${T("Touchez un morceau pour l'ajouter à la fin ; ▲ ▼ pour changer l'ordre.", "Tap a track to add it at the end; ▲ ▼ to change the order.")}</p>
    <div class="cols2"><div><h4>${T("Dans la playlist", "In the playlist")} (${edit.tracks.length})</h4><div class="nextlist">${edit.tracks.map((s, i) => `<div class="nextrow"><span class="nnum">${i + 1}</span><span class="nname">${esc(name(s))}</span><button class="btn" data-mu="${i}">▲</button><button class="btn" data-md="${i}">▼</button><button class="btn" data-mx="${i}">✕</button></div>`).join("") || `<p class="mute">${T("Vide.", "Empty.")}</p>`}</div></div>
      <div><h4>${T("Morceaux du NAS", "Tracks on the NAS")}</h4><div class="nextlist">${M.tracks.map((t, i) => `<div class="nextrow pick" data-ma="${i}"><span class="nname">${esc(t.name)}<br><span class="mute">${esc(t.folder || "/")} · ${mmss(t.secs)}</span></span><span>+</span></div>`).join("") || `<p class="mute">${T("Aucun son dans la bibliothèque.", "No sound in the library.")}</p>`}</div></div></div>` : `
    ${tip(`<b>IIGS seulement</b>, dans <b>CoGS Config</b> (le menu Pomme du Finder). Chaque playlist devient une catégorie de votre partage : Browse Audio, ${kbd("Y")}, <b>PL …</b>, puis les morceaux dans l'ordre choisi ici (sur le IIGS, marquez-les et ${kbd("Return")} les joue à la suite). Les <b>radios</b> apparaissent avec ${kbd("R")} sur le hub audio quand la source est ce NAS. Le NAS ne fait que donner la liste : c'est la carte qui écoute la radio, directement sur Internet.`,
          `<b>IIGS only</b>, in <b>CoGS Config</b> (the Apple menu in the Finder). Each playlist becomes a category of your share: Browse Audio, ${kbd("Y")}, <b>PL …</b>, then the tracks in the order chosen here (on the IIGS, mark them and ${kbd("Return")} plays them in a row). The <b>radio stations</b> show with ${kbd("R")} on the audio hub when the source is this NAS. The NAS only hands out the list: the card tunes in to the station itself, straight from the Internet.`)}
    <h4>♫ ${T("Playlists", "Playlists")}</h4>
    ${M.playlists.length ? `<div class="nextlist">` + M.playlists.map((p, i) => `<div class="nextrow"><span class="nname"><b>${esc(p.name)}</b><br><span class="mute">${p.tracks.length} ${T("morceau(x)", "track(s)")} · ${mmss(p.tracks.reduce((a, t) => a + t.secs, 0))}${p.missing ? " · " + T(`${p.missing} disparu(s)`, `${p.missing} gone`) : ""}</span></span><button class="btn needs-user" data-pe="${i}">${T("Modifier", "Edit")}</button><button class="btn needs-user" data-px="${i}">${T("Supprimer", "Delete")}</button></div>`).join("") + `</div>` : `<p class="mute">${T("Aucune playlist.", "No playlist yet.")}</p>`}
    <div class="toolbar needs-user"><button class="btn" id="mNew">+ ${T("Nouvelle playlist", "New playlist")}</button></div>
    <h4>📻 ${T("Radios", "Radio stations")}</h4>
    <p class="mute">${T("Un nom et l'adresse du flux (MP3, http ou https). Pas encore essayé sur une vraie carte : si une radio ne joue pas, essayez son adresse en http.", "A name and the stream address (MP3, http or https). Not yet tried on a real card: if a station will not play, try its http address.")}</p>
    <table class="list" id="mS"><tr><th>${T("Nom", "Name")}</th><th>${T("Adresse du flux", "Stream address")}</th><th></th></tr>
      ${M.stations.concat([{name: "", url: ""}]).map((s, i) => `<tr><td><input type="text" data-sn="${i}" value="${esc(s.name)}" maxlength="40" style="width:100%"></td><td><input type="text" data-su="${i}" value="${esc(s.url)}" placeholder="https://…" style="width:100%"></td><td>${s.url ? `<button class="btn needs-user" data-sx="${i}">✕</button>` : ""}</td></tr>`).join("")}</table>
    <div class="toolbar needs-user"><button class="btn" id="mSave">${T("Enregistrer les radios", "Save the stations")}</button><span class="mute" id="mMsg"></span></div>`;
  const p = dialog("♫ " + T("Musique pour le IIGS", "Music for the IIGS"), body(), [{label: T("Fermer", "Close"), primary: true, value: null}]);
  const stationsNow = () => $$("#mS [data-sn]").map(el => ({name: el.value.trim(), url: $(`#mS [data-su="${el.dataset.sn}"]`).value.trim()})).filter(s => s.name && s.url);
  const bind = () => {
    if (edit) {
      $("#mN").oninput = e => edit.name = e.target.value;
      $$("#dlgB [data-ma]").forEach(el => el.onclick = () => { edit.tracks.push(M.tracks[+el.dataset.ma].served); repaint(); });
      $$("#dlgB [data-mx]").forEach(b => b.onclick = () => { edit.tracks.splice(+b.dataset.mx, 1); repaint(); });
      const mv = (i, d) => { const j = i + d; if (j < 0 || j >= edit.tracks.length) return; [edit.tracks[i], edit.tracks[j]] = [edit.tracks[j], edit.tracks[i]]; repaint(); };
      $$("#dlgB [data-mu]").forEach(b => b.onclick = () => mv(+b.dataset.mu, -1));
      $$("#dlgB [data-md]").forEach(b => b.onclick = () => mv(+b.dataset.md, 1));
      return;
    }
    $("#mNew").onclick = () => { edit = {id: "", name: T("Ma playlist", "My playlist"), tracks: []}; repaint(); };
    $$("#dlgB [data-pe]").forEach(b => b.onclick = () => { const pl = M.playlists[+b.dataset.pe]; edit = {id: pl.id, name: pl.name, tracks: pl.tracks.map(t => t.served)}; repaint(); });
    $$("#dlgB [data-px]").forEach(b => b.onclick = async () => { M.playlists = (await act("playlist/del", {id: M.playlists[+b.dataset.px].id})).playlists; repaint(); });
    $$("#dlgB [data-sx]").forEach(b => b.onclick = () => { const s = stationsNow(); s.splice(+b.dataset.sx, 1); M.stations = s; repaint(); });
    $("#mSave").onclick = async () => { M.stations = (await act("stations/save", {stations: stationsNow()})).stations; repaint(); $("#mMsg").textContent = T(`${M.stations.length} radio(s) enregistrée(s).`, `${M.stations.length} station(s) saved.`); };
  };
  const btns = () => {
    const b = $("#dlgBtns"); b.innerHTML = "";
    const mk = (label, primary, fn) => { const el = document.createElement("button"); el.textContent = label; if (primary) el.className = "primary"; el.onclick = fn; b.appendChild(el); };
    if (edit) {
      mk(T("Annuler", "Cancel"), false, () => { edit = null; repaint(); });
      mk(T("Enregistrer", "Save"), true, async () => { M.playlists = (await act("playlist/save", {id: edit.id, name: edit.name, tracks: edit.tracks})).playlists; edit = null; repaint(); });
    } else mk(T("Fermer", "Close"), true, () => closeDialog(null));
  };
  const repaint = () => { $("#dlgB").innerHTML = body(); bind(); btns(); };
  bind();
  await p;
}

/* ============================================================ 1.11: RICHER DISK CARDS */
const GENRES_FR = ["Action", "Arcade", "Aventure", "Jeu de rôle", "Stratégie", "Réflexion", "Sport", "Simulation", "Course", "Tir", "Plateforme", "Flipper", "Éducatif", "Démo", "Musique", "Graphisme", "Utilitaire", "Bureautique"];
function infoHtml(c) {
  const i = c.info || {}, ro = !can("user");
  const g = k => i[k + "_guess"] ? ` <span class="mute" title="${T("Deviné d'après le nom du fichier ou Asimov : corrigez si besoin", "Guessed from the file name or Asimov: correct it if needed")}">(${T("deviné", "guessed")})</span>` : "";
  const man = c.manuals || [];
  return `<fieldset><legend>${T("Fiche du jeu", "Game sheet")}</legend>
    <div class="infogrid">
      <label><span class="nowrap">${T("Année", "Year")}${g("year")}</span><input type="text" id="iY" value="${esc(i.year || "")}" maxlength="4" ${ro ? "readonly" : ""} style="width:5em"></label>
      <label><span class="nowrap">${T("Éditeur", "Publisher")}${g("pub")}</span><input type="text" id="iP" value="${esc(i.pub || "")}" maxlength="40" ${ro ? "readonly" : ""}></label>
      <label><span class="nowrap">${T("Genre", "Genre")}${g("genre")}</span><input type="text" id="iG" list="iGl" value="${esc(i.genre || "")}" maxlength="30" ${ro ? "readonly" : ""}><datalist id="iGl">${GENRES_FR.map(x => `<option value="${esc(x)}">`).join("")}</datalist></label>
      ${ro ? "" : `<button class="btn" id="iSave">${T("Enregistrer", "Save")}</button>`}
    </div>
    ${c.w2gs ? `<p><a href="${esc(c.w2gs.page)}" target="_blank" rel="noopener">${T("Sa page sur What is the 2gs?", "Its page on What is the 2gs?")}</a>${c.w2gs.cov ? ` <button class="btn needs-user" id="iW2c" title="${T("Télécharger le scan de la boîte et en faire la photo de la fiche", "Download the box scan and make it the card's picture")}">${T("Boîte comme photo", "Box as picture")}</button>` : ""}</p>` : ""}
    <div class="manuals"><b>📖 ${T("Manuel", "Manual")}</b>
      ${c.manual_kept ? `<a class="btn" href="/api/manual?rel=${encodeURIComponent(c.rel)}" target="_blank">${T("Ouvrir (gardé sur le NAS)", "Open (kept on the NAS)")}</a> <button class="btn needs-user" id="iForget">${T("Oublier", "Forget")}</button>` : ""}
      ${man.length ? `<div class="mlist">` + man.map((m, k) => `<div><a href="${esc(m.url)}" target="_blank" rel="noopener">${esc(m.name)}</a> <span class="mute">${esc(m.folder)}${m.size ? " · " + mb(m.size) : ""}</span> <button class="btn needs-user" data-mk="${k}" title="${T("Télécharger ce manuel sur le NAS et le lier à ce disque", "Download this manual to the NAS and link it to this disk")}">${T("Garder sur le NAS", "Keep on the NAS")}</button></div>`).join("") + `</div>`
        : c.docs.n ? `<span class="mute">${T("Rien trouvé dans la documentation d'Asimov pour ce nom.", "Nothing found in Asimov's documentation for this name.")}</span>`
        : c.docs.on ? `<span class="mute">${T("CoED parcourt la documentation d'Asimov…", "CoED is walking Asimov's documentation…")}</span>`
        : `<span class="mute">${T("La liste des manuels d'Asimov n'est pas encore faite.", "The list of Asimov manuals is not built yet.")}</span> <button class="btn needs-admin" id="iDocs">${T("La construire (≈ 5 min)", "Build it (≈ 5 min)")}</button>`}
    </div>
    ${c.caps && c.caps.length ? `<div class="caps"><b>📸 ${T("Captures de l'émulateur", "Emulator captures")}</b><div class="capstrip">` + c.caps.slice().reverse().map(n => `<div class="cap1"><a href="/api/capture?name=${encodeURIComponent(n)}" target="_blank"><img src="/api/capture?name=${encodeURIComponent(n)}" alt=""></a><div><button class="btn needs-user" data-cu="${esc(n)}" title="${T("En faire la photo de la fiche", "Make it the card's picture")}">${T("Photo", "Photo")}</button><button class="btn needs-user" data-cx="${esc(n)}">✕</button></div></div>`).join("") + `</div></div>` : ""}
  </fieldset>`;
}
function bindInfo(c, refresh) {
  if ($("#iSave")) $("#iSave").onclick = async () => { await act("info/set", {rel: c.rel, info: {year: $("#iY").value, pub: $("#iP").value, genre: $("#iG").value}}, T("Fiche enregistrée.", "Sheet saved.")); refresh(); };
  if ($("#iW2c")) $("#iW2c").onclick = async () => { await act("cover/w2gs", {rel: c.rel}, T("La boîte est la photo de la fiche.", "The box is now the card's picture.")); refresh(); };
  if ($("#iForget")) $("#iForget").onclick = async () => { await act("manual/forget", {rel: c.rel}); refresh(); };
  if ($("#iDocs")) $("#iDocs").onclick = async () => { await act("manuals", {rel: c.rel, build: 1}, T("C'est parti : rouvrez la fiche dans quelques minutes.", "Started: open the card again in a few minutes.")); };
  $$("#dlgB [data-mk]").forEach(b => b.onclick = async () => { b.disabled = true; b.textContent = "…"; try { await act("manual/keep", {rel: c.rel, url: c.manuals[+b.dataset.mk].url}, T("Manuel gardé sur le NAS.", "Manual kept on the NAS.")); refresh(); } catch (e) { b.disabled = false; b.textContent = T("Garder sur le NAS", "Keep on the NAS"); } });
  $$("#dlgB [data-cu]").forEach(b => b.onclick = async () => { await act("capture/use", {rel: c.rel, name: b.dataset.cu}, T("C'est la photo de la fiche.", "It is now the card's picture.")); refresh(); });
  $$("#dlgB [data-cx]").forEach(b => b.onclick = async () => { await act("capture/del", {rel: c.rel, name: b.dataset.cx}); refresh(); });
}

/* ============================================================ 1.12: UPDATE FROM THE CONSOLE */
async function updateDialog() {
  if (!can("admin")) return;
  let U = (S.self && S.self.current) ? S.self : {};
  const why = b => ({image: T("Cette installation de CoED date d'avant la mise à jour depuis la console : faites une dernière fois la mise à jour à la main (README, section 10). Ensuite, ce bouton suffira.", "This CoED was installed before updates from the console existed: update by hand one last time (README, section 10). After that, this button is enough."),
                     rebuild: T("Cette version change aussi l'image Docker (Dockerfile) : elle s'installe à la main, en reconstruisant le projet (README, section 10).", "This version also changes the Docker image (Dockerfile): install it by hand, rebuilding the project (README, section 10)."),
                     acim: T("Cette version utilise un autre ACIM : elle s'installe à la main, en reconstruisant le projet (README, section 10).", "This version uses another ACIM: install it by hand, rebuilding the project (README, section 10).")}[b] || b);
  const body = () => {
    const j = U.job || {};
    const notes = LANG === "fr" ? U.notes_fr : U.notes_en;
    return `${tip(`Le NAS va chercher lui-même la nouvelle version de CoED sur GitHub (une requête sortante, comme la vérification quotidienne : rien n'est ouvert vers l'extérieur). Chaque fichier est vérifié (empreinte SHA-256) avant de changer quoi que ce soit, puis CoED redémarre tout seul, en quelques secondes ; vos disques, comptes et réglages ne bougent pas. Si la nouvelle version ne démarre pas, CoED revient tout seul à la précédente. Seuls les fichiers de CoED changent : une version qui modifie l'image Docker ou ACIM se fait encore à la main.`,
                `The NAS fetches the new CoED from GitHub itself (an outbound request, like the daily check: nothing is opened to the outside). Every file is checked (SHA-256 fingerprint) before anything changes, then CoED restarts by itself in a few seconds; your disks, accounts and settings stay as they are. If the new version does not start, CoED goes back to the previous one by itself. Only CoED's own files change: a version that changes the Docker image or ACIM is still installed by hand.`)}
      <p>${T("Version en service :", "Running version:")} <b>${esc(U.current || ME.version || "?")}</b> <span class="mute">(${U.from === "download" ? T("installée depuis la console", "installed from the console") : T("celle de l'image Docker", "the one in the Docker image")})</span><br>
         ${T("Dernière version sur GitHub :", "Latest version on GitHub:")} <b>${esc(U.latest || "?")}</b> <span class="mute">${U.checked ? T("vérifié le ", "checked ") + dt(U.checked) : ""}</span></p>
      ${U.error ? `<p class="warnc">${T("GitHub ne répond pas : ", "GitHub does not answer: ")}${esc(U.error)}</p>` : ""}
      ${U.rolled_back ? `<p class="warnc">${T(`La version ${esc(U.rolled_back.from)} n'a pas démarré le ${dt(U.rolled_back.at)} : CoED est revenu à la précédente.`, `Version ${esc(U.rolled_back.from)} did not start on ${dt(U.rolled_back.at)}: CoED went back to the previous one.`)}</p>` : ""}
      ${U.newer && notes ? `<p><b>${T("Ce qui change :", "What changes:")}</b> ${esc(notes)}</p>` : ""}
      ${U.newer && U.blockers && U.blockers.length ? U.blockers.map(b => `<p class="warnc">${why(b)}</p>`).join("") : ""}
      ${!U.newer && U.latest ? `<p>✓ ${T("CoED est à jour.", "CoED is up to date.")}</p>` : ""}
      ${j.on ? `<div class="bar" style="margin:6px 0"><i style="width:${j.total ? Math.round(100 * j.done / j.total) : 5}%"></i></div><p class="mute">${T(`Téléchargement et vérification : ${j.done} / ${j.total} fichiers`, `Downloading and checking: ${j.done} / ${j.total} files`)}</p>` : ""}
      ${j.error ? `<p class="warnc">${T("Mise à jour arrêtée, rien n'a changé : ", "Update stopped, nothing changed: ")}${esc(j.error)}</p>` : ""}
      ${j.ok ? `<p class="warnc">${T("Vérifiée et installée : CoED redémarre… la page se rechargera toute seule.", "Checked and installed: CoED is restarting… the page will reload by itself.")}</p>` : ""}
      <div class="toolbar">
        <button class="btn" id="uChk">${T("Vérifier maintenant", "Check now")}</button>
        ${U.newer && !(U.blockers || []).length && !j.on && !j.ok ? `<button class="btn" id="uGo"><b>${T(`Mettre à jour vers ${esc(U.latest)}`, `Update to ${esc(U.latest)}`)}</b></button>` : ""}
        ${U.previous && !j.on && !j.ok ? `<button class="btn" id="uBack">${U.previous === "image" ? T("Revenir à la version de l'image Docker", "Back to the Docker image's version") : T(`Revenir à ${esc(U.previous)}`, `Back to ${esc(U.previous)}`)}</button>` : ""}
      </div>`;
  };
  let timer = null;
  const open = () => { dialog(T("Mettre à jour CoED", "Update CoED"), body(), [{label: T("Fermer", "Close"), primary: true, value: null}]).then(() => clearTimeout(timer)); bind(); };
  const waitRestart = (from) => {
    const t0 = Date.now();
    const poll = async () => {
      try { const w = await (await fetch("/api/whoami")).json(); if (w.version && w.version !== from) { location.reload(); return; } } catch (e) {}
      if (Date.now() - t0 < 180000) setTimeout(poll, 2000); else { U.job = {error: T("CoED ne répond pas après 3 minutes : regardez le journal du conteneur.", "CoED does not answer after 3 minutes: look at the container log.")}; repaint(); }
    };
    setTimeout(poll, 4000);
  };
  const follow = async () => {
    clearTimeout(timer);
    try { U = (await api("/api/status")).self || U; } catch (e) {}
    repaint();
    if (U.job && U.job.on) timer = setTimeout(follow, 1000);
    else if (U.job && U.job.ok) waitRestart(U.current);
  };
  const bind = () => {
    $("#uChk").onclick = async () => { $("#uChk").disabled = true; U = (await act("update/check", {})).self; repaint(); };
    if ($("#uGo")) $("#uGo").onclick = async () => {
      if (!await confirmBox(T("Mettre à jour CoED ?", "Update CoED?"), T(`<p>CoED ${esc(U.latest)} va être téléchargé, vérifié, puis CoED redémarrera (≈ 10 secondes). Pendant ce temps, la carte peut perdre le partage : évitez de mettre à jour en pleine partie.</p>`, `<p>CoED ${esc(U.latest)} will be downloaded, checked, then CoED restarts (≈ 10 seconds). Meanwhile the card may lose the share: avoid updating in the middle of a game.</p>`), T("Mettre à jour", "Update"))) return open();
      open();
      try { U = (await act("update/install", {})).self; } catch (e) { return; }
      follow();
    };
    if ($("#uBack")) $("#uBack").onclick = async () => {
      if (!await confirmBox(T("Revenir en arrière ?", "Go back?"), T("<p>CoED redémarre avec la version précédente.</p>", "<p>CoED restarts with the previous version.</p>"), "OK")) return open();
      const from = U.current;
      open();
      try { U = (await act("update/rollback", {})).self; } catch (e) { return; }
      U.job = {ok: true}; repaint(); waitRestart(from);
    };
  };
  const repaint = () => { if (!$("#uChk")) return; $("#dlgB").innerHTML = body(); bind(); };
  open();
  if (!U.checked) { try { U = (await act("update/check", {})).self; repaint(); } catch (e) {} }
  if (U.job && U.job.on) follow();
}
