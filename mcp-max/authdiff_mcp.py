#!/usr/bin/env python3
"""artex-authdiff MCP: identity-scoped HTTP requests + response diff / authorization matrix."""
import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from mcp_core import MCPServer

import ssl as _ssl


def _ssl_ctx():
    """Task egress proxy MITMs TLS with the ARTEX recording CA; the MCP container
    does not carry that CA, so allow an explicit opt-out for such deployments."""
    if (os.environ.get("MX_TLS_NOVERIFY", "") or os.environ.get("ARTEX_MCP_TLS_NOVERIFY", "")) == "1":
        return _ssl._create_unverified_context()
    return None


CACHE = os.path.expanduser("~/.cache/artex-max")
STORE = os.path.join(CACHE, "authdiff")
IDS = os.path.join(CACHE, "identities.json")
os.makedirs(STORE, exist_ok=True)


def _load_ids():
    try:
        return json.load(open(IDS, encoding="utf-8"))
    except Exception:
        return {}


def _save_ids(d):
    os.makedirs(CACHE, exist_ok=True)
    json.dump(d, open(IDS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def register_identity(name: str, headers: str = "", cookie: str = "", note: str = "") -> str:
    """Register a credential group (anonymous / user A / user B / admin) for later auth_request calls."""
    d = _load_ids()
    h = json.loads(headers) if headers and headers.strip().startswith("{") else {}
    if cookie:
        h["Cookie"] = cookie
    d[name] = {"headers": h, "note": note, "at": int(time.time())}
    _save_ids(d)
    return f"identity '{name}' saved with headers: {sorted(h)}"


def list_identities() -> str:
    """List registered credential groups."""
    d = _load_ids()
    if not d:
        return "no identities registered; call auth_request(identity='anon', ...) works without headers"
    return json.dumps({k: {"headers": sorted(v["headers"]), "note": v.get("note", "")} for k, v in d.items()}, ensure_ascii=False, indent=1)


def _request(identity, method, url, headers="", body=""):
    hh = {}
    if identity and identity != "anon":
        d = _load_ids()
        if identity not in d:
            raise KeyError(f"identity '{identity}' not registered (use auth_request with register=true or list_identities)")
        hh.update(d[identity]["headers"])
    if headers:
        try:
            hh.update(json.loads(headers) if headers.strip().startswith("{") else {})
        except Exception:
            pass
    data = body.encode("utf-8") if body else None
    req = urllib.request.Request(url, data=data, method=method.upper(), headers=hh)
    if data and not any(k.lower() == "content-type" for k in hh):
        req.add_header("Content-Type", "application/json")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=25, context=_ssl_ctx()) as r:
            text = r.read().decode("utf-8", "replace")
            status, hdrs = r.status, dict(r.headers)
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "replace") if e.fp else ""
        status, hdrs = e.code, dict(e.headers or {})
    except Exception as e:
        return {"status": 0, "error": str(e), "ms": int((time.time() - t0) * 1000), "text": ""}
    return {"status": status, "headers": {k.lower(): v for k, v in hdrs.items()}, "text": text, "ms": int((time.time() - t0) * 1000)}


