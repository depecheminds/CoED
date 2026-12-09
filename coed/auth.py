# -*- coding: utf-8 -*-
"""CoED accounts and sessions.

Accounts live in DATA/users.json (salted PBKDF2-SHA256, never the password).
With no account at all CoED stays open on the LAN only, as before. As soon
as one account exists, every page asks for a login, from the LAN or not.

Roles:
  admin  everything, including accounts, sharing, Writable, Catalog Local
  user   browse, download, play, upload, new blank disk, snapshot
  guest  browse, download, play and view only
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time

ROLES = ("admin", "user", "guest")
SESSION_DAYS = 30
_lock = threading.Lock()
_fails = {}            # ip -> [count, first_time]


class Accounts(object):
    def __init__(self, data_dir):
        self.dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        self.path = os.path.join(data_dir, "users.json")
        self.secret = self._secret()
        self.users = self._load()

    def _secret(self):
        p = os.path.join(self.dir, "session.key")
        try:
            with open(p, "rb") as f:
                k = f.read()
            if len(k) >= 32:
                return k
        except OSError:
            pass
        k = secrets.token_bytes(32)
        with open(p, "wb") as f:
            f.write(k)
        os.chmod(p, 0o600)
        return k

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.users, f, indent=1, ensure_ascii=False)
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)

    @property
    def enabled(self):
        return bool(self.users)

    @staticmethod
    def _hash(pw, salt=None, n=200000):
        salt = salt or secrets.token_hex(16)
        h = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), bytes.fromhex(salt), n).hex()
        return "pbkdf2$%d$%s$%s" % (n, salt, h)

    def set(self, name, pw=None, role=None, home=None):
        name = name.strip()
        if not name or len(name) > 32 or any(c in name for c in ":|/\\ \t"):
            raise ValueError("name")
        with _lock:
            u = self.users.get(name, {})
            if pw is not None:
                if len(pw) < 6:
                    raise ValueError("password")
                u["pw"] = self._hash(pw)
                u["gen"] = u.get("gen", 0) + 1         # logs out old sessions
            if role is not None:
                if role not in ROLES:
                    raise ValueError("role")
                u["role"] = role
            if home is not None:
                if home:
                    u["home"] = home
                else:
                    u.pop("home", None)
            if "pw" not in u:
                raise ValueError("password")
            u.setdefault("role", "guest")
            u.setdefault("created", int(time.time()))
            self.users[name] = u
            self._save()

    def delete(self, name):
        with _lock:
            if name in self.users:
                del self.users[name]
                self._save()

    def admins(self):
        return [n for n, u in self.users.items() if u.get("role") == "admin"]

    def check(self, name, pw, ip):
        with _lock:
            c = _fails.get(ip)
            if c and c[0] >= 8 and time.time() - c[1] < 300:
                return None, "locked"
        u = self.users.get(name)
        ok = False
        if u:
            try:
                _, n, salt, h = u["pw"].split("$")
                ok = hmac.compare_digest(self._hash(pw, salt, int(n)), u["pw"])
            except (ValueError, KeyError):
                ok = False
        else:
            self._hash(pw)                              # same time either way
        with _lock:
            if ok:
                _fails.pop(ip, None)
                u["last"] = int(time.time())
                try:
                    self._save()
                except OSError:
                    pass
                return u, None
            c = _fails.get(ip)
            if not c or time.time() - c[1] > 300:
                c = [0, time.time()]
            c[0] += 1
            _fails[ip] = c
        time.sleep(1)
        return None, "bad"

    def token(self, name):
        u = self.users[name]
        exp = int(time.time()) + SESSION_DAYS * 86400
        body = "%s|%d|%d" % (name, exp, u.get("gen", 0))
        sig = hmac.new(self.secret, body.encode("utf-8"), hashlib.sha256).hexdigest()
        return base64.urlsafe_b64encode(("%s|%s" % (body, sig)).encode("utf-8")).decode("ascii")

    def from_token(self, tok):
        try:
            raw = base64.urlsafe_b64decode(tok.encode("ascii")).decode("utf-8")
            name, exp, gen, sig = raw.rsplit("|", 3)
        except Exception:
            return None, None
        body = "%s|%s|%s" % (name, exp, gen)
        good = hmac.new(self.secret, body.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, good) or int(exp) < time.time():
            return None, None
        u = self.users.get(name)
        if not u or str(u.get("gen", 0)) != gen:
            return None, None
        return name, u

    def listing(self):
        return [{"name": n, "role": u.get("role"), "created": u.get("created"), "last": u.get("last"),
                 "home": u.get("home", "")}
                for n, u in sorted(self.users.items(), key=lambda x: x[0].lower())]
