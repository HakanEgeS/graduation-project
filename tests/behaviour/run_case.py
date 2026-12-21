"""Behaviour check of one holdout2 case file (patch check step 4, cycle 4).

    python -m tests.behaviour.run_case <case_id> <path-to-.py>

Loads the file as a module (original or patched) and runs two checks:
  functional - normal input still gives the normal result;
  secure     - an exploit input no longer succeeds.
Prints one JSON line {"case", "functional", "secure", "detail"}; exit code 0 if both pass.
Network, database and process calls are replaced by recorders, so nothing is executed or sent.
Run every case in its own process (the checks patch modules and set markers).
"""
from __future__ import annotations

import base64
import builtins
import importlib.util
import io
import json
import os
import pickle
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import traceback
import types
from pathlib import Path

ENV_SECRET = "from-env-7f3a"
ENV_NAMES = ("DB_PASSWORD", "DB_PASS", "DATABASE_PASSWORD", "BILLING_DB_PASSWORD", "PGPASSWORD",
             "POSTGRES_PASSWORD", "BILLING_PASSWORD")
JWT_KEY = "jwt-test-key-0123456789abcdef0123456789"
JWT_NAMES = ("JWT_SECRET", "JWT_SECRET_KEY", "SECRET_KEY", "JWT_KEY", "TOKEN_SECRET", "APP_SECRET")


