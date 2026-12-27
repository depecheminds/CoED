<div align="center">

<h1><img src="docs/brand/banner.png" width="560" alt="]CoED, by Emmanuel D."></h1>

**An Apple II-style web console for your CoGS disk share**

*Green phosphor or IIGS Finder · English / Français · runs in Docker beside ACIM*

*…and CoED on the Apple II and the IIGS themselves, from a floppy: library, game sheets, weather, news, real floppies*

🇫🇷 **[Lire en français → LISEZMOI.md](LISEZMOI.md)**

<img src="docs/screenshots/en-8-lib.png" width="49%" alt="CoED, 8-bit green phosphor look"> <img src="docs/screenshots/en-gs-lib.png" width="49%" alt="CoED, IIGS Finder look">

<img src="docs/screenshots/en-a2-80-menu.png" width="49%" alt="COED.SYSTEM on the Apple II, 80 columns"> <img src="docs/screenshots/en-a2-80-sheet.png" width="49%" alt="A game sheet on the Apple II">

</div>

> **Unofficial.** CoED is a fan-made companion to the CoGS card. It is not made, sold or supported by the CoGS project. It drives the official ACIM program without changing it.

---

## Contents

1. [What is this? (start here)](#1-what-is-this-start-here)
2. [What CoED can do](#2-what-coed-can-do)
3. [What it cannot do, and why](#3-what-it-cannot-do-and-why)
4. [Install on a Synology NAS, step by step](#4-install-on-a-synology-nas-step-by-step)
5. [First steps in CoED](#5-first-steps-in-coed)
6. [Accounts and roles](#6-accounts-and-roles)
7. [Letting friends in from far away (remote access)](#7-letting-friends-in-from-far-away-remote-access)
8. [A tour of every screen](#8-a-tour-of-every-screen)
9. [Troubleshooting](#9-troubleshooting)
10. [Updating, other machines, settings reference](#10-updating-other-machines-settings-reference)
11. [How it works inside](#11-how-it-works-inside)
12. [Credits and licenses](#12-credits-and-licenses)

---

## 1. What is this? (start here)

Three pieces fit together. If you only remember one sentence: **the card plays disks, ACIM serves them, CoED lets you manage them from a browser.**

```
  ┌───────────────┐   your home network  ┌──────────────────── NAS (Docker) ───────────────────┐
  │  Apple II     │                      │                                                      │
  │  + CoGS card  │ ◄── disk blocks ──── │  ACIM  (port 8271)    the official disk server       │
  └───────────────┘     (Wi-Fi/LAN)      │    ▲                                                 │
                                         │    │ same program, same settings                     │
  ┌───────────────┐                      │  CoED  (port 8272)    this web console               │
  │  Your browser │ ◄──── web page ───── │                                                      │
  └───────────────┘                      │  📁 Disk Images   📁 CoGS Catalog Local   📁 cache    │
                                         └──────────────────────────────────────────────────────┘
```

* **The CoGS card** is a slot card for the Apple II (][+, //e, IIGS). It joins your Wi-Fi and boots disk images over the network, block by block, with nothing installed on the Apple. It can also play music and show pictures on a IIGS. See [a2cogs.com](https://a2cogs.com/).
* **ACIM** (the *CoGS Image Manager, text edition*, by Rob Perissi) is the small server that shares **your own** folder of disk images, music and pictures with the card. It has no graphical interface on a NAS: it runs "headless" and only writes a log.
* **CoED** wraps ACIM in a web console. Everything you would do in ACIM's text screen (or in the Mac Image Manager app) you can do here with a mouse, plus a few extras: create blank ProDOS disks, read a disk's CATALOG, take snapshots, upload by drag and drop, preview pictures and music, manage accounts.

**Vocabulary used below**

| Word | Meaning |
|:--|:--|
| Disk image | A file that holds a whole Apple II disk. The card mounts `.po`, `.2mg` and `.hdv` files in **ProDOS order**, up to **32 MB**. |
| ProDOS | The Apple II operating system used by those disks. A volume has a name like `/GAMES` (15 characters max). |
| B | "Bootable": the disk holds a system and starts by itself. |
| Share / source | The address the card reads from, for example `http://192.168.1.50:8271/`. |
| Category | A folder of your library that the card shows as its own row when you press **Y** in Browse. |
| Catalog Local R/W | A full copy of the a2cogs.com catalog (≈ 2 GB) kept on your NAS, where every disk is writable. |

---

## 2. What CoED can do

**Disks (library)**
* See every disk image with its **ProDOS volume name**, size, blocks, folder, date and a **B** when it boots.
* **Drive lights**: green while the card reads a disk, amber while it writes, just like Image Manager.
* **New blank ProDOS disk** in one click: 140K, 800K, 5, 10, 16 or 32 MB, as `.po`, `.2mg` or `.hdv`. (The card never creates disks; it only writes into existing ones.)
* **CATALOG**: list the files inside a disk, open its folders, **download a file** out of it (with its ProDOS type kept for CiderPress II).
* **Upload** by drag and drop (onto the list or onto a folder), **download**, **rename**, **move**, **new folder**.
* **Snapshot**: a dated copy next to the original, a save point before you try something risky.
* **Trash**: deleted items go to a hidden trash folder and can be restored.
* **`.dsk` / `.do` converted by themselves**: many 5.25" images are a ProDOS disk stored in *DOS order*, which the card cannot mount. CoED spots them and writes a `.po` the card can use, within seconds (the original goes to the trash). ShrinkIt archives (`.shk`, `.sdk`, `.bxy`) are unpacked into `.po` disks the same way (5.21). Real DOS 3.3 disks, `.nib` and `.woz` cannot work from the card: they are listed under *Skipped* with a plain explanation and what to do instead.
* **Import from the web**: paste the link of a disk image (Asimov, Internet Archive…), even inside a `.zip` or `.gz`; the NAS downloads it straight into the folder you pick.
* **Disk card** (double-click a disk): the **title screen** found on the disk itself (a Super Hi-Res or Hi-Res picture) or a photo you add (from the iPhone, for example), **notes** (passwords, keys, where you got to), a **★ favorite** per account, and the **versions** below.
* **Versions**: before the card's first write of the day to a disk, CoED keeps a copy of the disk as it was. The last 7 stay; **Restore** in one click.
* **▶ Now on the IIGS**: a bar above the library shows which disks the card is reading or writing, live, and what it touched in the last quarter hour.
* **▶ Run a disk here, in the browser**: an emulated Apple //e (apple2js), IIGS or Apple /// (MAME, 1.31) opens with the disk inserted; CoED picks the machine. Handy before the card arrives, and it even runs real DOS 3.3 disks the card cannot use. Nothing is written back to the NAS.
* **Asimov…**: browse the folders of Asimov, the big Apple II archive, right from CoED, tick disks and import them in one click. A folder link pasted in *From the web…* opens the same picker.
* **Tidy up…**: CoED suggests a folder for each disk (Games, Utilities, IIGS, Education, Demos…) from the Asimov folder it came from or from its name; you check, then it moves them.
* **Most played / Last played**: CoED counts each time the card starts a disk; two filters sort the library by it, and the disk card says how many times and when.
* **A folder per friend**: give an account a personal folder (e.g. `Friends/Carlos`); that friend adds files only there, and the library opens on it.

**Categories ][**
* Turn folders into Apple II categories with one click on the `][` chip.
* Reorder them, rename the label the card shows, add nested folders, prefix subfolder names.
* **Live preview** of the 40-column "Your source" screen the card will draw.

**Sound & Pictures (IIGS)**
* Upload MP3, M4A, WAV, AIFF, FLAC, OGG: ACIM converts them to the card's PCM format. **Play them in the browser** exactly as the IIGS will hear them.
* Upload JPEG, PNG, GIF, WebP, BMP: converted to Super Hi-Res. **Thumbnails** and a large preview decoded exactly like the IIGS screen; **convert again** with other saturation, contrast, smoothing, gamma or dithering.
* A picture named like a disk becomes its **box cover** in Browse.

**The `files` folder**: documents exchanged with Apple II programs such as RetroWRITE II (CoGS Share), with their ProDOS names.

**CoGS Catalog Local R/W**: download, sync, stop, reset one or all "Yours", remove (asks twice); filter by *Yours / Newer / Added*, shelf and title; download any image.

**Share controls**: sharing on/off, **Writable** on/off (the lock badge on the IIGS desktop), Image Source URL, rescan.

**Log**: ACIM's live log, filtered and colored, plus a list of the **CoGS cards seen** (address, firmware user agent, reads, writes, last request).

**Comfort**: four looks (Modern, Apple ///, Apple //e green, amber or white phosphor, or IIGS Finder), English or French, explanations everywhere (the `? TIPS` button hides them), accounts with three roles, login page.

**Apple /// too** (1.21): the same CoGS card boots SOS on an Apple ///. CoED makes the `iii` folder and the WORK disk the card looks for, spots SOS disks, adds an Apple /// catalog (Washington Apple Pi library) and an Apple /// look (5.26).

**CoED on the Apple II itself** (1.18 to 1.28): COED.SYSTEM, on a 140 KB ProDOS floppy that CoED makes for you. It browses the library, folders, favorites and game sheets, and starts a disk through the card. It runs in 40 or 80 columns on a ][+, //e, IIc or IIGS, shows French accents on a French Apple, has a demo with no card, and writes or archives **real floppies** through the card (1.26, so far checked in an emulator only) (5.23).

**CoED on the IIGS itself** (1.22): a Super Hi-Res program with the mouse and the box covers in color, booting from its own disk. It also writes and archives **real floppies** (1.29, so far checked in an emulator only) (5.27).

**Weather, news and messages on the Apple II** (1.25): the NAS fetches them, the Apple II shows them (5.28).

---

## 3. What it cannot do, and why

The CoGS card is driven **from the Apple II keyboard**. It has no network interface for remote administration, so no web page (CoED included) can:

* choose the card's Wi-Fi, Ethernet or clock settings;
* mount, boot or eject a disk on the Apple (that is Browse and Disk Drives on the card, or COED.SYSTEM on the Apple itself, 5.23 and 5.27);
* clear the card's block cache (the `w` key on its USB console);
* update the firmware or do a Factory Reset;
* change the audio player's volume, equalizer or internet radio.

CoED does everything **the share side** can do, which is everything ACIM and Image Manager do.

---

## 4. Install on a Synology NAS, step by step

You need: a Synology NAS with **DSM 7.2** and the **Container Manager** package (Package Center). An x86 or ARM64 model both work. About 15 minutes.

> Already running the earlier "ACIM in Docker" kit? Read [4.6](#46-coming-from-the-acim-kit) first.

### 4.1 Download CoED

On this GitHub page: green **Code** button > **Download ZIP**. Unzip it on your computer. You get a folder with `Dockerfile`, `docker-compose.yml`, `avahi-publish` and a `coed` folder.

### 4.2 Create the folders (File Station)

1. In the shared folder **docker**, create a folder **coed**, and inside it a folder **cache**.
2. Copy into `docker/coed` everything from the ZIP: `Dockerfile`, `docker-compose.yml`, `avahi-publish` (no extension, keep it as is) and the whole **coed** folder.
3. Create (or choose) the folder that will hold your Apple II files, for example `retro/Disk Images`, and a folder `retro/CoGS Catalog Local` (it can stay empty).
4. **Find the real paths**: right-click each folder > **Properties**. The *Location* line shows something like `/volume1/retro/Disk Images`. Write these down. **Upper and lower case matter**: `Retro` is not `retro`.

Your `docker/coed` folder should look like this:

```
docker/coed/
├── Dockerfile
├── docker-compose.yml
├── avahi-publish
├── cache/
└── coed/
    ├── run.py  coed.py  auth.py  prodos.py
    └── static/
```

### 4.3 Tell CoED where your folders are

Open `docker-compose.yml` with a text editor (on your computer before copying, or with the *Text Editor* package). Change **only the left part** (before the `:`) of the three `volumes:` lines:

```yaml
    volumes:
      - /volume1/retro/Disk Images:/disks          # ← your library
      - /volume1/retro/CoGS Catalog Local:/local   # ← Catalog Local (may stay empty)
      - /volume1/docker/coed/cache:/cache           # ← CoED data and conversion cache
```

Spaces in folder names are fine. Also set `TZ=` to your time zone (`Europe/Paris`, `America/New_York`…) and, if you like, `COGS_NAME=` (the name the card shows when it scans).

### 4.4 Create the project (Container Manager)

1. **Container Manager** > **Project** > **Create**.
2. *Project name*: `coed` · *Path*: `/docker/coed` · *Source*: **Use existing docker-compose.yml**.
3. **Next**, skip the Web Station page, **Done**.

DSM now **builds the image** (one to three minutes the first time: Python, ffmpeg, Pillow, numpy, and the official ACIM downloaded from GitHub), then starts the container. It restarts by itself with the NAS.

### 4.5 Check that it runs

**Container** > `coed` > **Log** (or **Project** > `coed` > **Log**) should show:

```
share up on port 8271
Bonjour: announcing "CoGS NAS" as _cogs-share._tcp
CoED: no account yet, open on the LAN only (create one in the Accounts tab)
CoED 1.17.0: control panel on http://192.168.x.x:8272/
```

Open **`http://IP-of-your-NAS:8272/`** in a browser. CoED is there. 🎉

### 4.6 Coming from the ACIM kit

If the `acim` project is already running (the same ACIM, without CoED): both use port 8271, only one can run.

1. Container Manager > **Project** > `acim` > **Action** > **Stop**, then **Delete**. This deletes the container, not your disk images.
2. Follow 4.2 to 4.5. In `docker-compose.yml` use the **same** left-hand paths for `/disks` and `/local`. For `/cache`, use the new `/volume1/docker/coed/cache` folder (step 4.2), **not** the old `docker/acim/cache`.
3. Your categories and the write setting live in `.cim-text.cfg`, inside your library: they are kept as they are.

> ⚠️ **Careful with the `docker/acim` folder.** If you also tick the deletion of its folder when deleting the project (or delete it in File Station), its `cache` subfolder goes with it. Two consequences:
>
> * a `docker-compose.yml` that still points at `/volume1/docker/acim/cache` no longer starts. Container Manager shows **"Bind mount failed: '/volume1/docker/acim/cache' does not exist"**. Fix: create `docker/coed/cache`, put `/volume1/docker/coed/cache:/cache` in `docker-compose.yml`, then **Project** > `coed` > **Build**;
> * if you had already created CoED accounts while using that cache, they were in `docker/acim/cache/coed/users.json` and are gone. Create them again: CoED starts in "no account, LAN only" mode, or use `COED_ADMIN=name:password`. Conversions (sound, pictures) are simply redone by themselves at start.
>
> To keep everything, copy `docker/acim/cache` to `docker/coed/cache` **before** deleting the old folder.

---

## 5. First steps in CoED

1. **Create your admin account**: tab **Accounts** > **New account**, role **Admin**, a long password. From now on everyone, you included, logs in. (Until the first account exists CoED only answers on your home network, with no password.)
2. **Point the card at the share**: on the Apple II, hold **M** at power-on (or open CoGS Config) > **7** *Image/Audio Source* > **S** (scan) > pick your NAS > **B** (or **T** to also use the Catalog Local). The **CoGS card** tab repeats this with your exact address.
3. **Make a disk**: tab **Disks** > **+ Add** > **New ProDOS disk…**, name it `MY.STUFF`, 32 MB. On the Apple: Browse Disks > **Y** > your folder > Return. It mounts, writable, ready for the Finder.
4. **Watch it work**: tab **Log**. Every block the card reads appears live, and the drive light next to the disk blinks.

![New ProDOS disk](docs/screenshots/en-gs-newdisk.png)

### 5.1 On iPhone and iPad

CoED also has a layout made for touch screens. Nothing to install and nothing to set: open the same address (`http://NAS-IP:8272/`, or your Tailscale / HTTPS address from section 7) in Safari, and the page adapts by itself. The computer layout is unchanged.

<p align="center">
<img src="docs/screenshots/m-en-iphone-8-lib.png" width="24%" alt="iPhone, 8-bit look"> <img src="docs/screenshots/m-en-iphone-gs-newdisk.png" width="24%" alt="iPhone, IIGS look, new disk"> <img src="docs/screenshots/m-en-iphone-8-menu.png" width="24%" alt="iPhone, the ≡ menu">
</p>
<p align="center"><img src="docs/screenshots/m-en-ipad-gs-lib.png" width="60%" alt="iPad, IIGS look"></p>
<p align="center"><img src="docs/screenshots/m-en-ipad-8-local.png" width="49%" alt="iPad: Catalog Local as cards"> <img src="docs/screenshots/m-en-iphone-8-local.png" width="24%" alt="iPhone: Catalog Local as cards"></p>

* **iPhone**: the tabs scroll sideways under the logo; the **≡** button holds tips, language, phosphor color, look and log out. Tap a disk: **Run here**, **Card** and **More** (Catalog, Download, Snapshot…) appear in a bar at the bottom of the screen. Tips fold to three lines: tap one to read it all.
* **iPad**: same layout as on a computer, with bigger touch targets and fewer columns in portrait.
* **Upload from the iPhone or iPad**: **+ Add** > **From this device…** opens the iOS menu: *Photo Library* (pictures become Super Hi-Res for the IIGS), *Take Photo*, or *Choose File* for the Files app (disk images, music, AirDrop downloads…). Drag and drop is not needed.
* **Put CoED on the Home Screen**: in Safari, **Share** button > **Add to Home Screen**. You get the ED icon, and CoED opens full screen like an app, without Safari's bars.
* Double-click does not exist on a touch screen: tap, then use the bottom bar.

### 5.2 Disk cards, versions, imports

<p align="center"><img src="docs/screenshots/en-gs-diskcard.png" width="80%" alt="Disk card: title screen, notes, favorite, versions"></p>

**The disk card.** Double-click a disk (on a phone: tap it, then **Card**). On the left, its **title screen**: CoED looks inside the disk for a Super Hi-Res picture (type `$C1`, 32 KB) or a Hi-Res page (8 KB), first the one the start-up program loads (see 5.3), and draws it the way the Apple shows it. No picture on the disk? **Screenshot…** lets you add one: a photo of your monitor taken with the iPhone works fine. On the right: **★ Favorite** (each account has its own; the *★ Favorites* filter in the list shows them), facts about the volume, and **notes** that everyone can read and users can edit.

**Versions, the safety net.** The first time each day the card writes to a disk (a game save, a high score, a document), CoED first copies the disk *as it was* into a hidden `.coed-versions` folder of your library. The last 7 copies of each disk stay (`COED_VERSIONS` changes that, `0` turns it off). In the disk card: **Download** an old version, or **Restore** it (admins): the current state is kept as a version first, so a restore can itself be undone. **Eject the disk on the Apple II before restoring**: the card keeps recently read blocks in its cache. **Keep a version now** makes one by hand, before you try something.

<p align="center"><img src="docs/screenshots/en-gs-webimport.png" width="49%" alt="Import from the web"> <img src="docs/screenshots/en-8-dos33.png" width="49%" alt="A DOS 3.3 disk, explained"></p>

**Import from the web.** **+ Add** > **From the web…** in the Disks tab: paste a direct link to a `.po`, `.2mg`, `.hdv`, `.dsk`, `.do`, or a `.zip` / `.gz` holding disk images, and pick a folder. The NAS downloads it itself (follow the progress above the list). To get a link on Asimov (mirrors.apple2.org.za) or the Internet Archive (archive.org > *DOWNLOAD OPTIONS*): right-click the file > *Copy link*. A **folder** link opens a list of its files to tick (see *Asimov…* in 5.3). A disk the card cannot use (a real DOS 3.3 disk, for example) still shows in the list, greyed, with the reason. For safety, addresses on your own network are refused, and a file is limited to 200 MB (`COED_IMPORT_MAX_MB`).

**`.dsk` and `.do`.** A 140K "5.25" image" can hold two very different things. If it is a **ProDOS disk stored in DOS sector order** (very common), CoED rewrites it in ProDOS order as a `.po`, keeps the original in the trash, and the card can mount it: this happens by itself within 20 seconds of the file appearing, whether you uploaded it, imported it, or copied it to the NAS another way (`COED_AUTO_CONVERT=0` turns it off; a **Convert now** button stays). If it is a real **DOS 3.3 disk**, no conversion can help: the card is a ProDOS block drive and DOS 3.3 cannot start from one. CoED says so, and suggests copying the files onto a ProDOS disk with CiderPress II. Same for `.nib` and `.woz` (copies of the raw magnetic track, often copy-protected).

**▶ Now on the IIGS.** Above the library, a bar lists the disks the card has read or written in the last 15 minutes, with a live light: green while it reads, amber while it writes. Tap a name to open its card. The **CoGS card** tab shows the same list in full.

<p align="center"><img src="docs/screenshots/en-gs-now.png" width="80%" alt="Now on the IIGS"></p>

**A folder per friend.** In **Accounts**, give a **User** account a *Personal folder* such as `Friends/Carlos`. CoED creates it, the library opens on it when Carlos logs in (tagged *yours*), and everything Carlos adds (uploads, new disks, snapshots, web imports) has to go there. Reading and downloading stay open to the whole library.

<p align="center"><img src="docs/screenshots/m-en-iphone-gs-diskcard.png" width="30%" alt="Disk card on iPhone"> <img src="docs/screenshots/m-en-iphone-gs-now.png" width="30%" alt="Now on the IIGS on iPhone"></p>

### 5.3 Try, browse Asimov, tidy up, statistics (1.4)

<p align="center"><img src="docs/screenshots/en-8-asimov.png" width="49%" alt="Browsing Asimov"> <img src="docs/screenshots/en-gs-tidy.png" width="49%" alt="Tidy up"></p>
<p align="center"><img src="docs/screenshots/en-gs-plays.png" width="80%" alt="Most played"></p>

**▶ Run here.** On a disk (or a `.dsk` the card cannot use), **▶ Run here** opens over the page (called Try, and in a new tab, before 1.29.3) **apple2js**, an Apple //e emulator written in JavaScript by Will Scullin (MIT license), with the disk in drive 1 (140K disks) or on the hard-disk slot (800K and more, and since 1.29.2 small .hdv files too: the emulator dropped them without a word, so CoED sends it a copy filled up to 800K; your file does not change). It is built into the Docker image from one pinned version, so it works without internet once built. The disk is copied into the browser's memory: saves made in the emulator stay in the tab and never touch the NAS. If the emulator could not be built (no network during the build), CoED works normally and the button simply does not show. Build it without the emulator: `COED_EMU=0` as a build argument.

**IIGS and Apple /// disks (1.31).** The same button opens the right machine: a **IIGS** for GS/OS and ProDOS 16 disks, IIGS programs, and disks imported from Asimov's `gs` folder; an **Apple ///** for SOS disks and for the disks in `iii` that CoED cannot read (a protected .woz); the //e for the rest. A floppy with an Apple /// loader of its own, like DiagED ///, is recognized too (1.32). When CoED guesses wrong, choose the machine on the disk's card, or in the list of the bar at the top: CoED keeps the choice with the disk (1.32). The capture button works on all three. These two machines are **MAME**, compiled for the browser by the Internet Archive. They are not in the Docker image, so no rebuild is needed: the first time, an admin is asked before CoED downloads the machine once (about 6 MB for the Apple ///, 7 MB for the IIGS) from archive.org into `cache/coed/mame`, each file checked by its SHA-256. The download includes the machine's ROM, which still belongs to Apple: whether you may use it is for you to judge. It then works without internet.

Good to know: the IIGS takes 140K and 800K floppies and hard disk images (GS/OS 6.0.1 reaches the Finder in under a minute); click its screen to give it the mouse, Esc to take it back. The Apple /// starts from 140K floppies only, as the real one does, so a WORK or ProFile image cannot start there. Left Alt is the Apple key, Ctrl + F12 is Reset.

**Buttons (1.32).** Under the screen: **Reset**, **Pause**, **Fast** (no sound), **Sound**, an on-screen **Keyboard** (for phones too) and **Full screen**. **Choose…** puts another floppy in a drive, from the CoED library or from a file on your device, and ⏏ takes it out; press Reset to start from the new one. The machine starts fast, then goes back to its real speed at the first key or click, or by itself. If nothing shows, the page says so and what to try.

<p align="center"><img src="docs/screenshots/emu-iigs.png" width="49%" alt="Bubble Ghost in the emulated IIGS"> <img src="docs/screenshots/emu-iii.png" width="49%" alt="DiagED /// in the emulated Apple ///"></p>

**Asimov…** (**+ Add** menu). Opens Asimov (mirrors.apple2.org.za), the largest Apple II archive, inside CoED: shortcuts at the top (*All*, *Games*, *IIGS*, *Education*, *Utilities*, *In French*), ▸ to open a folder, ▲ to go up, tick files, **Import the selection**. CoED remembers where you were. Files the card cannot use (`.nib`, `.woz`, text…) are greyed out. Pasting any folder link (Asimov, archive.org, a plain web folder) into **From the web…** opens the same picker.

**The Archives tab, Asimov side (1.6).** The same archive as one list, like the Catalog Local: name, machine (IIGS or 8-bit, from the Asimov folder), Asimov folder, size, and a **Card** column that says plainly what the card can do with each file: **✓** mounts as is (`.po`, `.2mg`, `.hdv`), **~** usable if it holds ProDOS (CoED converts `.dsk` / `.do` and unpacks `.zip` / `.gz` and ShrinkIt `.shk` / `.sdk` / `.bxy`), **✗** not for the card (`.nib`, `.woz`; ▶ Run here can often run them). Search, filter by machine, folder and format, pick the destination folder, **Import**. Asimov has no catalog file, so CoED builds the list itself: an admin clicks **Build the list** once (a progress bar shows folders walked, files found and the time left); CoED walks the folders gently (one page at a time with a pause, about 20 to 40 minutes), keeps the list in `cache/coed/asimov.json` (a few MB, never the disks) and walks again every week.

<p align="center"><img src="docs/screenshots/en-8-asimovlist.png" width="80%" alt="Asimov"></p>

**Tidy up…** (**Tools** menu). For the disks of the folder you are in, CoED suggests a destination: the Asimov folder each one came from (`/images/games/` gives *Games*), or else words in its name. Folders you already have win (*Games* rather than a new *Jeux*). Change any line, or leave *(leave here)*; **Tidy up** creates missing folders and moves the disks, with their notes, favorites and versions. On the Apple II a moved disk must be picked again in *Your source* (Recent remembers the old path).

**Most played, Last played.** Each time the card starts reading a disk after half an hour of silence counts as one play. Two entries of the filter menu, **▶ Most played** and **⏱ Last played**, sort the library that way, and the disk card shows *Started 12 times by the card, last on…*. The disk card also says where an imported disk came from.

**Title screen.** The picture shown first is the one the disk's start-up program loads by name (CoED reads the first `.SYSTEM` file and the `STARTUP` program), then pictures at the top of the disk, then names like `TITLE`. Not the right one? **Other picture ▸** goes through every picture found on the disk; CoED remembers your choice.


### 5.4 Card firmware and Catalog Local: up to date? (1.5)

<p align="center"><img src="docs/screenshots/en-gs-firmware.png" width="49%" alt="Card firmware"> <img src="docs/screenshots/en-gs-localcheck.png" width="49%" alt="Catalog Local compared with a2cogs.com"></p>

**Card firmware.** Every request the CoGS card makes says which firmware it runs (its *User-Agent*, `CoGS/1.51 … id/…`). CoED notes it for each card (by the card's ID, the same one as on its About page), keeps it across restarts, and compares it with the latest firmware published on a2cogs.com (read once a day from the card's documentation there). The **CoGS card** tab shows each card, its version, and either *up to date* or **★ 1.52 is out**, with how to update: on the Apple II, *CoGS Config > 0 About / Update > U*, pick the version, Return. CoED never updates the card itself. Until a card has read a disk from this share, CoED cannot know its version. Until a2cogs.com has answered once, the latest version shown is the one in the documentation CoED was built with.

**Catalog Local.** Every 6 hours CoED fetches the a2cogs catalog (the same `catalog-all.json` ACIM's sync reads) and compares it with the copy on your NAS: new titles, images to download, titles dropped. The **Catalog Local** tab says *✓ Up to date with a2cogs.com* or **★ New on a2cogs.com: 3 new titles, 4 images to fetch**, with their names; **Sync** brings them. *Check now* does both checks at once. Both also show as the discreet ★ in the status bar, for admins, and `COED_UPDATE_CHECK=0` turns them off.

### 5.5 Box covers and the mosaic (1.7)

<p align="center"><img src="docs/screenshots/en-gs-mosaic.png" width="49%" alt="The mosaic of box covers"> <img src="docs/screenshots/en-8-covercard.png" width="49%" alt="A disk card with its box cover"></p>

The a2cogs.com catalog gives many games a **cover**: the real box, already turned into a Super Hi-Res picture for the IIGS. CoED compares your disks' names (and their ProDOS volume names) with that catalog and, when one matches, keeps the cover on the NAS (`cache/coed/covers/`, 32 KB each). It looks a few disks at a time in the background, and **Search again** on a disk card looks right away. The catalog comes from your Catalog Local copy when there is one (no network at all), otherwise from a2cogs.com, at most once a day; the covers are the ones a2cogs already serves to every CoGS card.

* **▦ Mosaic** (Disks tab, top right) shows the library as a wall of boxes. The picture chosen on the card comes first, then the cover, then a picture found elsewhere (below), else the name. Click to select, double-click to open the card. **☰ List** goes back.
* The **disk card** shows the box first; **Title screen** swaps to the picture found on the disk.
* **Cover on the IIGS** copies the box into a `Covers` folder of your library under the disk's name. ACIM matches pictures to disks by name, so the card then shows it as the disk's box in Browse Disks. Nothing is copied unless you click it. `COED_COVERS=0` stops the background search.

**No cover? CoED looks elsewhere (1.27).**

<p align="center"><img src="docs/screenshots/en-pro-pictures.png" width="49%" alt="The mosaic with the title screens found"> <img src="docs/screenshots/en-pro-pick.png" width="49%" alt="Choosing a picture"></p>

For a disk with no a2cogs cover, CoED tries these in order and keeps the first picture it finds (`cache/coed/pictures/`):

1. **the disk itself**, when a picture is clearly the title screen: the boot program loads it, or its name says TITLE, INTRO, COVER… CoED reads Hi-Res, Double Hi-Res and Super Hi-Res, plain or packed (PackBytes, Apple Preferred, Paintworks, 3,200 colors). It also reads **DOS 3.3** floppies, even the ones that Asimov's "PRODOS (4am pack)" disks hold whole in a `SIDE.A` file;
2. **Total Replay** (4am's [4cade](https://github.com/a2-4am/4cade) and [4sports](https://github.com/a2-4am/4sports) projects): the title screen of 610 8-bit games, often the box and a view of the game. CoED knows the list of names and fetches a picture from GitHub only for a game you have;
3. **What is the 2gs?**: the photo of the box, if you built that list (Archives tab);
4. the **Internet Archive**: the title's screen in its Apple II library, useful for **applications** and educational software;
5. the disk again: another picture it holds.

**🖼 Choose a picture…**, on the disk card, shows everything these sources have. The search field takes another title, for a disk with an unclear name. The picture you click becomes the disk's, on the card, in the mosaic and in CoED on the IIGS; **Remove** goes back. Names have to match: a disk called "DISK1" finds nothing by itself. Requests only go out, and send nothing but the title looked for.

### 5.6 Compilations: many games on one disk (1.8)

<p align="center"><img src="docs/screenshots/en-gs-compile.png" width="80%" alt="Building a compilation of games"></p>

**Compilation…** (Disks tab, **+ Add** menu) gathers ProDOS games from your library on **one `.hdv` hard disk** of 32 MB at most. Mount it once on the card and every game is there.

1. You need **ProDOS 2.4** somewhere in your library (a ProDOS 2.4.x master disk from Asimov, folder `images/masters/prodos`). It provides the start-up blocks and its built-in menu, **Bitsy Bye**. If CoED finds none, the window says so and has a button that opens the Archives tab on it.
2. Tick the games. Only disks that hold files and a `.SYSTEM` program can be ticked; the right column says what each one will start. The bar shows how full the 32 MB are.
3. Name the volume and click **Build the disk**. The file goes into a `Compilations` folder (or your personal folder). The original disks are not changed.

On the Apple II, start the compilation: ProDOS 2.4 opens Bitsy Bye on a list of folders, one per game. Step into one with **Return**, pick the `.SYSTEM` program, and the game starts. Quit the game (or Ctrl-Reset) to get back to the menu.

**What works, honestly:** most ProDOS 8 games, which load their files from their own folder. **What does not:** GS/OS games (they want to be the start-up disk), copy-protected or self-booting disks with no files, and the odd game that insists on its own volume name. CoED writes the ProDOS volume itself, block by block, following the ProDOS 8 Technical Reference; it was checked by reading every file back byte for byte, but not yet on a real IIGS.

### 5.7 First start guide (1.9)

<p align="center"><img src="docs/screenshots/en-gs-guide.png" width="80%" alt="The first start guide, ticked live"></p>

The day the card arrives, open the **CoGS card** tab (or click *Card on its way? First start guide* under the counters). Seven steps take you from the box to the first game: install the card (slot 7, Ethernet jack toward the keyboard), set the IIGS slot to Your Card, join the network (2.4 GHz Wi-Fi or Ethernet), this NAS as the source, the first game, the firmware, backups. They follow the CoGS owner's manual. **The ticks appear by themselves**: CoED sees the card's first request (with its firmware version), then its first disk read, and compares the firmware with the latest on a2cogs.com. The page refreshes every 5 seconds, so you can leave it open on a laptop next to the Apple II.

### 5.8 Automatic backup (1.9)

Your saved games and high scores live inside the disk images. **Backup…** (Disks tab, admin) turns on a copy of every disk **the card changed**, every 10 minutes, once the card has left it alone for 5 minutes (or of the whole library, if you prefer). The backup folder mirrors the library with plain files, so **Synology Hyper Backup** can keep its history (versions, another drive, the cloud): add that folder to a Hyper Backup task.

* Default folder: `coed-backup` in CoED's cache folder, i.e. `docker/coed/cache/coed-backup` on the NAS. Nothing to change in docker-compose.yml.
* Another NAS folder: add a line under `volumes:` such as `- /volume1/Backup/coed:/backup`, rebuild, then pick `/backup` in the window.
* **Back up now** runs a pass right away. The folder cannot be inside the library (the card would see the copies).

### 5.9 Duplicates (1.10)

<p align="center"><img src="docs/screenshots/en-gs-dupes.png" width="80%" alt="The duplicates window"></p>

**Duplicates…** (Disks tab, **Tools** menu) sorts your disks into three lists, from surest to loosest:

* **Identical copies**: the same bytes, whatever the names (CoED compares a SHA-1 of each file, only among files of the same size). The extra copies are ticked; the oldest is kept.
* **Same game, different content**: same name, other bytes. Often a disk with your saves, another version or another crack, so nothing is ticked. "Disk 1" and "Disk 2" of a set are never mixed up.
* **Also online**: disks whose name is in the a2cogs catalog (the card can boot them from Browse Disks with no copy here) or on Asimov. Keep your copy if you save games on it: the online a2cogs disks are read-only.

Ticked disks go to the **trash** (admin), so nothing is lost until you empty it.

### 5.10 Wish list (1.10)

<p align="center"><img src="docs/screenshots/en-gs-wishes.png" width="80%" alt="The wish list with two titles found"></p>

Note the games you are looking for: **☆** on a row of the Archives tab (CoED offers a short title, such as *The Locksmith* for *006a - The Locksmith 5.0.dsk*, so that every version counts), or **☆ Wish list** to type one. CoED watches the Asimov list (weekly) and the a2cogs catalog. A **★** lights up in the wish list and under the counters when a file the card mounts as is (`.po`, `.2mg`, `.hdv`) appears that was not there when you made the wish, or when the a2cogs catalog has the title. **Import** fetches it; **Seen** turns the star off.

### 5.11 Party mode for the TV (1.10)

<p align="center"><img src="docs/screenshots/en-8-party.png" width="49%" alt="Party mode, Apple //e look"> <img src="docs/screenshots/fr-gs-party.png" width="49%" alt="Party mode, IIGS look"></p>

**📺 Party** (Disks tab, **Tools** menu) fills the screen with what the IIGS is playing right now: the box (or the title screen, or your photo), the name in big letters, whether the card is reading or saving, and how many times it was started. At the bottom, the most played games and the clock. With nothing playing, it shows your boxes one after another. Put a laptop or a smart TV's browser on `http://<NAS>:8272/#party` and it opens straight in that mode; the screen is kept awake where the browser allows it. **Esc** or **✕** goes back.


### 5.12 Disk of the day (1.11)

<p align="center"><img src="docs/screenshots/en-gs-daily.png" width="80%" alt="The disk of the day above the library"></p>

Above the library, CoED picks **one bootable disk the card has never started** (once they have all been played: one of the least played). It stays the same all day, with its box or title screen, year, publisher and genre. **Card** opens its card, **▶ Run here** runs it in the browser, **📲 Play on the Apple II** puts it in the *play next* list (5.15), **↻ Another** draws again, **✕** hides it until tomorrow.

**To discover something new (1.14).** Once your own disks have been shown, **↻ Another** goes on with titles you don't have yet: the bootable disks of your **CoGS Catalog Local** copy (already on the card, in *Browse Catalog Local*: nothing to import) and, mixed in, titles from the archives CoED has listed (What is the 2gs?, Asimov, Brutal Deluxe; only what the card can mount, as is or after CoED converts it). For those, **⇩ Import** fetches the disk into the library, **Its page** opens the title's page on What is the 2gs?, **☆** adds it to the wish list. About forty new ones a day, the same all day. Build an archive's list first (Archives tab) to get its titles here.

### 5.13 Game sheets: year, publisher, genre, manual (1.11)

<p align="center"><img src="docs/screenshots/en-gs-sheet.png" width="80%" alt="A disk card with its game sheet, manual and emulator captures"></p>

Each disk card gains a **Game sheet**. CoED fills in the **year**, **publisher** and **genre** by itself when it can, from the file name and from the Asimov file of the same name (Asimov often writes names the TOSEC way, *Title (1984)(Broderbund).dsk*, and sorts games by genre). A guessed value says *(guessed)*: correct it and **Save**, your value then wins.

**📖 Manual**: CoED also walks Asimov's `documentation/` folder (once, an admin clicks **Build it**, then weekly, same gentle pace as the images) and lists the PDF and text files whose name holds the game's name. The file name opens it on Asimov; **Keep on the NAS** downloads it into `cache/coed/manuals/` and links it to the disk, so it opens even when Asimov is slow. Outbound requests only.

### 5.14 📸 Captures in the emulator (1.11)

<p align="center"><img src="docs/screenshots/emu-capture.png" width="70%" alt="The capture button over the emulator"></p>

In **▶ Run here**, the **📸 Capture the screen** button sits in the bar at the top (bottom right when the emulator is in its own tab). One press keeps the emulator's screen as a PNG in the disk card (**Emulator captures**, the last 12) and, when the card has no picture of its own yet, makes it the card's picture. If it has one, CoED asks before replacing it (1.29.3). Floppies the CoGS card cannot mount (DOS 3.3, .woz...) have a card too, for their picture and notes. Under each one, **Photo** makes it the card's picture (the one the mosaic and party mode show), **✕** deletes it. The emulator files are not changed: CoED adds the button when it serves the page. A user account is needed (guests can look, not capture).

### 5.15 Play next, from the iPhone (1.11)

<p align="center"><img src="docs/screenshots/m-fr-iphone-next.png" width="32%" alt="The play next list on an iPhone"> <img src="docs/screenshots/en-gs-next.png" width="60%" alt="The play next window"></p>

The honest version first: **the card cannot be driven from outside**. It is the Apple II that chooses its disks, and CoED never opens anything on the network to try. What CoED can do is prepare the choice. **📲 Play next** (Disks tab, or **📲 Play on the Apple II** in a disk card or the disk of the day) puts up to 8 disks in a list. On your share, the card then shows a category called **> A JOUER** at the top: on the Apple II, **Browse Disks**, **Y**, **> A JOUER**, **Return** on the game. Pick from the sofa on the iPhone, start on the IIGS without searching.

The card reads the list of categories once per session: if **> A JOUER** does not show, pick the source again (key **7**) or restart the Apple II. Once used, the row stays, even empty, so it never goes missing.

### 5.16 Music for the IIGS: playlists and radio (1.11)

<p align="center"><img src="docs/screenshots/en-gs-music.png" width="49%" alt="Playlists and radio stations"> <img src="docs/screenshots/en-gs-playlist.png" width="49%" alt="Editing a playlist"></p>

**♫ Playlists & radio…** (Sound & Pictures tab). A **playlist** is a list of tracks from the NAS in the order you choose (tap a track to add it, ▲ ▼ to move it). Each one becomes a category of your share on the IIGS: **CoGS Config**, Browse Audio, **Y**, **PL** *name*, and the tracks come in your order (mark them and **Return** plays them in a row).

**Radio stations**: a name and a stream address (MP3, http or https). The card asks the share for its station list when you press **R** on the audio hub; ACIM answers an empty list, CoED answers yours. The NAS only hands out the list; the card tunes in to the station itself, straight from the internet. *Not yet tried on a real card: if a station will not play, try its `http://` address.*

### 5.17 The weekly wall (1.11)

<p align="center"><img src="docs/screenshots/en-gs-wall.png" width="80%" alt="The weekly wall"></p>

**🏆 Wall…** (Disks tab, **Tools** menu): who played what this week (or month). A **play** is the card starting a disk it had not read for 30 minutes; a **save** is the card writing to a disk again after 30 quiet minutes (a saved game, a score, a level). The most played games get 🥇 🥈 🥉, each card is listed with its plays and saves (an admin can **Name** it, "Living room IIGS"), and the latest events follow. Everything stays on the NAS, in `cache/coed/more.json`.

### 5.18 Brutal Deluxe archives (1.11)

<p align="center"><img src="docs/screenshots/en-gs-bdx.png" width="80%" alt="The Archives tab set to Brutal Deluxe"></p>

The **Archives** tab (formerly Asimov) has a switch: **Asimov** or **Brutal Deluxe**. Brutal Deluxe (brutaldeluxe.fr) keeps three big collections: **IIGS** (the GS collections), **France** (about 150 French publishers, one folder each) and **Underground** (about 100 crack and demo groups). It works exactly like Asimov: an admin clicks **Build the list** once, CoED walks the folders gently (outbound requests only, nothing on the NAS is opened), keeps the list in `cache/coed/brutaldeluxe.json` and walks again every week. The folder menu filters by collection (▸ France) or by one publisher or group; **Import** downloads into the folder you pick.


### 5.19 What is the 2gs? and the Apple II Documentation Project (1.13)

<p align="center"><img src="docs/screenshots/en-gs-w2gs.png" width="49%" alt="The Archives tab set to What is the 2gs?"> <img src="docs/screenshots/en-gs-a2doc.png" width="49%" alt="The Archives tab set to the Doc Project"></p>

Two more switches in the **Archives** tab:

* **What is the 2gs?** (whatisthe2gs.apple2.org.za) presents IIGS software one title at a time: year, publisher, box scan, often the manual as a PDF, and a **2image** archive (a `.zip` holding a `.2mg`, which CoED unpacks on import and the card mounts). CoED reads the category pages, then each title's page, one at a time with a pause (about 15 to 30 minutes the first time), and comes back weekly. The folder menu filters by Games, Applications or Educational, or one category. A disk imported from here gets its **year, publisher, genre and manual** in its game sheet by itself, a link to its page, and **Box as picture** downloads the box scan as the card's picture.
* **Doc Project**: the Apple II Documentation Project (on the mirrors.apple2.org.za mirror) gathers manuals, books, schematics and card notes. It publishes the list of all its files (`index.txt`), so CoED reads that one file instead of walking: about a minute. **Open** reads a document in the browser, from the mirror; the few disk images it holds can be imported. Manuals whose name holds one of your games' names also show in that game's sheet (5.13).

Same rules as Asimov: outbound requests only, nothing on the NAS is opened, the lists stay in `cache/coed/whatisthe2gs.json` and `cache/coed/a2docproject.json`.

### 5.20 Search everywhere (1.15)

<p align="center"><img src="docs/screenshots/fr-ii-everywhere.png" width="80%" alt="The Archives tab set to Everywhere"></p>

The first switch of the **Archives** tab, **🔎 Everywhere**, searches **every list at once**: Asimov, Brutal Deluxe, What is the 2gs?, the Doc Project and your **CoGS Catalog Local** copy. Type two letters or more; the **Source · folder** column says where each answer comes from, and the folder menu filters by source. Titles that start with your word come first. **Import** and **☆** work as usual, documents **Open** in the browser, and a CoGS Catalog Local title says **On the card** (it is already in *Browse Catalog Local*). **✓ already yours** marks a title your library already has.

The search only reads the lists already built on the NAS: nothing goes to the Internet while you type. A list that is not built yet is named above the results; open that archive's switch to build it.

### 5.21 ShrinkIt archives and "My copy" (1.16)

**ShrinkIt archives open by themselves.** A lot of Asimov and IIGS software comes as `.shk`, `.sdk` or `.bxy` (ShrinkIt, the Apple II's own zip). The card cannot read them, so CoED unpacks them on the NAS, wherever they come from (upload, drop, **From the web…**, **Import** in the Archives tab, a file copied into the library by hand), within seconds:

* an archived **disk** (a `.sdk`, or a "Disk" item in a `.shk`) becomes a `.po` again, block for block;
* archived **files** are put on a **new ProDOS disk** (`.po`, 140 KB, 800 KB or bigger as needed), with their folders, file types, aux types, dates and **resource forks**, so GS/OS sees them as ShrinkIt would have restored them. That disk does not boot by itself: mount it beside your system disk.

The archive goes to the trash. CoED reads LZW/1, LZW/2 (every ShrinkIt), deflate and bzip2 (NuLib2), in plain Python, nothing to install. An archive it cannot open stays in *Skipped* with the reason (CiderPress II is then the way). In the Archives tab these files now show **~** instead of ✗.

**My copy.** Disks in the shared library and in the CoGS Catalog Local are the same for everyone: a friend's saved game or high score lands on everyone's disk. **My copy** (the **More** menu of a selected disk, and a button on each CoGS Catalog Local row) copies the disk into **your personal folder** (or `Copies` for an account without one). On the card it is under **Y (Your source)**; the saves and scores the card writes there are yours alone. The share's **Writable** switch must be on for the card to save.

**Replacing a disk is safe.** The card keeps the blocks it has read in its flash cache, keyed on the file's date (the `Last-Modified` the share sends). CoED makes sure a disk replaced in place (upload over it, a version restored) always gets a new date, even within the same second, so the card fetches the new blocks instead of serving the old ones.

### 5.22 Which Apple II, troubleshooting, live activity (1.17)

**Which Apple II a disk is for.** CoED looks inside each disk and writes it after the name: **IIGS** (a GS/OS disk, or IIGS programs only), **8 bits** (ProDOS 8 with a program: every Apple II with enough memory, ][+ included) or **//e enh.** (ProDOS 2.0, which needs an enhanced //e, a IIc or a IIGS). A data disk shows nothing. The filter menu of the Disks tab has **For //e and ][+** and **IIGS only**: handy for friends with an 8-bit machine. It is read from the disk itself, so a game that needs 128 KB or a mouse is not caught; the CoGS Catalog Local tab already shows the machine a2cogs gives each title.

**If something goes wrong.** The first start guide (CoGS card tab) ends with the snags owners meet most, from the CoGS manual: no menu with M (a CFFA3000 takes that key, use C; on a //e or ][+ the card boots only from the highest disk-controller slot, or `PR#n`), Wi-Fi (2.4 GHz, no WPA3-only), a pause or a read error mid-boot (the share stopped answering: on a Synology, disk hibernation is the usual cause), IIGS titles on an 8-bit machine, `system error $0201`, disks that mount but do not show on the desktop, programs that want an Uthernet, and the Support Snapshot to send for help.

**Live activity.** Under the guide, a box shows what the card asks of the NAS, second by second: a bar chart of the last minute, throughput, requests per second, how long the **NAS** takes to answer (typical, worst one in twenty, max), the **card's pace** (the usual gap between two of its requests while loading), and the last requests. It then says which side looks slow: a NAS that took more than 2 seconds (disks waking up), or a NAS that answers at once while the card asks slowly (its Wi-Fi, or the Apple II itself). CoED only sees the NAS side: it cannot measure the card's Wi-Fi signal. Everything stays in memory; nothing is written to disk.

### 5.23 CoED on the Apple II itself: COED.SYSTEM (1.18)

<p align="center"><img src="docs/screenshots/en-a2-title.png" width="49%" alt="COED.SYSTEM title screen"> <img src="docs/screenshots/en-a2-menu.png" width="49%" alt="Menu"><br>
<img src="docs/screenshots/en-a2-list.png" width="49%" alt="Library"> <img src="docs/screenshots/en-a2-sheet.png" width="49%" alt="Game sheet"></p>

A real Apple II program, **COED.SYSTEM**, to browse CoED from the machine, no phone or computer needed: the library A to Z, folders, **your favorites**, **PLAY NEXT**, **game sheets** (year, publisher, genre, machine, times started, your note), the **disk of the day**, search, newest and most played. **Return** on "Start this disk" and the card boots the game right away. It runs on the **][+, //e and IIGS** (40 columns, uppercase on a ][+) and only shows each machine the disks it can start.

**Where to get it.** CoED puts a **"CoED Apple II.po"** floppy (140 KB) at the top of the library by itself: on the Apple II, Browse Disks, pick it, Return. For a **real 5.25" floppy**, **CoGS card** tab, **CoED on the Apple II** box, **Download the COED.po floppy**, then write it with ADTPro (or copy it to a Floppy Emu). It holds ProDOS 2.4.3, COED.SYSTEM, and COED.CFG with the NAS address. You need nothing for ProDOS: the first time, the NAS downloads the official ProDOS 2.4.3 floppy once from the ProDOS-8 project's own release repository on GitHub (a fixed version, checked by its SHA-256 fingerprint) and keeps it in its cache folder. If that download cannot happen, CoED takes ProDOS 2.4 from a disk of your library instead. If you delete it, CoED does not put it back.

**80 columns.** With an 80-column card (a //e with an extended card, a IIc, a IIGS), COED.SYSTEM switches to 80 columns after the title screen: a top bar with the **path** (Menu > Library > Sheet), a **framed window**, **numbered choices** (type <kbd>1</kbd> to <kbd>9</kbd> to jump straight to one), and lists in columns: title, year, publisher, machine, times started. The frames are MouseText on an enhanced //e, a IIc or a IIGS, plain characters on an unenhanced //e. With no 80-column card (or on a ][+), everything stays in 40 columns. The menu offers **40-column screen** to go back to 40, and the floppy remembers it.

**Demo without a card (1.23).** On an Apple II with no CoGS card (an Apple IIc, or before the card arrives), the title screen offers **D: see the demo**. The program then shows real CoED pages that the NAS wrote on the floppy when it made it (menu, library, folders, favorites, game sheets, disk of the day), in French or English, in 40 or 80 columns, with the same display code as with the card. Nothing starts and nothing changes: the pages are a snapshot of your library on the day the floppy was made, and a page that is not in the snapshot says it would come through the card.

**Readable bars and French accents (1.23.2, 1.23.3).** Tested on a real Apple IIc. With MouseText (enhanced //e, IIc, IIGS), the top and bottom rows are plain text, and the selection bar shows upper and lower case. Many French machines have a French character set, which draws `]` as `§`, `{` as `é`, `@` as `à`, and so on. So the pages never use those characters. In return, the menu has an **Accents** item (French only, //e and IIc). Turn it on if your Apple has the French set: à, ç, é, è and ù then show for real. Turn it off on a US set, where they would show as brackets. The choice is kept in `COED.CFG` (`ACC=1`). Upper-case letters keep no accent, because the set has none.

**edlib, for other ED programs (1.25).** The folder [edlib/](edlib/README.md) holds the small library that finds the CoGS card and talks to it and to CoED. It works from plain 6502 or from cc65 C. It also has the shared ED look (the `]CoED` header with its block, solid lines, French accents) and a ready-made card test, `COGSTEST.SYSTEM`, that another program such as DiagED-II can reuse.

**Title screens (1.28).** On a 128K Apple (an enhanced //e or a //e with an extended 80-column card, a IIc, a IIGS), a game's sheet has **See the title screen** when CoED has a picture for it (the one found by 1.27, or chosen on the disk card). The NAS turns it into a Hi-Res page, the Apple shows it in full screen, and any key brings the sheet back. The Hi-Res page is where COED.SYSTEM itself runs, so the picture goes through the auxiliary memory: the program steps aside for a moment and comes back intact. For that, the RAM disk /RAM is unplugged (it is empty after booting the COED floppy). The demo floppy carries up to three title screens, packed, so the demo shows them too. A ][+ or a 64K //e does not get the item.

**Real floppies (1.26).** The menu has a **Real floppies** item (and each sheet of a 140 KB or 800 KB disk has **Write to a real floppy**). Everything goes through the CoGS card, with no PC and no serial cable.

* **Write**: pick a disk of the library, then the drive. The Apple says what the floppy already in the drive holds and waits for your yes, because **everything on it is erased**. It writes track by track, reads back and compares. A blank 5.25" floppy is formatted first: press <kbd>F</kbd>. The list also shows **DOS 3.3** disks in .dsk or .do files, which the card cannot start but a real drive runs just fine.
* **Archive**: give a name (or keep the volume's), put the floppy in, and it lands in the library's **Disquettes** folder (inside your personal folder if your account has one): .po for ProDOS and other formats, .dsk for DOS 3.3. The Apple only reads it. An unreadable block is tried three times, then filled with zeros, and the disk's note lists the lost blocks.
* **Drives**: 5.25" (35 tracks, 16 sectors) and 800 KB 3.5". Hard disks, the RAM disk and the card's own disks are never offered. A **guest** account can write a floppy, but not archive one.
* **Limits**: copy-protected floppies and 13-sector ones cannot be read this way. It needs the card, so not an Apple IIc. Make the COED floppy again (it becomes 1.1): an older one does not have this item. Checked in an emulator, formatting included (every byte to the exact cycle), **not yet with a real drive or a real card**: start with a floppy you do not care about.

**Card rules (1.21.1).** COED.SYSTEM follows the official [CoGS SDK](https://github.com/rperissi/cogs-sdk) (1.0, MIT) for everything it says to the card. It finds the card with the SDK's presence check (on a IIGS, set the slot to **Your Card** in the Control Panel). Before anything else it checks that nothing is playing in the background (stop the radio or music first), that the card does HTTP, and that its firmware is **1.32 or later** (otherwise it asks you to update the card from its own menu). If a reply gets lost, **Try again** resynchronizes the card the way the Technical Reference describes, without resetting it. Starting a disk changes what the card keeps in its drive 1, as Browse Disks does, so COED.SYSTEM now says so and waits for **Yes, start**.

<p align="center"><img src="docs/screenshots/en-a2-80-list.png" width="49%" alt="Library in 80 columns"> <img src="docs/screenshots/en-a2-80-sheet.png" width="49%" alt="Sheet in 80 columns"></p>

**With accounts.** In the same box, everyone makes an **Apple II code** (4 to 8 digits). On the Apple, type your account name and this code, once: the floppy keeps a token in COED.CFG (on a write-protected floppy you type it each time). Changing or removing the code signs the Apple out. With no account, the Apple gets straight in, like the console, from the local network only.

**Keys.** <kbd>↑</kbd> <kbd>↓</kbd> move the bar (on a ][+: <kbd>←</kbd> <kbd>→</kbd>), <kbd>Return</kbd> opens, <kbd>Esc</kbd> goes back. On a sheet: <kbd>S</kbd> starts, <kbd>F</kbd> favorite, <kbd>N</kbd> PLAY NEXT. In a list: <kbd>N</kbd> and <kbd>P</kbd> change page. Disk of the day: <kbd>A</kbd> offers another one.

**How it works.** COED.SYSTEM is a small screen terminal: it asks for `/a2/…` pages on ACIM's port, through the CoGS card (one HTTP command that keeps the answer on the card, then reads it in pieces), and CoED makes them as a few lines of text. So every feature lives on the NAS: **a new CoED brings new pages without a new floppy**. The program finds the NAS in COED.CFG, else in the card's catalog source, else it asks for the address. Starting a game puts its address in the card's drive 1, as Browse does: to come back to CoED, boot the COED floppy again (or pick it from the card's Recent list). Sources (cc65) are in [`a2/`](a2/).

**Honest limits.** Tested in a 6502 emulator with a software model of the card, not on a real CoGS card yet. No import from Asimov and the other online archives (the console does that), no box covers on screen, and an account's favorites are that account's.

### 5.24 Real-card check, .woz / .nib, file viewer, editing a disk, settings (1.19)

**Check with the real card.** The **CoGS card** tab has a list of 14 things CoED does with the card: the card talks to the NAS, reads the disk categories, boots a disk, writes to a disk, shows **> PLAY NEXT**, sound categories, a **PL** playlist, a track played, CoED's stations, pictures, the CoGS Catalog Local, the files folder, COED.SYSTEM, CoED on the IIGS. Each line ticks by itself the first time a **real** card does it (CoED only counts requests that say "CoGS" in their User-Agent, so a computer or an emulator does not tick anything), with the date and how many times. Under each open line, one sentence says how to try it on the Apple. So the day the card arrives, you just use it, and the list shows what works and what has not been tried. **Clear all** starts it over.

**.woz and .nib floppies.** A WOZ (Applesauce) or NIB file keeps the raw magnetic track, not blocks, so the card cannot mount it. When it is a plain, **unprotected 16-sector ProDOS** floppy, CoED now reads it back sector by sector (address field, data field, 6-and-2 decoding, checksums) and writes a .po beside it, within seconds; the original goes to the trash. Everything else stays where it was, under **Skipped**, with the reason: **copy-protected or damaged** (with how many of the 560 sectors could not be read), **DOS 3.3** (read without error, but the card does not start DOS 3.3), **DOS 3.2** (13 sectors), or **not a ProDOS disk** (a game's own format). ▶ Run here can often run those anyway. Import from the web and Asimov now take .woz and .nib too. The decoder was checked against the nibble encoder of the apple2js emulator, not yet on real Applesauce files.

**Reading a file in Catalog.** In **Catalog**, click a file: an Applesoft program is **listed** like `LIST`, a text file is shown, a hi-res (HGR, 8 KB) or Super Hi-Res (32 KB, PackBytes-packed `$C0` too) picture is **drawn**, anything else is shown in hex (the first 4 KB). **Download** gets the file itself.

**Changing a disk.** Still in **Catalog**: **Add a file…** copies a file from your computer into the open folder of the disk (a .txt becomes a ProDOS TXT with Apple line ends, a .jpg / .png photo becomes a Super Hi-Res picture, a CiderPress-style name `NAME#TTAAAA` keeps its exact type, `#TTAAAAr` writes a resource fork), **New folder…** makes one, and **✕** deletes a file or an empty folder. Before each change CoED keeps a **version** of the disk (disk card, Versions), and it refuses while the card uses that disk (a write in the last two minutes, a read in the last 30 seconds). Users only change the disks in their own folder; guests only read.

**Check and repair a disk.** **Check** in Catalog walks the whole volume: every folder, every file's blocks, the free-block map. Serious problems (two files sharing a block, a pointer past the end of the volume, a broken folder chain) are **shown, not repaired**: guessing would lose data, so it tells you to copy the files that matter first or to open the disk in CiderPress II. Safe problems are offered for **Repair**: blocks in use but marked free (ProDOS could write over them), blocks marked used that nothing owns, wrong block or file counts, a wrong parent link. A version is kept first.

**Back up the settings.** In the **Backup…** window (Disks tab), **Download the settings** gives a small .zip with what makes your CoED yours: accounts, notes and favorites, game sheets, PLAY NEXT, playlists and stations, wishes, the backup choice, the card seen, COED.SYSTEM's state, captures and title screens, and the library's ACIM settings. Not the disks themselves (the backup and Hyper Backup take care of those). **Restore settings…** puts such a file back (admins only): CoED checks every name in it first, keeps the current settings as `settings-before-restore.zip`, then restarts. When the automatic backup is on, it also keeps a copy of the settings in the backup folder each time they change.

### 5.25 The Modern look, for work (1.20)

The //e green screen and the IIGS Finder are fun, but after an hour of sorting disks they get tiring, and the pixel font is not always easy to read. **Modern** is a third look made for that: the system font of your computer or iPhone, real contrast, roomy spacing, windows as clean cards, a clear blue for the selected tab and the main button. It is **light or dark like the device** (it follows the dark mode setting of macOS, Windows, iOS or iPadOS), and it works on the iPhone and the iPad like the other two.

To choose it, click **//e**, **IIGS** or **Aa** at the top right (or the logo at the top left): the **Look** window shows the three with a small preview. Click one and it applies at once. The choice is kept in the browser, so each computer, iPhone or iPad keeps its own: Modern on the Mac you work on, the IIGS Finder on the iPad by the Apple II, for example. Nothing changes on the card or on the NAS. The //e (with its GREEN / AMBER / WHITE phosphor) and the IIGS looks are still there, unchanged.

<img src="docs/screenshots/en-pro-lib.png" width="49%" alt="Modern look, the Disks tab"> <img src="docs/screenshots/en-pro-dark-lib.png" width="49%" alt="Modern look, dark">
<img src="docs/screenshots/en-pro-looks.png" width="49%" alt="The Look window"> <img src="docs/screenshots/m-en-iphone-pro-lib.png" width="24%" alt="Modern look on an iPhone">

### 5.26 The Apple ///: iii folder, WORK disk, catalog and look (1.21)

The same CoGS card now boots **SOS on an Apple ///** (see [a2cogs.com/iii](https://a2cogs.com/iii/)): a catalog of more than 500 programs, a network clock, writable disks on the NAS, the CoGS Web browser. On the Apple ///, **Browse Disks > Your source** shows the disks in a folder of the share named **`iii`**, and the card's guide suggests making a blank **WORK** volume there for your files. CoED takes care of it:

* **Apple ///… button** (Disks tab): tells whether the `iii` folder and the `/WORK` disk exist, and how many SOS disks are astray elsewhere. **Get ready for the Apple ///** makes the folder and a blank WORK (5 MB like a ProFile by default, or 140K, 800K, 10 or 32 MB). **Move the SOS disks into iii** gathers the ones left elsewhere (cards, notes and favorites follow).
* **SOS disks recognized**: a disk with `SOS.KERNEL` (and no `PRODOS`) carries the **Apple ///** tag in the list, and the **Apple ///** filter shows them alone. SOS and ProDOS share the same disk layout: Catalog, the viewer, the check and adding files also work on a SOS disk, with the SOS file types (BA3 = Business BASIC program, DA3, PCD, PTX, SOS…).
* **Booting**: ACIM only marks ProDOS disks as bootable. CoED adds the Apple /// rule: a disk in the `iii` folder with `SOS.KERNEL` and `SOS.INTERP` is announced **B** to the card. Outside `iii`, nothing changes for the Apple II. COED.SYSTEM, on the Apple II, says a SOS disk is not for it and does not offer to boot it.
* **Apple /// catalog** (Disks tab, **+ Add** > **apple3.org…**, or Archives tab, **Apple /// (apple3.org)** button; an admin's first visit reads the list, about a minute): the **Washington Apple Pi** disk library kept by apple3.org, by category, with each disk's title and description. **Import** puts the disk in `iii` (made if needed); DOS-order `.dsk` files become `.po` by themselves; a two-sided disk comes as two files. It is in **🔎 Everywhere** too.
* **Apple /// look**: in the **Look** window, next to Modern, //e and IIGS. Modern's layout, just as readable, in Apple /// colors: putty case, a menu bar brown like the keyboard, Monitor /// green for accents and the log, window titles in the card's font. Light or dark like the device. Modern and the other looks do not change.

On the Apple ///: with Rob Justice's **SOSHDBoot** ROM the card boots by itself; with the original ROM, keep the **CoGS startup floppy** in the internal drive. In the CoGS menu: **3** Browse Disks, **Y** Your source, a disk, **Return** twice. To save, **2** puts WORK on D2: your files go to `/WORK/…`, on the NAS.

Honest limits: nothing has been tried on a real Apple /// yet (the card itself is still being validated there). Reading apple3.org was checked on the real site on December 26, 2026 (282 disks, 566 images), since 1.30.1: before that, titles were often wrong. Disks the site gives no title keep their number (AWZ-02). If the list stays empty, the tab's error message says why.

<img src="docs/screenshots/en-iii-lib.png" width="49%" alt="Apple /// look, the Disks tab"> <img src="docs/screenshots/en-iii-dark-lib.png" width="49%" alt="Apple /// look, dark">
<img src="docs/screenshots/en-iii-setup.png" width="49%" alt="The Apple /// window"> <img src="docs/screenshots/en-iii-catalog.png" width="49%" alt="The Apple /// catalog">

### 5.27 CoED on the IIGS, in Super Hi-Res with the mouse (1.22)

<p align="center"><img src="docs/screenshots/en-iigs-title.png" width="49%" alt="Title screen"> <img src="docs/screenshots/en-iigs-home.png" width="49%" alt="Home and the disk of the day"><br>
<img src="docs/screenshots/en-iigs-list.png" width="49%" alt="Library with a preview"> <img src="docs/screenshots/en-iigs-sheet.png" width="49%" alt="A disk's sheet"></p>

The same CoED as COED.SYSTEM (5.23), drawn for the IIGS: menu bar, windows, buttons, **box covers in color**. **Home** shows the disk of the day. **Disks**, **Favorites**, **Play next** and **Search** open lists, and the cover of the chosen disk shows on the right as soon as the selection rests. The sheet has **Start**, **Favorite**, **Play next** and **Picture**, which shows the cover full screen. Folders, newest and most played are on Home.

**Where to find it.** CoED puts **"CoED IIGS.po"** (800 KB) at the top of the library: Browse Disks, pick it, Return. The **CoGS card** tab also offers it as a download, for a real 3.5" floppy. It boots by itself, without GS/OS, and also starts from the Finder. If you delete it from the library, CoED does not put it back. When CoED remakes the disk for a new version, your sign-in and language stay.

**Mouse.** One click in a list picks a disk, a second click opens its sheet. Menus and buttons take a single click.

**Keyboard.** The arrows move the selection, <kbd>Return</kbd> opens, <kbd>Esc</kbd> goes back. In a list, <kbd>←</kbd> and <kbd>→</kbd> change page. On a sheet: <kbd>S</kbd> starts, <kbd>F</kbd> favorite, <kbd>N</kbd> Play next, <kbd>P</kbd> picture, <kbd>R</kbd> real floppy. <kbd>/</kbd> searches.

**Real floppies (1.29).** Like COED.SYSTEM (5.23), with windows and the mouse. Home has a **Real floppies** line, and the sheet of a 140 KB or 800 KB disk has a **Real floppy** button.

<p align="center"><img src="docs/screenshots/en-iigs-floppies.png" width="49%" alt="The real floppies menu"> <img src="docs/screenshots/en-iigs-writing.png" width="49%" alt="A 3.5-inch floppy being written"></p>

* **Write**: pick the disk, then the drive. CoED says what the floppy in it holds and waits for your word, because **everything on it is erased**; the button chosen in advance is **Cancel**. **Write** keeps the formatting, **Format, write** redoes it (needed for a blank floppy). Every block is read back and compared: a green mark means checked. The list also has the **DOS 3.3** disks.
* **Archive**: the floppy is only read, and lands in the library's **Disquettes** folder, under the name you give or its volume name. A red mark shows unreadable blocks, replaced by zeros; the disk's note lists them.
* **Drives**: 5.25" and 800 KB 3.5", in slot 5, 6 or elsewhere. Hard disks, the RAM disk and the card's own disks are never offered. <kbd>Esc</kbd> or a click on **Stop** interrupts.
* It takes the CoED IIGS disk of 1.29: the one in the library is remade by itself, a copy on a real floppy must be written again. Start with a floppy you do not care about: none of this has run with a real drive yet.

**The pictures.** CoED takes the picture chosen on the disk card, else the box cover from the a2cogs catalog, else the picture found on the disk or online (5.5), else it draws a floppy. The NAS prepares each picture once and keeps it in its cache.

**With accounts**, it is the same **Apple II code** as COED.SYSTEM (5.23). The card needs firmware **1.32 or later**. Starting a game puts its address in the card's drive 1: to come back to CoED, boot its disk again.

**Honest limits.** Tested in a 65816 emulator with a software model of the IIGS and of the card, **not yet on a real IIGS or with a real card**. No music, no import from the IIGS (the console does that). Sources are in [`gs/`](gs/).

### 5.28 Weather, news and messages on the Apple II (1.25)

<p align="center"><img src="docs/screenshots/en-a2-weather.png" width="49%" alt="Weather in 80 columns"> <img src="docs/screenshots/en-a2-news.png" width="49%" alt="News titles in 40 columns"><br>
<img src="docs/screenshots/en-iigs-weather.png" width="49%" alt="Weather on the IIGS"> <img src="docs/screenshots/en-iigs-messages.png" width="49%" alt="Messages on the IIGS"></p>

The menu of COED.SYSTEM (5.23) and the IIGS home screen (5.27) have a **Weather, news, messages** line. The NAS fetches the information over HTTPS, the Apple II shows it. Nothing to redo on the floppy.

* **Weather**: the weather now, seven days, then hour by hour. The temperature also shows at the top of the menu.
* **News**: up to six sources, with the first 40 titles of each. <kbd>Return</kbd> opens the summary, <kbd>N</kbd> and <kbd>P</kbd> go from one article to the next (the arrows on the IIGS).
* **Messages**: a small shared board. Write in the console or on the Apple II (one line, 60 characters at most), and everyone sees it. The last 40 are kept.

**Set it once.** **CoGS card** tab, **Weather, news and messages** box: type your town and pick it in the list, then add sources (franceinfo, Le Monde, A2Central, or the address of any RSS or Atom feed). With accounts, only an admin changes the town and the sources; a guest reads messages but cannot write any.

**What leaves the NAS.** Nothing until you set it up. After that, CoED only asks when somebody opens a page, and at most once per half hour and per source. [Open-Meteo.com](https://open-meteo.com/) (free for non-commercial use, no account, no key) receives the town's coordinates to about a kilometer. News sites see one read of their feed. Messages never leave your network.

**The demo without a card** also holds the weather and the first five titles of each source, as they were when the floppy was made, so it names your town. The messages are not on it.

**Honest limits.** Only the title and the summary the site publishes are shown, not the whole article. Tested with local stand-ins for Open-Meteo and the feeds, not yet with a real card.

---

## 6. Accounts and roles

| Role | Can do |
|:--|:--|
| **Admin** | Everything: accounts, sharing on/off, Writable, categories, rename, move, delete, trash, Catalog Local jobs, picture reconversion. |
| **User** | Browse, download, play, view, CATALOG, plus **add**: upload, create a blank disk, snapshot, new folder. Cannot delete or overwrite. |
| **Guest** | Browse, download, play, view and CATALOG only. |

* Passwords are stored salted and hashed (PBKDF2-SHA256, 200,000 rounds) in `cache/coed/users.json`, never in clear.
* Sessions last 30 days. Changing a password logs out that account everywhere.
* After 8 wrong passwords from one address, logins from it pause for 5 minutes.
* Forgot the only admin password? Stop the project, delete `cache/coed/users.json`, start again: CoED is back to "no account, LAN only".
* `COED_ADMIN=name:password` in `docker-compose.yml` creates a first admin automatically when there is no account yet.

![Accounts](docs/screenshots/en-gs-users.png)

---

## 7. Letting friends in from far away (remote access)

Friends in another city (or another country) can use CoED to browse your library, download disks, listen to the music, or drop disks in for you. **Their own CoGS card cannot boot from your share over the internet**: the share is built for a home network. Their card keeps using a2cogs.com or a share at their place.

**Golden rules**

* Create accounts **before** opening anything. With no account, CoED refuses every visitor from outside your network, even through a proxy.
* Give friends the **User** or **Guest** role, not Admin.
* **Never** forward port **8271** (ACIM) on your router. Only CoED's console, and only through HTTPS or a private network.

### Option A (recommended): Tailscale, nothing to open on your router

[Tailscale](https://tailscale.com/) builds a small encrypted private network between your devices and your friends' devices.

1. On the NAS: **Package Center** > search **Tailscale** > Install > Open > sign in.
2. In the Tailscale admin page, find your NAS and use **Share** to invite your friends by email (they keep their own Tailscale account; they only see that one machine).
3. Your friends install Tailscale on their computer, accept the invitation, and open `http://NAS-NAME:8272/` (the name or the `100.x.y.z` address shown in Tailscale).

Nothing is exposed to the internet, and the traffic is encrypted end to end.

### Option B: HTTPS reverse proxy on the NAS (a real web address)

For a public address such as `https://coed.yourname.synology.me`:

1. **A name**: Control Panel > **External Access** > **DDNS** > Add > Synology > `yourname.synology.me`.
2. **A certificate**: Control Panel > **Security** > **Certificate** > Add > *Get a certificate from Let's Encrypt*, domain `coed.yourname.synology.me` (or the DDNS name).
3. **The proxy**: Control Panel > **Login Portal** > **Advanced** > **Reverse Proxy** > Create:
   * Source: protocol **HTTPS**, hostname `coed.yourname.synology.me`, port **443**, enable HSTS.
   * Destination: protocol **HTTP**, hostname `localhost`, port **8272**.
4. Back in **Certificate** > **Settings**, give that reverse proxy entry the Let's Encrypt certificate.
5. On your router, forward TCP **443** to the NAS (and **80** only if Let's Encrypt asks for it during renewal).
6. Firewall (Control Panel > Security > Firewall): allow 443 from everywhere, 8271 and 8272 **from your local network only**.

CoED understands the proxy: it reads the visitor's real address from `X-Forwarded-For` and marks its login cookie *Secure* when the proxy says HTTPS.

---

## 8. A tour of every screen

Each screen opens with a short explanation (the `? TIPS` button hides them once you know the way). Top right: **Aa / //e / IIGS** opens the **Look** window (Modern, Apple ///, Apple //e or IIGS, see 5.25 and 5.26), **GREEN / AMBER / WHITE** phosphor in the //e look, **FR / EN**.

| | |
|:--:|:--:|
| ![Login](docs/screenshots/login.png) **Login** | ![CATALOG](docs/screenshots/en-8-catalog.png) **CATALOG of a disk** |
| ![Categories](docs/screenshots/en-8-cat.png) **Categories and card preview** | ![Categories IIGS](docs/screenshots/en-gs-cat.png) **Same, IIGS look** |
| ![Sound and pictures](docs/screenshots/en-gs-media.png) **Sound & Pictures** | ![Picture](docs/screenshots/en-gs-picture.png) **Super Hi-Res preview and reconversion** |
| ![Catalog Local](docs/screenshots/en-8-local.png) **CoGS Catalog Local R/W** | ![Log](docs/screenshots/en-8-log.png) **Live log and cards seen** |
| ![files](docs/screenshots/en-8-files.png) **The files folder** | ![Card](docs/screenshots/en-gs-card.png) **Pointing the card at the share** |

**Disks.** Left: your folders, with the `][` chip on categories (click it to switch). Right: the items, sortable by clicking a column title. Click an item: **Run here** and **Card** sit beside its name, everything else (Catalog, Download, Snapshot, My copy, Rename, Move, trash) is under **More**, or on a right click, on a disk as on a folder. At the top, **+ Add** creates and imports, **Tools** tidies, backs up and reopens the trash (since 1.30; each action had its own button before). Double-click a disk for its card, a track to play, a picture to view. Drag files from your computer onto the list or a folder. *Snapshot* makes `Name 2026-12-09 14.30.05.po` next to the original. *Trash* keeps deleted items until you empty it.

**Categories.** The table is what the card shows under **Y**: key, folder, label (30 characters), counts (I disks, A audio, P pictures). ▲ ▼ reorder, × removes, *Add* brings any folder, even a nested one. The card shows 12 rows; extra ones are dimmed. *Save* writes ACIM's `.cim-text.cfg`. The black screen on the right is a preview of the card's 40-column page.

**Sound & Pictures.** Converted tracks with their length, *Play* (8-bit PCM at 21,973 Hz, the real thing), *Original* to download the source file. Pictures as thumbnails; click one to see it at IIGS resolution and convert it again with sliders.

**files/.** Documents only, 4 MB max each, with the 15-character ProDOS name the Apple sees in brackets.

**Catalog Local.** The first *Download* takes about 2 GB and can be stopped and resumed. *Sync* fetches new and changed titles and never touches **\*** Yours (Local) disks. **!** means a newer version exists on a2cogs (yours is kept until you *Reset* it). **+** marks disks you added yourself.

**Log.** Amber lines are writes and web actions (with the account name), red lines are errors. Below: every card that talked to the share.

---

## 9. Troubleshooting

**"Bind mount failed: … does not exist" when creating the project**
The left part of a `volumes:` line does not match a real folder. Check it with File Station > right-click > Properties > *Location*, copy it exactly (case matters, `/volume1/Retro` ≠ `/volume1/retro`), create the folder if it does not exist, then Project > `coed` > **Build** again. If the missing folder is `/volume1/docker/acim/cache`, you deleted the old ACIM project folder: see the warning in [4.6](#46-coming-from-the-acim-kit).

**The update does not show (no "v1.x" beside the logo, no "From the web…" button)**
The container still runs the old image. Check, in this order:
1. File Station > `docker/coed/coed/`: it must hold `VERSION` (open it: it gives the expected number) and `extras.py`. If there is a `docker/coed/coed/coed/` folder, the ZIP was unpacked one level too deep: move its content back up.
2. Container Manager > **Project** > `coed` > **Stop**; **Image** > delete `coed:local`; **Project** > `coed` > **Build**.
3. In the **Log**, the start line must read `CoED 1.x: control panel on …`. With no number, it is a version older than 1.3.1.
4. In the browser, reload with Ctrl+F5 (Cmd+Shift+R on a Mac).

**"port is already allocated" / CoED log says "cannot listen on port"**
Another container (often the old `acim` project) or a DSM service already uses 8271 or 8272. Stop the old project, or change `COGS_PORT` / `COED_PORT`.

**The card's S scan does not find the NAS**
Bonjour needs `network_mode: host` (already set) and UDP 5353 allowed by the DSM firewall. Otherwise type the address shown in the CoGS card tab with **D** on the card's Image/Audio Source page.

**`http://NAS:8272/` does not open**
Check the container is running and its log shows `control panel on`. With the DSM firewall on, allow TCP 8272 from your local network.

**"LAN only" error**
No account exists yet and you are coming from outside your home network (or through a proxy). Create an admin account from home first.

**A file I copied with File Station or SMB does not appear**
ACIM rescans every 3 seconds. Check the extension (`.po`, `.2mg`, `.hdv`) and look under the *Skipped* filter: it tells you why a file is ignored.

**I replaced a disk and the card still sees the old one**
Same name and same size: the card may serve cached blocks. Power it off for a while, or use another name.

**Files created by CoED belong to root and I cannot edit them over SMB**
Set `COED_OWNER=1026:100` (your user id and group; over SSH `id yourname` shows them) in the `environment:` list.

**Pictures or music stay "waiting for conversion"**
They convert one at a time in the background; the status bar shows *Converting:*. A file that fails is listed under *Skipped*. Very large files take longer on a small NAS.

---

## 10. Updating, other machines, settings reference

**Update CoED from the console (1.12).** Click the version number beside the logo (or the **★ CoED x.y available** note): the **Update CoED** window says which version runs and which is the latest on GitHub, with what changes.

<p align="center"><img src="docs/screenshots/en-gs-update.png" width="80%" alt="The Update CoED window"></p>

**Update to x.y** (admins only) makes the NAS fetch the new CoED from GitHub itself, over HTTPS: an outbound request, like the daily check, so nothing is opened to the outside and no Docker socket is used. What to fetch is written in `coed/MANIFEST.json`: the version, the exact git commit, and a SHA-256 fingerprint for every file. Every file is checked; one mismatch and nothing changes. The checked copy goes to `cache/coed/app/<version>/` and CoED restarts by itself in a few seconds (the container keeps running; your disks, accounts and settings do not move). The new version is *on trial* until its console answers: if it fails to start, CoED goes back to the previous one by itself and the window says so. **Back to …** undoes an update by hand. The last 3 downloaded versions are kept.

What still needs the manual method below: a version whose manifest asks for a newer Docker image (`image_rev`, raised when the Dockerfile changes) or another ACIM (`acim_ref`). The window then says "install it by hand" instead of offering the button. A CoED installed before 1.12 also has no button yet: install 1.12 by hand once. `COED_SELFUPDATE=0` turns the feature off; a rebuilt image with a newer CoED always wins over an older downloaded one.

**Update CoED and ACIM by hand**: download the new ZIP, replace the files in `docker/coed` (keep `cache/` and your `docker-compose.yml`), then Container Manager > **Project** > `coed` > **Action** > **Stop**, **Image** > delete `coed:local`, **Project** > `coed` > **Build**.

**Which ACIM do I get? A pinned one.** The Dockerfile does not take "whatever is on GitHub today". It names one exact version of ACIM (a *commit*, the long code after `ACIM_REF=`) and the SHA-256 fingerprint of each file. Why:

* the same ZIP always builds the same thing, today or in a year;
* if ACIM changes in a way CoED does not know yet, nothing breaks behind your back;
* if a downloaded file is not exactly the expected one (cut download, tampered copy), the build stops with `sha256sum: WARNING` instead of running it.

Pinned today: ACIM 0.7, commit `d2a3a96` (CoED 1.29.1). CoED also runs with ACIM 0.5, the one in images built before: "Update now" keeps working there, and only a rebuild brings ACIM 0.7. What 0.7 adds (a disk made from a folder of pictures, a folder tree that is remembered) is in ACIM's own text screen, which CoED does not show; what the card reads does not change.

**Being told when there is something new.** Once a day CoED asks GitHub whether a newer ACIM or a newer CoED exists, and a2cogs.com whether newer card firmware or catalog titles exist (section 5.4). Admins then see a discreet **★** note in the status bar (click it to come here). Nothing is downloaded or installed by itself. Turn it off with `COED_UPDATE_CHECK=0`.

**Moving to a newer ACIM yourself** (on any computer with `git`, `curl` and `sh`):

```sh
sh tools/bump-acim.sh          # pins the latest ACIM, rewrites the 3 ARG lines of the Dockerfile
sh tools/bump-acim.sh <sha>    # or a commit you choose
```

Read what changed first on [github.com/rperissi/acim/commits](https://github.com/rperissi/acim/commits/main), then rebuild as above. Changing only `ACIM_REF` by hand is not enough, on purpose: the fingerprint check would fail. Use the script.

**Other Docker hosts** (Raspberry Pi, Linux, Unraid…): `docker compose up -d --build` in the folder, after editing the volumes.

**Without Docker**: Python 3.8+, then
```sh
curl -O https://raw.githubusercontent.com/rperissi/acim/d2a3a9612fd20724254387225828e6cd38598190/cim.py
curl -O https://raw.githubusercontent.com/rperissi/acim/d2a3a9612fd20724254387225828e6cd38598190/img2shr.py
ACIM_DIR=. COED_DATA=./coed-data python3 coed/run.py --headless --name "CoGS" "/path/to/Disk Images"
```
(`ffmpeg`, and `pip install pillow numpy`, for conversions.)

**Environment variables**

| Variable | Default | Meaning |
|:--|:--|:--|
| `COGS_NAME` | `CoGS NAS` | Name the card shows when it scans (Bonjour). |
| `COGS_PORT` | `8271` | ACIM share port, for the card. LAN only. |
| `COGS_EXTRA` | | Extra ACIM options, e.g. `--read-only`, `--no-auto-sync`, `--local-download`. |
| `COGS_IP` | auto | Force the announced address when the NAS has several networks. |
| `COED_PORT` | `8272` | CoED console port. `0` disables CoED. |
| `COED_ADMIN` | | `name:password`: creates a first admin if there is no account. |
| `COED_NAME` | `CoED` | Name shown in the console. |
| `COED_DATA` | `/cache/coed` | Accounts and session key. |
| `COED_UPDATE_CHECK` | `1` | `0`: never ask GitHub about new versions. |
| `COED_AUTO_CONVERT` | `1` | `0`: do not turn DOS-order `.dsk` / `.do` holding ProDOS into `.po` by themselves. |
| `COED_VERSIONS` | `7` | Versions kept per disk before the card's first write of the day. `0`: none. |
| `COED_IMPORT_MAX_MB` | `200` | Largest file *From the web* accepts. |
| `COED_EMU` (build argument) | `1` | `0`: build the image without the ▶ Run here emulator. |
| `COED_IMPORT_LAN` | | `1`: also allow imports from addresses on your own network. |
| `COED_ASIMOV_URL` | Asimov mirror | Where the Archives tab walks (`…/images/`). `COED_ASIMOV_REFRESH=0`: no weekly walk. |
| `COED_SELFUPDATE` | `1` | `0`: no **Update now** from the console, only the image's CoED runs. |
| `COED_W2GS_URL`, `COED_A2DOC_URL`, `COED_A3_URL` | the sites | Where the What is the 2gs?, Doc Project and Apple /// (apple3.org) lists are read. |
| `COED_BDX_URL` | `https://brutaldeluxe.fr/products/` | Where the Brutal Deluxe walk starts (`gs/`, `france/`, `underground/` under it). |
| `COED_OWNER` | | `uid:gid` given to files CoED creates. |
| `TZ` | | Time zone for the log. |

---

## 11. How it works inside

* `coed/run.py` imports the official, **unmodified** `cim.py`, starts the CoED web server in a thread, then hands over to ACIM's own `main()`. One process, one library, one settings file, one log.
* Every action goes through ACIM's own objects: `Library.set_writable`, `HubConfig`, `LocalCatalog.start/stop/remove`, `rescan`… so CoED can never disagree with ACIM.
* CoED adds what ACIM does not have: a ProDOS reader and formatter (`coed/prodos.py`), uploads, trash, snapshots, accounts (`coed/auth.py`), and a JSON API used by the page.
* The page is plain HTML, CSS and JavaScript with no external resource: it works with no internet access. (The ▶ Run here emulator page fetches its button icons from a font site; without internet they are just missing.) Super Hi-Res pictures and PCM audio are decoded in the browser.
* `coed/extras.py` holds what came in 1.3: DOS-order detection and conversion, imports from the web, versions (hooked just before ACIM handles a card's PUT), the *Now on the IIGS* list, and disk cards (notes, favorites and screenshots in `cache/coed/disks.json` and `cache/coed/shots/`).
* `coed/more.py` (1.11): disk of the day, game sheets and manuals, emulator captures, the *play next* list, playlists and stations (CoED adds virtual categories to ACIM's catalog pages and answers the card's station list, without touching `cim.py`), and the weekly wall. `coed/bdx.py`: the Brutal Deluxe walk, reusing the Asimov one.
* `coed/selfupdate.py` (1.12): **Update now**. Fetches the files named in `coed/MANIFEST.json` (made by `tools/mkmanifest.py` at each release; the files are fetched from the exact commit it names), checks each SHA-256, and hands over to `run.py`, which picks the code to run and rolls back a version that does not start.
* `coed/mame.py`, `coed/static/mame.html`, `coed/static/mame.js` (1.31): the IIGS and Apple /// of ▶ Run here: the one-time download, its checks, and the page that starts MAME with the disk.
* `coed/sources.py` (1.13): What is the 2gs? (category pages, then one page per title) and the Apple II Documentation Project (its `index.txt`), shown in the Archives tab and used by the game sheets.
* `coed/bulletin.py` (1.25): the weather (Open-Meteo), RSS and Atom feeds, the messages, and their pages for both Apple II programs. Settings in `cache/coed/bulletin.json`.
* The pixel font is built by `tools/mkfont.py` from the Adafruit GFX classic 5×7 glyphs, with French accents.
* Standard library only on the Python side (ACIM's converters need ffmpeg, Pillow and numpy, installed by the Dockerfile).

* **The ED family.** CoED shares its look with the author's other apps: the `]` prompt, the name in pixels, the two letters **ED** in the six stripes, a block cursor, and a small "by Emmanuel D." in a corner (on the Apple II and IIGS programs, "(c) Emmanuel D.", like other Apple II software). The Apple II and IIGS programs end their top bar with the same `]CoED` and block cursor as the title screen. ED is the author's initials. Colors, font, logo generator and the README skeleton are in **[docs/BRAND.md](docs/BRAND.md)**.

---

## 12. Credits and licenses

* **CoED**: MIT License, see [LICENSE](LICENSE).
* **ACIM** (`cim.py`, `img2shr.py`) by Rob Perissi, MIT License, [github.com/rperissi/acim](https://github.com/rperissi/acim). Not included in this repository: the Dockerfile downloads it at build time.
* **CoGS** and a2cogs.com belong to the CoGS project, see [a2cogs.com](https://a2cogs.com/). CoED is an unofficial companion and is not endorsed by it. Questions about the card itself go to the CoGS project, not here.
* **apple2js** (the ▶ Run here emulator) by Will Scullin and contributors, MIT License, [github.com/whscullin/apple2js](https://github.com/whscullin/apple2js). Not included in this repository: the Dockerfile builds it from a pinned commit.
* **MAME** (the IIGS and Apple /// of ▶ Run here) by the MAME team, GPL-2.0-or-later, [mamedev.org](https://www.mamedev.org), compiled for the browser by the [Internet Archive](https://archive.org/details/emularity_engine_v1). Not included in this repository: CoED downloads it when an admin asks. The machines' ROMs belong to Apple.
* **cc65** (the C compiler and runtime inside COED.SYSTEM), zlib License, [cc65.github.io](https://cc65.github.io/).
* **CoGS SDK** by Rob Perissi, MIT License, [github.com/rperissi/cogs-sdk](https://github.com/rperissi/cogs-sdk): COED.SYSTEM's card code (a2/cogs.s) follows its probe, startup check and drain. ProDOS 2.4.3 is not in this repository: the NAS downloads it from the [ProDOS-8 project](https://github.com/ProDOS-8/ProDOS8-Releases) (prodos8.com) when it makes the Apple II floppy.
* **Weather**: data by [Open-Meteo.com](https://open-meteo.com/), CC BY 4.0. News titles and summaries belong to their publishers.
* **Font**: glyphs from the Adafruit GFX Library classic 5×7 font, © 2012 Adafruit Industries, BSD License.
* Apple II, IIGS, ProDOS and GS/OS are trademarks of Apple Inc. This project is not affiliated with Apple.

<div align="center"><sub>]RUN COED</sub></div>
