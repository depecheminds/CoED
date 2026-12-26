/* CoED: the 📸 button of the ▶ Run here emulator (apple2js stays untouched:
   CoED adds this script when it serves the page). A capture is the
   emulator's screen as a PNG, kept on the NAS in the disk's card. */
(function () {
  "use strict";
  var fr = (navigator.language || "").toLowerCase().indexOf("fr") === 0 ||
           document.cookie.indexOf("coedlang=fr") >= 0;
  if (document.cookie.indexOf("coedlang=en") >= 0) fr = false;
  var T = function (f, e) { return fr ? f : e; };
  /* The disk CoED put in drive 1. Read at each capture: a disk opened with
     the emulator's own file button takes it out of the address. */
  function disk() {
    try {
      var u = decodeURIComponent(location.hash.slice(1)).split("|")[0];
      var i = u.indexOf("/dl/emu/");
      return i >= 0 ? decodeURIComponent(u.slice(i + 8).split("#")[0].split("?")[0]) : null;
    } catch (e) { return null; }
  }

  function screen() {
    var best = null, area = 0;
    var all = document.getElementsByTagName("canvas");
    for (var k = 0; k < all.length; k++) {
      var a = all[k].width * all[k].height;
      if (a > area) { area = a; best = all[k]; }
    }
    return best;
  }

  var shown = null;
  function toast(msg, ok, label, act) {
    if (shown) shown.remove();
    var t = shown = document.createElement("div");
    t.textContent = msg;
    t.style.cssText = "position:fixed;right:16px;top:16px;max-width:420px;z-index:99999;padding:10px 14px;" +
      "font:15px system-ui,sans-serif;border-radius:6px;color:#000;box-shadow:0 2px 8px #0006;background:" + (ok ? "#7f7" : "#f88");
    if (label) {
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = label;
      b.style.cssText = "display:block;margin-top:8px;padding:6px 12px;font:inherit;font-weight:bold;cursor:pointer";
      b.onclick = function (e) { e.stopPropagation(); t.remove(); act(); };
      t.appendChild(b);
    }
    document.body.appendChild(t);
    setTimeout(function () { t.remove(); }, label ? 12000 : 4000);
  }

  function use(rel, name) {
    var x = new XMLHttpRequest();
    x.open("POST", "/api/capture/use");
    x.setRequestHeader("X-CoED", "1");
    x.setRequestHeader("Content-Type", "application/json");
    x.onload = function () {
      if (x.status === 200) toast(T("C'est maintenant l'image de la fiche", "It is now the card's picture"), true);
      else toast(T("Refusé", "Refused") + " (" + x.status + ")", false);
    };
    x.onerror = function () { toast(T("NAS injoignable", "NAS unreachable"), false); };
    x.send(JSON.stringify({rel: rel, name: name}));
  }

  function shoot(done) {
    var rel = disk();
    if (!rel) return toast(T("CoED ne sait pas quel disque est dans le lecteur : lancez-le avec « ▶ Lancer ici » dans CoED, puis capturez.",
                             "CoED cannot tell which disk is in the drive: start it with “▶ Run here” in CoED, then capture."), false);
    var c = screen();
    if (!c) return toast(T("Pas d'écran à capturer", "No screen to capture"), false);
    c.toBlob(function (blob) {
      if (!blob) return toast(T("Capture impossible", "Capture failed"), false);
      var x = new XMLHttpRequest();
      x.open("PUT", "/api/upload?to=capture&auto=1&rel=" + encodeURIComponent(rel));
      x.setRequestHeader("X-CoED", "1");
      x.setRequestHeader("Content-Type", "image/png");
      x.onload = function () {
        if (x.status === 200) {
          var r = JSON.parse(x.responseText);
          if (done) done();
          if (r.pic) toast(T("📸 C'est maintenant l'image de la fiche", "📸 It is now the card's picture"), true);
          else toast(T("📸 Gardée dans la fiche, qui a déjà une image.", "📸 Kept in the card, which already has a picture."), true,
                     T("Remplacer par celle-ci", "Replace it with this one"), function () { use(rel, r.name); });
        }
        else if (x.status === 401) toast(T("Connectez-vous à CoED d'abord", "Log in to CoED first"), false);
        else if (x.status === 403) toast(T("Réservé aux comptes utilisateur", "User accounts only"), false);
        else toast(T("Refusé", "Refused") + " (" + x.status + ")", false);
      };
      x.onerror = function () { toast(T("NAS injoignable", "NAS unreachable"), false); };
      x.send(blob);
    }, "image/png");
  }

  window.coedShoot = shoot;                 // for the button in CoED's own bar, over the emulator
  function add() {
    try { if (window.parent !== window && window.parent.document.getElementById("emuBox")) return; } catch (e) { /* another site */ }
    var b = document.createElement("button");
    b.type = "button";
    b.textContent = T("📸 Capturer l'écran", "📸 Capture the screen");
    b.title = T("Capturer l'écran dans la fiche du disque (CoED)", "Capture the screen into the disk card (CoED)");
    b.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:99999;font:bold 15px system-ui,sans-serif;padding:0 18px;height:48px;" +
      "border-radius:24px;border:2px solid #333;background:#f4f4f4;cursor:pointer;box-shadow:0 2px 6px #0006";
    b.onclick = function (e) { e.preventDefault(); e.stopPropagation(); shoot(); b.blur(); };
    document.body.appendChild(b);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", add);
  else add();
})();