def _store_resp(identity, method, url, r):
    rid = hashlib.sha256(f"{identity}{method}{url}{time.time()}".encode()).hexdigest()[:12]
    p = os.path.join(STORE, rid + ".json")
    body = r.pop("text", "")
    json.dump({"id": rid, "identity": identity, "method": method, "url": url, "status": r.get("status"),
               "ms": r.get("ms"), "len": len(body), "text": body[:200000]}, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    return rid, body


def auth_request(identity: str, method: str, url: str, headers: str = "", body: str = "",
                 register: bool = False, note: str = "") -> str:
    """Send one HTTP request as a registered credential group (anon / userA / admin ...). Response stored; returns ref id, status, length, head."""
    if register:
        return register_identity(identity, headers=headers, note=note)
    r = _request(identity, method, url, headers, body)
    rid, text = _store_resp(identity, method, url, r)
    return json.dumps({"ref": rid, "identity": identity, "status": r.get("status"), "len": len(text),
                       "ms": r.get("ms"), "error": r.get("error", ""), "head": text[:400]}, ensure_ascii=False, indent=1)


def diff_responses(ref_a: str, ref_b: str) -> str:
    """Compare two stored responses: status, length, json key diff, first differing lines."""
    def load(r):
        for p in (os.path.join(STORE, r + ".json"),):
            if os.path.exists(p):
                return json.load(open(p, encoding="utf-8"))
        raise FileNotFoundError(f"ref not found: {r}")
    a, b = load(ref_a), load(ref_b)
    out = {"a": {"ref": ref_a, "identity": a["identity"], "status": a["status"], "len": a["len"]},
           "b": {"ref": ref_b, "identity": b["identity"], "status": b["status"], "len": b["len"]},
           "status_same": a["status"] == b["status"], "len_delta": b["len"] - a["len"]}
    try:
        ja, jb = json.loads(a["text"]), json.loads(b["text"])
        ka = set(ja) if isinstance(ja, dict) else set()
        kb = set(jb) if isinstance(jb, dict) else set()
        out["json_keys_only_in_b"] = sorted(kb - ka)[:30]
        out["json_keys_only_in_a"] = sorted(ka - kb)[:30]
    except Exception:
        pass
    la, lb = a["text"].splitlines(), b["text"].splitlines()
    diff = []
    for i in range(min(len(la), len(lb))):
        if la[i] != lb[i]:
            diff.append({"line": i + 1, "a": la[i][:160], "b": lb[i][:160]})
            if len(diff) >= 10:
                break
    out["first_diff_lines"] = diff
    return json.dumps(out, ensure_ascii=False, indent=1)


def diff_matrix(url: str, method: str = "GET", identities: str = "anon", headers: str = "", body: str = "") -> str:
    """Request the SAME url as several identities (comma separated, e.g. 'anon,userA,admin') and print an authorization matrix (status / len / differences)."""
    names = [x.strip() for x in identities.split(",") if x.strip()]
    rows, refs = [], {}
    for n in names:
        r = _request(n, method, url, headers, body)
        rid, text = _store_resp(n, method, url, r)
        refs[n] = rid
        rows.append({"identity": n, "ref": rid, "status": r.get("status"), "len": len(text),
                     "ms": r.get("ms"), "error": r.get("error", "")})
    matrix = {"url": url, "method": method.upper(), "rows": rows}
    # leak heuristic: a non-anon identity or anon returning 2xx with body while another identity is 401/403
    s = {row["identity"]: row["status"] for row in rows}
    matrix["leak_suspect"] = any(st in (200, 201, 206) for st in s.values()) and any(st in (401, 403) for st in s.values())
    matrix["refs"] = refs
    return json.dumps(matrix, ensure_ascii=False, indent=1)


srv = MCPServer("artex-authdiff")
srv.tool("auth_request", "Send an HTTP request as a registered credential group. register=true stores identity headers/cookie instead of sending (identity='anon' needs no registration). Returns ref id + status/len/head.", {
    "type": "object", "properties": {
        "identity": {"type": "string"}, "method": {"type": "string"}, "url": {"type": "string"},
        "headers": {"type": "string", "default": ""}, "body": {"type": "string", "default": ""},
        "register": {"type": "boolean", "default": False}, "note": {"type": "string", "default": ""}},
    "required": ["identity", "method", "url"]})(auth_request)
srv.tool("diff_responses", "Compare two stored responses (status, length, JSON key diff, first differing lines).", {
    "type": "object", "properties": {"ref_a": {"type": "string"}, "ref_b": {"type": "string"}}, "required": ["ref_a", "ref_b"]})(diff_responses)
srv.tool("diff_matrix", "Send the same request as multiple identities and build an authorization matrix (for IDOR/越权 evidence).", {
    "type": "object", "properties": {"url": {"type": "string"}, "method": {"type": "string", "default": "GET"},
                                     "identities": {"type": "string", "default": "anon"},
                                     "headers": {"type": "string", "default": ""}, "body": {"type": "string", "default": ""}},
    "required": ["url"]})(diff_matrix)
srv.tool("list_identities", "List registered credential groups.", {"type": "object", "properties": {}})(list_identities)

if __name__ == "__main__":
    srv.serve()
