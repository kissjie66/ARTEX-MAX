#!/usr/bin/env python3
"""artex-intel MCP: CVE intel (NVD 2.0 + CISA KEV + GHSA/GitHub), stdlib only."""
import json
import os
import sqlite3
import time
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


UA = {"User-Agent": "artex-max-intel/1.0"}
CACHE = os.path.expanduser("~/.cache/artex-max")
os.makedirs(CACHE, exist_ok=True)
DB = os.path.join(CACHE, "intel.sqlite")
KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
NVD = "https://services.nvd.nist.gov/rest/json/cves/2.0"


def _db():
    c = sqlite3.connect(DB)
    c.execute("create table if not exists cache(k text primary key, v text, ts int)")
    return c


def _cache_get(k, ttl=86400):
    c = _db()
    r = c.execute("select v, ts from cache where k=?", (k,)).fetchone()
    if r and time.time() - r[1] < ttl:
        return json.loads(r[0])
    return None


def _cache_put(k, v):
    c = _db()
    c.execute("insert or replace into cache values(?,?,?)", (k, json.dumps(v), int(time.time())))
    c.commit()


def _get(url, headers=None, timeout=25):
    h = dict(UA)
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx()) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def kev_set():
    v = _cache_get("kev", ttl=43200)
    if v is None:
        try:
            d = _get(KEV_URL, timeout=40)
            v = [x.get("cveID") for x in d.get("vulnerabilities", [])]
            _cache_put("kev", v)
        except Exception:
            v = []
    return set(v)


def _sev(cve):
    m = cve.get("metrics", {})
    for key in ("cvssMetricV31", "cvssMetricV40", "cvssMetricV30", "cvssMetricV2"):
        arr = m.get(key)
        if arr:
            d = arr[0]["cvssData"]
            return d.get("baseScore"), d.get("baseSeverity") or arr[0].get("baseSeverity")
    return None, None


def _desc(cve, n=300):
    for d in cve.get("descriptions", []):
        if d.get("lang") == "en":
            return (d.get("value") or "")[:n]
    return ""


def search_vulns(query: str, limit: int = 10) -> str:
    """Search NVD by keyword (product name / vendor / version). Marks CISA KEV exploitation."""
    limit = max(1, min(int(limit), 50))
    url = f"{NVD}?keywordSearch={urllib.parse.quote(query)}&resultsPerPage={limit}"
    key = f"search:{query}:{limit}"
    d = _cache_get(key, ttl=21600)
    if d is None:
        d = _get(url)
        _cache_put(key, d)
    kev = kev_set()
    out = []
    for item in d.get("vulnerabilities", []):
        cve = item.get("cve", {})
        cid = cve.get("id")
        score, sev = _sev(cve)
        out.append({
            "cve": cid, "score": score, "severity": sev, "kev": cid in kev,
            "published": (cve.get("published") or "")[:10], "desc": _desc(cve, 220),
        })
    if not out:
        return f"no CVE found for: {query}"
    lines = [f"{len(out)} hit(s) for {query} (KEV=known exploited):"]
    for o in out:
        lines.append(f"- {o['cve']} | CVSS {o['score']} {o['severity']} | KEV={o['kev']} | {o['published']}\n    {o['desc']}")
    return "\n".join(lines)


def get_vuln(cve_id: str) -> str:
    """Fetch one CVE record: description, CVSS, affected configurations, KEV flag, references."""
    cve_id = cve_id.strip().upper()
    key = f"cve:{cve_id}"
    d = _cache_get(key, ttl=86400)
    if d is None:
        d = _get(f"{NVD}?cveId={urllib.parse.quote(cve_id)}")
        _cache_put(key, d)
    items = d.get("vulnerabilities", [])
    if not items:
        return f"{cve_id}: not found in NVD"
    cve = items[0]["cve"]
    score, sev = _sev(cve)
    refs = [r.get("url") for r in cve.get("references", [])][:12]
    desc = _desc(cve, 900)
    cfg = cve.get("configurations", [])
    affected = []
    for c in cfg:
        for n in c.get("nodes", []):
            for m in n.get("cpeMatch", []):
                if m.get("vulnerable"):
                    affected.append(f"{m.get('criteria')} up to {m.get('versionEndExcluding') or m.get('versionEndIncluding') or '?'}")
    return json.dumps({
        "cve": cve_id, "cvss": score, "severity": sev, "kev": cve_id in kev_set(),
        "published": (cve.get("published") or "")[:10],
        "description": desc, "affected": affected[:15], "references": refs,
    }, ensure_ascii=False, indent=1)


def get_poc(cve_id: str) -> str:
    """Find public PoC candidates (GitHub repo search + GHSA refs) for a CVE."""
    cve_id = cve_id.strip().upper()
    hits = []
    token = os.environ.get("GITHUB_TOKEN", "")
    hdr = {"Accept": "application/vnd.github+json"}
    if token:
        hdr["Authorization"] = f"Bearer {token}"
    for q in (f"{cve_id} poc", f"{cve_id} exploit"):
        try:
            u = "https://api.github.com/search/repositories?sort=stars&per_page=5&q=" + urllib.parse.quote(q)
            d = _get(u, headers=hdr)
            for r in d.get("items", [])[:5]:
                hits.append({"repo": r["full_name"], "stars": r["stargazers_count"], "desc": (r.get("description") or "")[:80]})
        except Exception as e:
            hits.append({"error": str(e), "query": q})
    try:
        g = _get(f"https://api.github.com/advisories?cve_id={urllib.parse.quote(cve_id)}", headers=hdr)
        for a in g[:3]:
            for r in a.get("references", [])[:5]:
                hits.append({"advisory_ref": r})
    except Exception:
        pass
    return json.dumps(hits[:25], ensure_ascii=False, indent=1)


srv = MCPServer("artex-intel")
srv.tool("search_vulns", "Search NVD by keyword (product/vendor/version), marks CISA KEV; use before deciding to exploit a known component CVE.", {
    "type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "default": 10}}, "required": ["query"]})(search_vulns)
srv.tool("get_vuln", "Fetch full CVE record: CVSS, description, affected version ranges, references, KEV status.", {
    "type": "object", "properties": {"cve_id": {"type": "string"}}, "required": ["cve_id"]})(get_vuln)
srv.tool("get_poc", "Find public PoC/exploit candidates for a CVE (GitHub search + GHSA refs).", {
    "type": "object", "properties": {"cve_id": {"type": "string"}}, "required": ["cve_id"]})(get_poc)

if __name__ == "__main__":
    srv.serve()
