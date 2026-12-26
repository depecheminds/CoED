/* CoED: the 📸 button over the ▶ Run here emulator (apple2js stays untouched:
   CoED adds this script when it serves the page). A capture is the
   emulator's screen as a PNG, kept on the NAS in the disk's card. */
(function () {
  "use strict";
  var fr = (navigator.language || "").toLowerCase().indexOf("fr") === 0 ||
           document.cookie.indexOf("coedlang=fr") >= 0;
  if (document.cookie.indexOf("coedlang=en") >= 0) fr = false;
  var T = function (f, e) { return fr ? f : e; };
  var rel = null;
  try {
    var u = decodeURIComponent(location.hash.slice(1));
    var i = u.indexOf("/dl/emu/");
    if (i >= 0) rel = decodeURIComponent(u.slice(i + 8).split("#")[0].split("?")[0]);
  } catch (e) { rel = null; }
  if (!rel) return;

  function screen() {
    var best = null, area = 0;
    var all = document.getElementsByTagName("canvas");
    for (var k = 0; k < all.length; k++) {
      var a = all[k].width * all[k].height;
      if (a > area) { area = a; best = all[k]; }
    }
    return best;
  }

  function toast(msg, ok) {
    var t = document.createElement("div");
    t.textContent = msg;
    t.style.cssText = "position:fixed;right:16px;bottom:72px;z-index:99999;padding:8px 12px;" +
      "font:14px monospace;border-radius:6px;color:#000;background:" + (ok ? "#7f7" : "#f88");
    document.body.appendChild(t);
    setTimeout(function () { t.remove(); }, 2600);
  }

  function shoot() {
    var c = screen();
    if (!c) return toast(T("Pas d'écran à capturer", "No screen to capture"), false);
    c.toBlob(function (blob) {
      if (!blob) return toast(T("Capture impossible", "Capture failed"), false);
      var x = new XMLHttpRequest();
      x.open("PUT", "/api/upload?to=capture&rel=" + encodeURIComponent(rel));
      x.setRequestHeader("X-CoED", "1");
      x.setRequestHeader("Content-Type", "image/png");
      x.onload = function () {
        if (x.status === 200) toast(T("📸 Gardée dans la fiche du disque", "📸 Kept in the disk card"), true);
        else if (x.status === 401) toast(T("Connectez-vous à CoED d'abord", "Log in to CoED first"), false);
        else if (x.status === 403) toast(T("Réservé aux comptes utilisateur", "User accounts only"), false);
        else toast(T("Refusé", "Refused") + " (" + x.status + ")", false);
      };
      x.onerror = function () { toast(T("NAS injoignable", "NAS unreachable"), false); };
      x.send(blob);
    }, "image/png");
  }

  function add() {
    var b = document.createElement("button");
    b.type = "button";
    b.textContent = "📸";
    b.title = T("Capturer l'écran dans la fiche du disque (CoED)", "Capture the screen into the disk card (CoED)");
    b.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:99999;font-size:24px;width:48px;height:48px;" +
      "border-radius:24px;border:2px solid #333;background:#f4f4f4;cursor:pointer;box-shadow:0 2px 6px #0006";
    b.onclick = function (e) { e.preventDefault(); e.stopPropagation(); shoot(); b.blur(); };
    document.body.appendChild(b);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", add);
  else add();
})();
