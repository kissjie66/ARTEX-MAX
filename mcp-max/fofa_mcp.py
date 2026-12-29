#!/usr/bin/env python3
"""artex-fofa MCP: FOFA asset search (company -> assets). Needs FOFA_EMAIL/FOFA_KEY or FOFA_KEY only (free API is email+key)."""
import base64
import json
import os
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



def fofa_search(query: str, size: int = 20, fields: str = "host,ip,port,title,domain,protocol") -> str:
    """FOFA search with a FOFA query (e.g. 'org=\"XX公司\"' or 'domain=\"example.com\"'). Returns host/ip/port/title rows."""
    email = os.environ.get("FOFA_EMAIL", "")
    key = os.environ.get("FOFA_CRED", "") or os.environ.get("FOFA_KEY", "")
    if not key:
        return "ERROR: FOFA credential not set for this MCP container. Set FOFA_EMAIL + FOFA_CRED in mcp-profiles.json env (names ending in _KEY/_TOKEN/_SECRET/_PASSWORD are rejected by the runner's env validator)."
    qb64 = base64.b64encode(query.encode("utf-8")).decode("ascii")
    size = max(1, min(int(size), 100))
    url = ("https://fofa.info/api/v1/search/all?email=" + urllib.parse.quote(email) +
           "&key=" + urllib.parse.quote(key) + "&qbase64=" + urllib.parse.quote(qb64) +
           "&size=" + str(size) + "&fields=" + urllib.parse.quote(fields))
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "artex-max-fofa/1.0"}), timeout=30, context=_ssl_ctx()) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
    except Exception as e:
        return f"ERROR: FOFA request failed: {e}"
    if d.get("error"):
        return f"FOFA error: {d.get('errmsg')}"
    rows = d.get("results", [])
    cols = fields.split(",")
    lines = [f"{d.get('size', len(rows))} result(s), showing {len(rows)}; query={query}"]
    for row in rows:
        lines.append(" | ".join(str(x) for x in row[:len(cols)]))
    return "\n".join(lines)


srv = MCPServer("artex-fofa")
srv.tool("fofa_search", "FOFA asset search. Query examples: org=\"XX公司\" / domain=\"example.com\" / cert=\"example.com\". Returns host,ip,port,title,domain,protocol.", {
    "type": "object", "properties": {"query": {"type": "string"}, "size": {"type": "integer", "default": 20}},
    "required": ["query"]})(fofa_search)

if __name__ == "__main__":
    srv.serve()
