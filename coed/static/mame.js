/* CoED: the IIGS and Apple /// emulators (MAME compiled for the browser, see
   coed/mame.py).  /mame.html?m=apple2gs#<address of the disk>
   Disks are loaded into the browser's memory: nothing is written back.

   MAME's own page code is left alone, but three things around it are ours:
   - time: MAME runs one frame each time it is called. We call it 60 times a
     second whatever the screen's rate, and as often as we can when fast;
   - sound: MAME's player leaves holes when the PC's sound card does not run
     at its rate, and each hole clicks. Ours lets the browser convert;
   - orders: a small Lua script inside MAME reads them from /cmd (disks). */
(function () {
  "use strict";
  var fr = (navigator.language || "").toLowerCase().indexOf("fr") === 0 || document.cookie.indexOf("coedlang=fr") >= 0;
  if (document.cookie.indexOf("coedlang=en") >= 0) fr = false;
  var T = function (f, e) { return fr ? f : e; };
  var $ = function (i) { return document.getElementById(i); };
  var gs = new URLSearchParams(location.search).get("m") !== "apple3";
  var m = gs ? "apple2gs" : "apple3", NAME = gs ? "Apple IIGS" : "Apple ///";
  var BASE = "/dl/mame/", V = "?v=1";
  var url = "";
  try { url = decodeURIComponent(location.hash.slice(1)).split("|")[0]; } catch (e) { /* not one of ours */ }
  document.documentElement.lang = fr ? "fr" : "en";
  document.title = NAME;

  var dead = false;
  function say(t) { if (!dead) $("msg").textContent = t; }
  function fail(t) { say(t); dead = true; paused = true; }

  // ---------------------------------------------------------------- files
  function get(u, seen) {
    return fetch(u).then(function (r) {
      if (!r.ok) throw new Error(r.status === 401 ? T("connectez-vous à CoED", "log in to CoED") : decodeURIComponent(u.split("?")[0].split("/").pop()) + ", HTTP " + r.status);
      if (!seen || !r.body) return r.arrayBuffer();
      var rd = r.body.getReader(), parts = [], n = 0;
      return (function more() {
        return rd.read().then(function (x) {
          if (x.done) return new Blob(parts).arrayBuffer();
          parts.push(x.value); n += x.value.length; seen(n);
          return more();
        });
      })();
    }).then(function (b) { return new Uint8Array(b); });
  }
  function u32(d, at) { return new DataView(d.buffer, d.byteOffset).getUint32(at, true); }

  /* ProDOS order -> DOS order, 140K. MAME reads a .po that holds no ProDOS
     volume (a disk with its own loader, like DiagED ///) as if it were in
     DOS order, whatever its name says: so it only gets DOS order. */
  function toDos(d) {
    var o = new Uint8Array(d.length);
    for (var t = 0; t < 35; t++) for (var s = 0; s < 16; s++) {
      var to = s === 0 || s === 15 ? s : 15 - s;
      o.set(d.subarray((t * 16 + s) * 256, (t * 16 + s + 1) * 256), (t * 16 + to) * 256);
    }
    return o;
  }

  /* What a disk is, from its content: {type: "525" | "35" | "hd", ext, data}. */
  function shape(name, d) {
    var ext = name.split(".").pop().toLowerCase();
    if (ext === "woz") return {type: d[21] === 2 ? "35" : "525", ext: "woz", data: d};
    if (ext === "nib") return {type: "525", ext: "nib", data: d};
    if (d[0] === 0x32 && d[1] === 0x49 && d[2] === 0x4D && d[3] === 0x47) {        // 2IMG: without its header
      var off = u32(d, 24), len = u32(d, 28) || u32(d, 20) * 512, kind = u32(d, 12);
      if (off < 64 || off >= d.length) off = 64;
      ext = kind === 0 ? "do" : "po";
      d = d.slice(off, len ? off + len : d.length);
      if (kind === 2) return {type: "525", ext: "nib", data: d};
    }
    if (d.length === 143360) return ext === "dsk" ? {type: "525", ext: "dsk", data: d} : {type: "525", ext: "do", data: ext === "do" ? d : toDos(d)};
    if (d.length === 819200) return {type: "35", ext: "po", data: d};
    return {type: "hd", ext: "hdv", data: d};
  }
  var baseName = function (u) { return decodeURIComponent(u.split("?")[0].split("/").pop()); };

  // ---------------------------------------------------------------- time
  var runner = null, paused = false, fast = false, auto = false, frames = 0, last = 0, debt = 0;
  var seenF = 0, seenT = 0, slow = 0, skip = 0, speed = 100;
  var raf = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = function (f) {
    if (f && f.name === "Browser_mainLoop_runner") { if (!runner && !last) raf(beat); runner = f; return 0; }
    return raf(f);
  };
  function step() { var f = runner; runner = null; if (f) { f(); frames++; } }
  function beat(now) {
    raf(beat);
    var dt = last ? now - last : 0, t0 = performance.now();
    last = now;
    if (paused || !runner) { debt = 0; seenT = 0; return; }
    if (fast) { do step(); while (runner && performance.now() - t0 < 13); debt = 0; }
    else {
      debt = Math.min(debt + dt * 0.06, 6);                  // 60 frames a second
      while (debt >= 1 && runner && performance.now() - t0 < 30) { step(); debt--; }
    }
    if (!seenT) { seenT = now; seenF = frames; }
    else if (now - seenT >= 1000) {
      speed = Math.round((frames - seenF) / (now - seenT) * 1000 / 60 * 100);
      seenT = now; seenF = frames;
      // a PC that cannot follow: draw fewer pictures, keep the machine's speed
      slow = !fast && speed < 94 ? slow + 1 : 0;
      if (slow >= 2 && skip < 8) { skip += 2; slow = 0; order("skip " + skip); }
      tell();
    }
  }
  function setFast(on) {
    fast = on; order("skip " + (on ? 8 : skip)); seenT = 0;
    $("bFast").setAttribute("aria-pressed", on);
    playAt = 0;
    tell();
  }

  // ---------------------------------------------------------------- sound
  var RATE = 48000, ctx = null, gain = null, playAt = 0, mute = false, dc = [0, 0], was = [0, 0];
  function sound(ptr, n) {
    if (fast || mute || paused || !n) return;
    try {
      if (!ctx) {
        var A = window.AudioContext || window.webkitAudioContext;
        try { ctx = new A({sampleRate: RATE}); } catch (e) { ctx = new A(); }      // the browser fits it to the sound card
        gain = ctx.createGain(); gain.gain.value = 0.5; gain.connect(ctx.destination);
      }
      if (ctx.state !== "running") return;
      var b = ctx.createBuffer(2, n, RATE), any = false;
      for (var c = 0; c < 2; c++) {
        var o = b.getChannelData(c), at = (ptr >> 1) + c, x, y = dc[c], w = was[c];
        for (var i = 0; i < n; i++) {                        // the Apple ///'s speaker rests far from zero: take that away
          x = window.HEAP16[at + i * 2] / 32768;
          y = x - w + 0.996 * y; w = x; o[i] = y;
          if (y > 0.0005 || y < -0.0005) any = true;
        }
        dc[c] = y; was[c] = w;
      }
      var now = ctx.currentTime;
      if (playAt < now + 0.01) playAt = now + 0.08;          // late: start again with a little in hand
      if (playAt > now + 0.35) return;                       // too far ahead: drop
      if (any) { var s = ctx.createBufferSource(); s.buffer = b; s.connect(gain); s.start(playAt); }
      playAt += n / RATE;
    } catch (e) { mute = true; }
  }
  function wake() { if (ctx && ctx.state === "suspended") ctx.resume(); }
  ["pointerdown", "keydown"].forEach(function (k) { window.addEventListener(k, wake, true); });

  // ---------------------------------------------------------------- orders
  var LUA = [
    "local function doit(l)",
    "  local a, b, c = l:match('^(%S+) ?(%S*) ?(%S*)')",
    "  if a == 'skip' then manager.machine.video.frameskip = tonumber(b) end",
    "  if a == 'load' or a == 'eject' then",
    "    for _, i in pairs(manager.machine.images) do",
    "      if i.brief_instance_name == b then",
    "        if a == 'eject' then i:unload() else i:load(c) end",
    "        print('COED ' .. a .. ' ' .. b .. ' ' .. (i.exists and 'in' or 'out'))",
    "      end",
    "    end",
    "  end",
    "end",
    "emu.register_frame_done(function()",
    "  local f = io.open('/cmd', 'r')",
    "  if not f then return end",
    "  local t = f:read('a')",
    "  f:close()",
    "  os.remove('/cmd')",
    "  for l in t:gmatch('[^\\n]+') do",
    "    local ok, e = pcall(doit, l)",
    "    if not ok then print('COED error ' .. tostring(e)) end",
    "  end",
    "end)"].join("\n");
  var queue = "";
  function order(l) {
    queue += l + "\n";
    if (!runner || !window.FS) return;
    var old = "";
    try { old = window.FS.readFile("/cmd", {encoding: "utf8"}); } catch (e) { /* read already */ }
    window.FS.writeFile("/cmd", old + queue);
    queue = "";
  }

  // ---------------------------------------------------------------- drives
  /* slot = where MAME puts it; the number is what the person sees */
  var DRIVES = gs ? [{id: "35", n: 1, opt: "flop3"}, {id: "35", n: 2, opt: "flop4"}, {id: "525", n: 1, opt: "flop1"}, {id: "525", n: 2, opt: "flop2"}]
                  : [{id: "525", n: 1, opt: "flop1"}, {id: "525", n: 2, opt: "flop2"}];
  var IN = {}, serial = 0;
  function driveName(d) { return gs ? (d.id === "35" ? T("3,5 pouces", "3.5 inch") : T("5,25 pouces", "5.25 inch")) + ", " + d.n : T("Lecteur ", "Drive ") + d.n; }
  function paintDrives() {
    $("drives").textContent = "";
    if (IN.hd) {
      var h = document.createElement("div"); h.className = "drive";
      h.innerHTML = "<b></b><span></span>";
      h.children[0].textContent = "💽 " + T("Disque dur", "Hard disk"); h.children[1].textContent = h.children[1].title = IN.hd;
      $("drives").appendChild(h);
    }
    DRIVES.forEach(function (d) {
      if (gs && d.n === 2 && !IN[d.opt] && !IN[d.opt === "flop4" ? "flop3" : "flop1"]) return;      // drive 2 shows once drive 1 is used
      var e = document.createElement("div"); e.className = "drive";
      var b = document.createElement("b"), s = document.createElement("span"), o = document.createElement("button");
      b.textContent = "💾 " + driveName(d);
      s.textContent = s.title = IN[d.opt] || T("vide", "empty");
      o.type = "button"; o.textContent = T("Choisir…", "Choose…");
      o.setAttribute("aria-label", T("Choisir une disquette, ", "Choose a floppy, ") + driveName(d));
      o.onclick = function () { choose(d); };
      e.append(b, s, o);
      if (IN[d.opt]) {
        var x = document.createElement("button");
        x.type = "button"; x.textContent = "⏏"; x.title = T("Éjecter", "Eject"); x.setAttribute("aria-label", T("Éjecter, ", "Eject, ") + driveName(d));
        x.onclick = function () { order("eject " + d.opt); delete IN[d.opt]; paintDrives(); focus(); };
        e.appendChild(x);
      }
      $("drives").appendChild(e);
    });
  }
  function insert(d, name, data) {
    var k = shape(name, data);
    if (k.type !== d.id) return T("Ce fichier n'est pas une disquette pour ce lecteur (", "This file is not a floppy for this drive (") + (d.id === "35" ? T("800 Ko", "800K") : T("140 Ko", "140K")) + ").";
    var p = "/disk" + (++serial) + "." + k.ext;
    window.FS.writeFile(p, k.data);
    if (IN[d.opt]) order("eject " + d.opt);
    order("load " + d.opt + " " + p);
    IN[d.opt] = name;
    paintDrives();
    return "";
  }
  var LIST = null;
  function choose(d) {
    if (!runner) return;
    var dlg = $("pick");
    dlg.innerHTML = '<h2></h2><div class="row" style="justify-content:flex-start"><button type="button" id="pcf"></button><input type="file" id="pcfile" accept=".dsk,.do,.po,.2mg,.woz,.nib" hidden></div><input type="search" id="find"><div id="files"></div><p id="perr" role="alert"></p><div class="row" style="justify-content:flex-end"><button type="button" id="pclose"></button></div>';
    dlg.querySelector("h2").textContent = T("Disquette pour : ", "Floppy for: ") + driveName(d);
    $("pcf").textContent = T("Un fichier de cet appareil…", "A file on this device…");
    $("find").placeholder = T("Chercher dans la bibliothèque CoED", "Search the CoED library");
    $("find").setAttribute("aria-label", $("find").placeholder);
    $("pclose").textContent = T("Fermer", "Close");
    $("pclose").onclick = function () { dlg.close(); };
    dlg.onclose = focus;
    var end = function (name, data) {
      var bad = insert(d, name, data);
      if (bad) { $("perr").textContent = bad; return; }
      dlg.close();
      note(d.n === 1 ? T("Disquette insérée. Appuyez sur Reset pour démarrer dessus.", "Floppy inserted. Press Reset to start from it.") : T("Disquette insérée.", "Floppy inserted."));
    };
    $("pcf").onclick = function () { $("pcfile").click(); };
    $("pcfile").onchange = function () {
      var f = this.files[0];
      if (f) f.arrayBuffer().then(function (b) { end(f.name, new Uint8Array(b)); });
    };
    var paint = function () {
      var q = $("find").value.trim().toLowerCase(), box = $("files"), n = 0;
      box.textContent = "";
      (LIST || []).forEach(function (x) {
        if (!fits(x, d) || q && (x.name + " " + x.rel).toLowerCase().indexOf(q) < 0 || ++n > 200) return;
        var b = document.createElement("button"), s = document.createElement("small");
        b.type = "button"; b.textContent = x.name + " ";
        s.textContent = x.folder ? x.folder + "/" : "";
        b.appendChild(s);
        b.onclick = function () {
          $("perr").textContent = T("Chargement…", "Loading…");
          get("/dl/emu/" + x.rel.split("/").map(encodeURIComponent).join("/") + "?raw=1").then(function (data) { end(x.file, data); })
            .catch(function (e) { $("perr").textContent = T("Chargement impossible : ", "Loading failed: ") + e.message; });
        };
        box.appendChild(b);
      });
      if (!n) { var p = document.createElement("p"); p.textContent = LIST ? T("Aucune disquette de cette taille.", "No floppy of this size.") : T("Chargement…", "Loading…"); box.appendChild(p); }
    };
    $("find").oninput = paint;
    paint();
    dlg.showModal();
    fetch("/api/library").then(function (r) { return r.json(); }).then(function (l) {
      LIST = (l.disks || []).concat((l.others || []).filter(function (x) { return /\.(dsk|do|woz|nib)$/i.test(x.file); }));
      LIST.forEach(function (x) { x.name = x.name || x.file; });
      // this machine's own disks first
      var mine = function (x) { return (gs ? x.mach === "gs" : x.mach === "iii" || /^iii(\/|$)/i.test(x.folder || "")) ? 0 : 1; };
      LIST.sort(function (a, b) { return mine(a) - mine(b) || a.name.localeCompare(b.name); });
      paint();
    }).catch(function () { LIST = []; paint(); });
  }
  function fits(x, d) {
    if (/\.(woz|nib)$/i.test(x.file)) return d.id === "525" || /\.woz$/i.test(x.file);
    var size = d.id === "35" ? 819200 : 143360;
    return x.bytes >= size && x.bytes < size + 4096;           // a 2IMG has a header, sometimes a comment
  }

  // ---------------------------------------------------------------- keyboard
  var K = {A:4,B:5,C:6,D:7,E:8,F:9,G:10,H:11,I:12,J:13,K:14,L:15,M:16,N:17,O:18,P:19,Q:20,R:21,S:22,T:23,U:24,V:25,W:26,X:27,Y:28,Z:29,
    "1":30,"2":31,"3":32,"4":33,"5":34,"6":35,"7":36,"8":37,"9":38,"0":39,"-":45,"=":46,"[":47,"]":48,"\\":49,";":51,"'":52,"`":53,",":54,".":55,"/":56,
    Esc:41,Tab:43,Return:40,Delete:42,"␣":44,"←":80,"→":79,"↑":82,"↓":81,Ctrl:224,Shift:225,"":226,Opt:230};
  var LABEL = gs ? {"":"⌘", Opt:"⌥"} : {"":"◇", Opt:"◆"};
  var SAY = gs ? {"":T("Pomme", "Apple"), Opt:"Option"} : {"":T("Pomme ouverte", "Open Apple"), Opt:T("Pomme pleine", "Solid Apple")};
  var held = {};
  function send(code, down) { if (runner && window.JSMAME) window.JSMAME.sdl_sendkeyboardkey(down ? 1 : 0, code); }
  function tap(code) {
    send(code, true);
    setTimeout(function () {
      send(code, false);
      Object.keys(held).forEach(function (k) { send(K[k], false); held[k].setAttribute("aria-pressed", "false"); delete held[k]; });
    }, 90);
  }
  function keyboard() {
    [["Esc","1","2","3","4","5","6","7","8","9","0","-","=","Delete"], ["Tab","Q","W","E","R","T","Y","U","I","O","P","[","]","\\"],
     ["Ctrl","A","S","D","F","G","H","J","K","L",";","'","Return"], ["Shift","Z","X","C","V","B","N","M",",",".","/","`"], ["","Opt","␣","←","→","↑","↓"]].forEach(function (r) {
      var row = document.createElement("div"); row.className = "row";
      r.forEach(function (k) {
        var b = document.createElement("button"), mod = /^(Ctrl|Shift||Opt)$/.test(k);
        b.type = "button"; b.textContent = LABEL[k] || k; b.tabIndex = -1;
        if (SAY[k]) { b.title = SAY[k]; b.setAttribute("aria-label", SAY[k]); }
        if (k === "␣") { b.className = "space"; b.setAttribute("aria-label", T("Espace", "Space")); } else if (k.length > 2) b.className = "w";
        b.onpointerdown = function (e) {
          e.preventDefault(); wake();
          if (!mod) return tap(K[k]);
          if (held[k]) { send(K[k], false); delete held[k]; } else { send(K[k], true); held[k] = b; }
          b.setAttribute("aria-pressed", !!held[k]);
        };
        row.appendChild(b);
      });
      $("kb").appendChild(row);
    });
  }

  // ---------------------------------------------------------------- buttons
  function focus() { $("canvas").focus({preventScroll: true}); }
  function button(id, label, title, fn, press) {
    var b = document.createElement("button");
    b.type = "button"; b.id = id; b.textContent = label; b.title = title;
    if (press !== undefined) b.setAttribute("aria-pressed", press);
    b.onclick = function () { fn(b); if (!$("pick").open) focus(); };
    $("ctl").appendChild(b);
  }
  function setPause(on) { paused = on; seenT = 0; playAt = 0; $("bPause").textContent = on ? T("▶ Reprendre", "▶ Resume") : T("⏸ Pause", "⏸ Pause"); $("bPause").setAttribute("aria-pressed", on); tell(); }
  function buttons() {
    button("bReset", "↺ Reset", T("Redémarrer la machine", "Restart the machine"), function () {
      if (!runner || !window.JSMAME) return;
      if (paused) setPause(false);
      window.JSMAME.soft_reset(); boot();
    });
    button("bPause", T("⏸ Pause", "⏸ Pause"), T("Arrêter et reprendre", "Stop and go on"), function () { if (!dead) setPause(!paused); }, false);
    button("bFast", "⏩ " + T("Rapide", "Fast"), T("Aussi vite que ce PC le peut, sans le son", "As fast as this PC can, without sound"), function () { auto = false; setFast(!fast); clearInterval(ending); }, false);
    button("bMute", "🔊 " + T("Son", "Sound"), T("Couper ou remettre le son", "Sound on or off"), function (b) { mute = !mute; playAt = 0; b.textContent = (mute ? "🔇 " : "🔊 ") + T("Son", "Sound"); b.setAttribute("aria-pressed", !mute); }, true);
    button("bKeys", "⌨ " + T("Clavier", "Keyboard"), T("Clavier à l'écran", "On-screen keyboard"), function (b) { b.setAttribute("aria-pressed", $("kb").classList.toggle("on")); }, false);
    if ($("box").requestFullscreen) button("bFull", "⛶ " + T("Plein écran", "Full screen"), T("Échap pour en sortir", "Esc to leave"), function () { $("box").requestFullscreen().catch(function () {}); });
  }
  var noted = 0;
  function note(t) { noted = Date.now() + 8000; $("info").textContent = t; }
  function tell() {
    if (Date.now() < noted) return;
    var s = !runner ? "" : paused ? T("En pause. ", "Paused. ") : (auto && fast ? T("Démarrage accéléré, ", "Fast start, ") : "") + T("vitesse ", "speed ") + speed + " %. ";
    $("info").textContent = s + (gs
      ? T("Cliquez l'écran pour donner la souris au IIGS, Échap pour la reprendre. Pomme = Alt gauche, Option = Alt droite.", "Click the screen to give the mouse to the IIGS, Esc to take it back. Apple = left Alt, Option = right Alt.")
      : T("Pomme ouverte = Alt gauche, Pomme pleine = Alt droite.", "Open Apple = left Alt, Solid Apple = right Alt."));
  }

  // ---------------------------------------------------------------- start
  /* Says what goes on until something shows, and what to try if nothing does. */
  var eye = document.createElement("canvas"), timer = 0;
  eye.width = 70; eye.height = 48;
  function lit() {
    var c = eye.getContext("2d", {willReadFrequently: true});
    c.drawImage($("canvas"), 0, 0, 70, 48);
    var d = c.getImageData(0, 0, 70, 48).data, a = d[0] + d[1] + d[2];
    for (var i = 4; i < d.length; i += 4) if (Math.abs(d[i] + d[i + 1] + d[i + 2] - a) > 60) return true;
    return false;
  }
  function watch() {
    var from = frames;
    clearInterval(timer);
    say(T("Démarrage de l'", "Starting the ") + NAME + "…");
    timer = setInterval(function () {
      if (dead) return clearInterval(timer);
      var s = (frames - from) / 60;
      if (lit()) { say(""); if (s > 3) clearInterval(timer); }
      else if (s > 40) {
        say(T("L'écran reste vide. Ce disque n'est peut-être pas fait pour l'", "The screen stays empty. This disk may not be made for the ") + NAME
          + T(" : essayez une autre machine dans la liste en haut, ou une autre disquette.", ": try another machine in the list at the top, or another floppy."));
      }
    }, 500);
  }
  /* The machine's own start is slow: fast, until a key, a click on the
     screen, the Fast button, or 25 to 40 seconds of the machine's time. */
  var ending = 0;
  function calm() { if (auto) { auto = false; setFast(false); } clearInterval(ending); }
  function boot() {
    var to = frames + (gs ? 40 : 25) * 60;
    clearInterval(ending);
    auto = true; watch(); setFast(true);
    ending = setInterval(function () { if (!auto || frames > to) calm(); }, 200);
  }
  ["keydown", "pointerdown"].forEach(function (e) { $("box").addEventListener(e, calm); });
  function start() {
    say(T("Chargement de l'", "Loading the ") + NAME + "…");
    var files = [get(BASE + "mame" + m + ".wasm.gz" + V, function (n) { say(T("Chargement de l'", "Loading the ") + NAME + "… " + (n / 1048576).toFixed(0) + T(" Mo", " MB")); }),
                 get(BASE + m + ".zip" + V), get(url + "?raw=1")];
    if (gs) files.push(get(BASE + "a2cffa02.zip" + V));
    Promise.all(files).then(function (f) {
      var name = baseName(url), k = shape(name, f[2]), opt = {"525": "flop1", "35": "flop3", hd: "hard1"}[k.type];
      if (!gs && opt !== "flop1")
        return fail(T("L'Apple /// ne démarre que sur une disquette de 140 Ko. Cette image est un disque dur ou une disquette plus grande.",
                      "The Apple /// only starts from a 140K floppy. This image is a hard disk or a larger floppy."));
      IN[opt === "hard1" ? "hd" : opt] = name;
      paintDrives();
      say(T("Préparation de l'émulateur…", "Preparing the emulator…"));
      var args = [m, "-rompath", "/roms", "-window", "-nokeepaspect", "-skip_gameinfo", "-video", "soft", "-nothrottle", "-samplerate", String(RATE),
                  "-resolution", gs ? "704x462" : "560x384", "-autoboot_script", "/coed.lua", "-autoboot_delay", "0"];
      if (gs) args.push("-mouse");
      if (k.type === "hd") args.push("-sl7", "cffa202");
      args.push("-" + opt, "/disk0." + k.ext);
      var log = function (t) {
        console.log(t);
        if (/^COED load .* out$/.test(t)) note(T("Cette disquette n'a pas pu être lue.", "This floppy could not be read."));
        else if (/^(Fatal error|Unknown system|.*NOT FOUND)/i.test(t)) fail(T("L'émulateur s'est arrêté : ", "The emulator stopped: ") + t);
      };
      window.Module = {
        arguments: args, canvas: $("canvas"), wasmBinary: f[0], screenIsReadOnly: true, print: log, printErr: log,
        onAbort: function (w) { fail(T("L'émulateur s'est arrêté", "The emulator stopped") + (w ? " (" + w + ")" : "") + "."); },
        preRun: [function () {
          var FS = window.FS;
          FS.mkdir("/roms");
          FS.writeFile("/roms/" + m + ".zip", f[1]);
          if (gs) FS.writeFile("/roms/a2cffa02.zip", f[3]);
          FS.writeFile("/disk0." + k.ext, k.data);
          FS.writeFile("/coed.lua", LUA);
        }]
      };
      var s = document.createElement("script");
      s.src = BASE + "mame" + m + ".js.gz" + V;
      s.onload = function () { window.jsmame_update_audio_stream = sound; };
      s.onerror = function () { fail(T("Émulateur introuvable sur le NAS.", "Emulator not found on the NAS.")); };
      document.body.appendChild(s);
      var up = setInterval(function () {
        if (dead) return clearInterval(up);
        if (!runner) return;
        clearInterval(up);
        focus(); boot();
      }, 50);
    }).catch(function (e) { fail(T("Chargement impossible : ", "Loading failed: ") + (e.message || e)); });
  }
  /* MAME draws with WebGL, which empties its picture once shown: a capture
     would be black. Ask the browser to keep it. */
  var ctxOf = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (kind, o) {
    if (/webgl/.test(kind)) o = Object.assign({}, o, {preserveDrawingBuffer: true});
    return ctxOf.call(this, kind, o);
  };
  // a crash inside MAME must show, not leave a black screen
  window.addEventListener("error", function (e) { if (/mame/.test(e.filename || "") && !/unwind|ExitStatus/.test(e.message)) fail(T("L'émulateur s'est arrêté : ", "The emulator stopped: ") + e.message); });

  buttons(); keyboard(); paintDrives(); tell();
  if (url.indexOf(location.origin + "/dl/emu/") !== 0) fail(T("Lancez un disque avec « ▶ Lancer ici » dans CoED.", "Start a disk with “▶ Run here” in CoED."));
  else if (typeof WebAssembly !== "object") fail(T("Ce navigateur est trop ancien pour cet émulateur.", "This browser is too old for this emulator."));
  else start();
})();
