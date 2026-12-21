"""CoED: the Apple ///  (1.21)

The same CoGS card now boots SOS on an Apple /// (a2cogs.com/iii/). On the
Apple ///, Browse Disks > Your source lists the disks that sit in a folder
named "iii" of the share, and the card's own guide says to make a blank SOS
volume named WORK there for your files. This module is CoED's side of that:

  - tells SOS disks apart: SOS.KERNEL in the volume directory (SOS and
    ProDOS share the same disk layout, so prodos.Volume reads both);
  - marks SOS boot disks in iii/ as bootable in ACIM's lists. ACIM's own
    test looks for a PRODOS kernel or a .SYSTEM file only, so without this
    every Apple /// disk would show "boot": false;
  - prepares the share: the iii folder and a blank WORK volume;
  - gathers the Apple /// disks that sit elsewhere into iii.

Nothing here talks to the card or opens the NAS: it only arranges files.
"""

import os
import shutil

import prodos

C = None
FOLDER = "iii"                         # the folder name the card looks for
WORK = "WORK"
WORK_BLOCKS = 10240                    # 5 MB, a ProFile's size
CACHE = {}                             # path -> (mtime, size, info)


def init(coed_module):
    global C
    C = coed_module
    _patch_probe(C.cim)
    C.rescan("Apple /// boot disks")


def sos_info(path):
    """{"sos": bool, "boot": bool, "volume": str} from the volume directory.
    boot = SOS.KERNEL and SOS.INTERP both there: what SOS needs to start."""
    try:
        st = os.stat(path)
    except OSError:
        return {"sos": False, "boot": False, "volume": ""}
    c = CACHE.get(path)
    if c and c[0] == st.st_mtime and c[1] == st.st_size:
        return c[2]
    info = {"sos": False, "boot": False, "volume": ""}
    try:
        with prodos.Volume(path) as v:
            names = {e["name"].upper() for e in v.entries(2) if not e["dir"]}
            info["volume"] = v.header()["name"]
            if "SOS.KERNEL" in names and "PRODOS" not in names:
                info["sos"] = True
                info["boot"] = "SOS.INTERP" in names
    except Exception:
        pass
    CACHE[path] = (st.st_mtime, st.st_size, info)
    return info


def in_iii(folder):
    top = (folder or "").split("/")[0]
    return top.lower() == FOLDER


def _patch_probe(cim):
    """ACIM's probe_disk, plus: an SOS boot disk in iii/ boots."""
    if getattr(cim.probe_disk, "coed_sos", False):
        return
    orig = cim.probe_disk

    def probe_disk(path, folder, file_name):
        d = orig(path, folder, file_name)
        if d is not None and not d.bootable and in_iii(folder):
            try:
                if sos_info(path)["boot"]:
                    d.bootable = True
            except Exception:
                pass
        return d
    probe_disk.coed_sos = True
    cim.probe_disk = probe_disk


def folder_path():
    """The iii folder of the library, whatever its case, or None."""
    root = C.lib().root
    try:
        for n in os.listdir(root):
            if n.lower() == FOLDER and os.path.isdir(os.path.join(root, n)):
                return os.path.join(root, n)
    except OSError:
        pass
    return None


def ensure_folder():
    p = folder_path()
    if p:
        return p
    p = os.path.join(C.lib().root, FOLDER)
    os.makedirs(p)
    C.own(p)
    C.weblog("new folder %s (Apple ///)" % FOLDER)
    return p


def _disks():
    L = C.lib()
    with L.lock:
        return [(i.path, i.folder, i.file_name, i.rel_path(), i.bootable) for i in L.disks.images]


def view():
    p = folder_path()
    inside, outside, work = [], [], None
    for path, folder, fn, rel, boot in _disks():
        info = sos_info(path)
        if in_iii(folder):
            if info["sos"] or info["volume"].upper() == WORK:
                inside.append({"rel": rel, "boot": boot, "volume": info["volume"]})
            if info["volume"].upper() == WORK:
                work = rel
        elif info["sos"]:
            outside.append({"rel": rel, "volume": info["volume"]})
    return {"folder": C.rel_of(p) if p else "", "inside": inside, "outside": outside, "work": work or "",
            "all_iii": len([1 for _p, f, _n, _r, _b in _disks() if in_iii(f)])}


def act_setup(a):
    """The iii folder and, unless one is there, a blank WORK volume in it."""
    folder = ensure_folder()
    made = ""
    if not view()["work"]:
        path = C.unique(os.path.join(folder, "WORK.po"))
        blocks = int(a.get("blocks") or WORK_BLOCKS)
        if blocks not in (280, 1600, 10240, 20480, 32768, 65535):
            raise C.Bad("taille inconnue")
        prodos.write_blank(path, WORK, blocks, "po")
        C.own(path)
        made = C.rel_of(path)
        C.weblog("new blank volume /%s for the Apple ///, %d blocks: %s" % (WORK, blocks, made))
    C.rescan("web: Apple /// setup")
    return {"folder": C.rel_of(folder), "made": made}


def act_gather(a):
    """Move the SOS disks found outside iii into it (or only the ones named)."""
    want = set(a.get("rels") or [])
    folder = ensure_folder()
    moved, skipped = [], []
    for path, folder_rel, fn, rel, _b in _disks():
        if in_iii(folder_rel) or (want and rel not in want) or not sos_info(path)["sos"]:
            continue
        dest = os.path.join(folder, fn)
        if os.path.exists(dest):
            skipped.append(rel)
            continue
        shutil.move(path, dest)
        C.extras.moved(rel, C.rel_of(dest))
        moved.append(C.rel_of(dest))
        C.weblog("moved %s -> %s (Apple ///)" % (rel, C.rel_of(dest)))
    if moved:
        C.rescan("web: Apple /// disks gathered")
    return {"moved": moved, "skipped": skipped}
