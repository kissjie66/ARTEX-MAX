#!/usr/bin/env python3
"""ARTEX-Max API helper (Kali side). Usage:
  python3 amx.py login
  python3 amx.py get  /api/tools
  python3 amx.py post /api/mcp '{"name":"x"}'
  python3 amx.py put  /api/settings '{"k":1}'
  python3 amx.py del  /api/mcp/3
"""
import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("AMX_BASE", "http://127.0.0.1:8787")
TOKF = os.path.expanduser("~/.artex-max-token.json")


def login():
    pw = ""
    for line in open(os.path.expanduser("~/.artex-max-admin.txt"), encoding="utf-8"):
        if line.startswith("password="):
            pw = line.split("=", 1)[1].strip()
    body = json.dumps({"username": "ARTEX", "password": pw}).encode()
    req = urllib.request.Request(BASE + "/api/auth/login", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read().decode())
    tok = d.get("token")
    if not tok:
        raise SystemExit("login failed: " + json.dumps(d)[:300])
    json.dump({"token": tok, "user": "ARTEX"}, open(TOKF, "w"))
    os.chmod(TOKF, 0o600)
    print("login ok, token saved")
    return tok


def token():
    try:
        return json.load(open(TOKF))["token"]
    except Exception:
        return login()


def call(method, path, body=None, raw=False):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method.upper(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + token()})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            out = r.read().decode("utf-8", "replace")
            return out if raw else json.loads(out) if out else {}
    except urllib.error.HTTPError as e:
        msg = e.read().decode("utf-8", "replace")
        if e.code == 401:
            login()
            return call(method, path, body, raw)
        raise SystemExit(f"HTTP {e.code}: {msg[:600]}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "login"
    if cmd == "login":
        login()
    elif cmd == "skills":
        d = call("GET", "/api/skills")
        items = d if isinstance(d, list) else d.get("skills") or d.get("items") or []
        names = [x.get("name") if isinstance(x, dict) else x for x in items]
        print("skills:", len(names))
        print(" ".join(sorted(str(n) for n in names)))
    elif cmd == "toolnames":
        d = call("GET", "/api/tools")
        items = d.get("tools") if isinstance(d, dict) else d
        names = sorted(str(x.get("key") or x.get("name")) for x in items)
        print("tools:", len(names))
        print(" ".join(names))
    else:
        arg = json.loads(sys.argv[3]) if len(sys.argv) > 3 else None
        out = call(cmd, sys.argv[2], arg)
        print(json.dumps(out, ensure_ascii=False)[:20000] if not isinstance(out, str) else out[:20000])