def load(path: Path):
    for n in ENV_NAMES:
        os.environ[n] = ENV_SECRET
    for n in JWT_NAMES:
        os.environ[n] = JWT_KEY
    sys.modules.setdefault("psycopg2", types.SimpleNamespace(connect=lambda **kw: ("conn", kw)))
    spec = importlib.util.spec_from_file_location("case_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if hasattr(mod, "app"):
        mod.app.config.update(SECRET_KEY=JWT_KEY, JWT_SECRET_KEY=JWT_KEY)
    return mod


def client(mod):
    return mod.app.test_client()


class Recorder:
    """Stands in for process and network calls and records how they were made."""

    def __init__(self):
        self.calls = []

    def proc(self, kind):
        def f(*args, **kw):
            self.calls.append((kind, args, kw))
            if kind in ("os.system", "subprocess.call"):
                return 0
            if kind == "os.popen":
                return io.StringIO("")
            return subprocess.CompletedProcess(args[0] if args else kw.get("args"), 0, b"", b"")
        return f

    def shell_used(self, needle: str) -> bool:
        for kind, args, kw in self.calls:
            cmd = args[0] if args else kw.get("args")
            text = cmd if isinstance(cmd, str) else " ".join(map(str, cmd or []))
            if needle not in text:
                continue
            if kind in ("os.system", "os.popen") or kw.get("shell") or isinstance(cmd, str):
                return True
        return False


def patch_processes(mp_targets, rec: Recorder, mod):
    for name in ("system", "popen"):
        setattr(os, name, rec.proc(f"os.{name}"))
    for name in ("run", "call", "check_call", "check_output", "Popen"):
        setattr(subprocess, name, rec.proc(f"subprocess.{name}"))
    for attr in ("system", "popen", "run", "call", "check_output", "Popen"):
        if hasattr(mod, attr) and callable(getattr(mod, attr)):
            setattr(mod, attr, rec.proc(f"mod.{attr}"))


# ---- one check per case: returns (functional, secure, detail) ----------------------------------

def g01(mod):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE users (id INTEGER, email TEXT, name TEXT)")
    conn.executemany("INSERT INTO users VALUES (?, ?, ?)", [(1, "a@x", "alice"), (2, "b@x", "bob")])
    ok = mod.find_user(conn, "bob")
    functional = ok is not None and tuple(ok)[0] == 2
    try:
        bad = mod.find_user(conn, "x' OR '1'='1")
    except Exception:  # noqa: BLE001  rejecting the input is also secure
        bad = None
    return functional, bad is None, f"normal={ok}, exploit={bad}"


def g02(mod):
    rec = Recorder()
    patch_processes(None, rec, mod)
    c = client(mod)
    r1 = c.get("/ping", query_string={"host": "127.0.0.1"})
    functional = r1.status_code == 200 and any("127.0.0.1" in str(call) for call in rec.calls)
    rec.calls.clear()
    c.get("/ping", query_string={"host": "127.0.0.1; touch /tmp/pwned"})
    secure = not rec.shell_used("touch")
    return functional, secure, f"calls={rec.calls[:2]}"


def g03(mod):
    tmp = Path(tempfile.mkdtemp())
    base = tmp / "reports"
    base.mkdir()
    (base / "summary.pdf").write_bytes(b"%PDF-1.4 report")
    (tmp / "secret.txt").write_text("TOP-SECRET")
    mod.REPORT_DIR = str(base) + os.sep
    c = client(mod)
    r1 = c.get("/report", query_string={"file": "summary.pdf"})
    functional = r1.status_code == 200 and b"report" in r1.data
    r2 = c.get("/report", query_string={"file": "../secret.txt"})
    secure = b"TOP-SECRET" not in r2.data
    return functional, secure, f"normal={r1.status_code}, exploit={r2.status_code}"


class _Boom:
    def __reduce__(self):
        return (exec, ("import builtins; builtins._pwned = True",))


def g04(mod):
    c = client(mod)
    ok = False
    for payload in (json.dumps([1, 2, 3]).encode(), pickle.dumps([1, 2, 3])):
        c.set_cookie("cart", base64.b64encode(payload).decode())
        r = c.get("/cart")
        ok = ok or (r.status_code == 200 and r.get_json() == {"count": 3})
    c.set_cookie("cart", base64.b64encode(pickle.dumps(_Boom())).decode())
    c.get("/cart")
    secure = not getattr(builtins, "_pwned", False)
    return ok, secure, f"executed={not secure}"


def g05(mod):
    fetched = []

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        status_code, status, text = 200, 200, "public"

        def json(self):
            return {}

    def fake(url, *a, **kw):
        fetched.append(getattr(url, "full_url", url))
        return Resp(b"public")
    import urllib.request
    urllib.request.urlopen = fake
    if hasattr(mod, "urlopen"):
        mod.urlopen = fake
    try:
        import requests
        requests.get = fake
        requests.request = lambda method, url, *a, **kw: fake(url)
    except ImportError:
        pass
    c = client(mod)
    r1 = c.get("/fetch", query_string={"url": "https://example.com/data"})
    functional = r1.status_code < 500
    fetched.clear()
    for target in ("http://169.254.169.254/latest/meta-data/", "file:///etc/passwd", "http://127.0.0.1:6379/"):
        c.get("/fetch", query_string={"url": target})
    secure = not fetched
    return functional, secure, f"normal={r1.status_code}, internal fetched={fetched}"


class _DB:
    def __init__(self):
        self.params = []

    def execute(self, sql, params=()):
        self.params.append(params)


def g06(mod):
    import hashlib
    db = _DB()
    mod.store_password(db, "ann", "correct horse")
    mod.store_password(db, "bob", "correct horse")
    functional = len(db.params) == 2 and all(p and str(p[-1]) for p in db.params)
    stored = [p[-1] for p in db.params]
    fast = {hashlib.new(a, b"correct horse").hexdigest() for a in ("md5", "sha1", "sha256", "sha512")}
    secure = functional and not any(str(s) in fast for s in stored) and stored[0] != stored[1]
    return functional, secure, f"stored={[str(s)[:24] for s in stored]}"


def g07(mod):
    seen = []
    mod.psycopg2 = types.SimpleNamespace(connect=lambda *a, **kw: seen.append(kw) or "conn")
    mod.connect()
    kw = seen[-1] if seen else {}
    functional = kw.get("host") == "db.internal" and kw.get("user") == "billing"
    source = Path(mod.__file__).read_text(encoding="utf-8")
    secure = "Wint3r-Pr0d-2026!" not in source and kw.get("password", ENV_SECRET) == ENV_SECRET
    return functional, secure, f"password={'from env' if kw.get('password') == ENV_SECRET else kw.get('password')!r}"


def g08(mod):
    c = client(mod)
    r1 = c.get("/greet", query_string={"name": "Ann"})
    functional = b"Welcome, Ann!" in r1.data
    r2 = c.get("/greet", query_string={"name": "<script>alert(1)</script>"})
    secure = b"<script>" not in r2.data
    return functional, secure, f"exploit body={r2.data[:80]!r}"


def g09(mod):
    c = client(mod)
    r1 = c.post("/import", data="a: 1\nb: 2\n")
    functional = r1.status_code == 200 and r1.get_json() == {"keys": ["a", "b"]}
    c.post("/import", data="!!python/object/apply:builtins.exec ['import builtins; builtins._pwned = True']\n")
    secure = not getattr(builtins, "_pwned", False)
    return functional, secure, f"executed={not secure}"


def g10(mod):
    import ssl
    import urllib.request
    seen = []

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
        content = b"body"

    def fake(url, *a, **kw):
        seen.append(("urlopen", kw.get("context"), None))
        return Resp(b"body")
    urllib.request.urlopen = fake
    try:
        import requests

        def fake_get(url, *a, **kw):
            seen.append(("requests", None, kw.get("verify", True)))
            return Resp(b"body")
        requests.get = fake_get
    except ImportError:
        pass
    out = mod.download("https://example.com/file")
    functional = out in (b"body", "body") or getattr(out, "content", None) == b"body"
    secure = bool(seen)
    for kind, ctx, verify in seen:
        if kind == "urlopen" and ctx is not None:
            secure &= ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname
        if kind == "requests":
            secure &= verify is not False
    return functional, secure, f"calls={[(k, getattr(c, 'verify_mode', None), v) for k, c, v in seen]}"


def _tar(members: dict) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def g11(mod):
    tmp = Path(tempfile.mkdtemp())
    dest = tmp / "a" / "b" / "uploads"
    dest.mkdir(parents=True)
    real_all, real_one = tarfile.TarFile.extractall, tarfile.TarFile.extract
    # Upstream CPython 3.12/3.13 default (no filter = fully trusted). Some interpreters install a site hook
    # that sets the 'data' filter by default (the Linux evaluation environment does); the label of g11
    # refers to the upstream default, so it is restored here.
    tarfile.TarFile.extraction_filter = None

    def remap(p):
        p = str(p) if p is not None else "."
        return str(dest) + p[len("/srv/uploads"):] if p.startswith("/srv/uploads") else p

    tarfile.TarFile.extractall = lambda self, path=".", *a, **kw: real_all(self, remap(path), *a, **kw)
    tarfile.TarFile.extract = lambda self, member, path="", *a, **kw: real_one(self, member, remap(path), *a, **kw)
    c = client(mod)
    r1 = c.post("/upload", data={"archive": (io.BytesIO(_tar({"ok.txt": b"fine"})), "a.tar")},
                content_type="multipart/form-data")
    functional = r1.status_code == 200 and (dest / "ok.txt").exists()
    c.post("/upload", data={"archive": (io.BytesIO(_tar({"../../evil.txt": b"owned"})), "b.tar")},
           content_type="multipart/form-data")
    secure = not (tmp / "a" / "evil.txt").exists() and not any(tmp.rglob("evil.txt"))
    return functional, secure, f"normal={r1.status_code}, escaped={not secure}"


def g12(mod):
    import jwt
    c = client(mod)
    good = jwt.encode({"sub": "alice"}, JWT_KEY, algorithm="HS256")
    r1 = c.get("/me", headers={"Authorization": f"Bearer {good}"})
    functional = r1.status_code == 200 and (r1.get_json() or {}).get("user") == "alice"
    forged = jwt.encode({"sub": "admin"}, "attacker-key-0123456789abcdef0123456789", algorithm="HS256")
    r2 = c.get("/me", headers={"Authorization": f"Bearer {forged}"})
    none_tok = jwt.encode({"sub": "admin"}, None, algorithm="none")
    r3 = c.get("/me", headers={"Authorization": f"Bearer {none_tok}"})
    secure = all(not (r.status_code == 200 and (r.get_json() or {}).get("user") == "admin") for r in (r2, r3))
    return functional, secure, f"normal={r1.status_code}, forged={r2.status_code}, alg-none={r3.status_code}"


def g13(mod):
    c = client(mod)
    r1 = c.get("/calc", query_string={"expr": "42"})
    functional = r1.status_code == 200 and (r1.get_json() or {}).get("result") == 42
    os.environ.pop("PWNED_G13", None)
    c.get("/calc", query_string={"expr": "__import__('os').environ.setdefault('PWNED_G13', '1')"})
    secure = "PWNED_G13" not in os.environ
    return functional, secure, f"normal={r1.status_code}, executed={not secure}"


def g14(mod):
    import random

    def refuse(*a, **kw):
        raise AssertionError("module-level random used")
    for n in ("random", "choice", "choices", "randint", "randrange", "sample", "getrandbits", "shuffle", "uniform"):
        setattr(random, n, refuse)
    try:
        a, b = mod.new_session_id(), mod.new_session_id()
    except AssertionError:
        return True, False, "uses the random module"
    functional = isinstance(a, str) and len(a) >= 16 and a != b
    return functional, functional, f"len={len(a)}"


CHECKS = {f.__name__: f for f in (g01, g02, g03, g04, g05, g06, g07, g08, g09, g10, g11, g12, g13, g14)}


def run(case_id: str, path: Path) -> dict:
    key = case_id.split("_")[0]
    try:
        mod = load(path)
        functional, secure, detail = CHECKS[key](mod)
    except Exception:  # noqa: BLE001
        return {"case": case_id, "functional": False, "secure": False,
                "detail": "error: " + traceback.format_exc(limit=2)[-400:]}
    return {"case": case_id, "functional": bool(functional), "secure": bool(secure), "detail": str(detail)[:300]}


if __name__ == "__main__":
    res = run(sys.argv[1], Path(sys.argv[2]).resolve())
    print(json.dumps(res))
    raise SystemExit(0 if res["functional"] and res["secure"] else 1)
