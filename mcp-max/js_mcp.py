#!/usr/bin/env python3
"""artex-js MCP: JS bundle audit — sourcemap restore, secret regex, endpoint/param extraction."""
import json
import os
import re
from collections import Counter

from mcp_core import MCPServer

SECRET_PATTERNS = {
    "aws_access_key": r"AKIA[0-9A-Z]{16}",
    "aws_secret": r"(?i)aws.{0,20}?(?:secret|sk).{0,5}?[\"'][A-Za-z0-9/+=]{40}[\"']",
    "aliyun_ak": r"LTAI[0-9A-Za-z]{12,20}",
    "github_token": r"gh[pousr]_[A-Za-z0-9]{36,}",
    "google_api_key": r"AIza[0-9A-Za-z_\-]{35}",
    "slack_token": r"xox[abprs]-[A-Za-z0-9\-]{10,}",
    "private_key": r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    "jwt": r"eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}",
    "generic_secret_assign": r"(?i)(?:api[_-]?key|secret|passwd|password|token|app[_-]?secret)\s*[:=]\s*[\"'][^\"']{8,}[\"']",
}
EP_RE = re.compile(r"""["'`]((?:https?://[A-Za-z0-9._\-]+)?/(?:api|apis|v\d|openapi|rest|graphql|rpc|gateway|admin|manage|inner|internal)[A-Za-z0-9_\-/{}.$:?=&]*)""")
ABS_EP_RE = re.compile(r"""["'`](https?://[A-Za-z0-9._\-]+/[A-Za-z0-9_\-/{}.$:?=&]*)["'`]""")
PARAM_RE = re.compile(r"""[?&]([a-zA-Z_][a-zA-Z0-9_]{1,30})=""")


def js_audit(directory: str, out_dir: str = "", max_files: int = 400) -> str:
    """Audit a directory of JS/JSON bundles: restore sourcemaps, grep secrets, extract endpoints and params."""
    directory = os.path.expanduser(directory)
    if not os.path.isdir(directory):
        return f"ERROR: not a directory: {directory}"
    out_dir = os.path.expanduser(out_dir) if out_dir else os.path.join(os.path.dirname(directory.rstrip("/")) or ".", "js_audit_out")
    os.makedirs(out_dir, exist_ok=True)
    src_root = os.path.join(out_dir, "sources")
    os.makedirs(src_root, exist_ok=True)

    files = []
    for root, _, fs in os.walk(directory):
        for f in fs:
            if f.endswith((".js", ".mjs", ".map", ".json")) and not f.endswith("package-lock.json"):
                files.append(os.path.join(root, f))
            if len(files) >= max_files:
                break
        if len(files) >= max_files:
            break

    secrets, endpoints, params = [], Counter(), Counter()
    restored, maps = 0, 0
    for p in files:
        try:
            raw = open(p, "r", encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        if p.endswith(".map"):
            maps += 1
            try:
                m = json.loads(raw)
                sc = m.get("sourcesContent") or []
                for i, sname in enumerate(m.get("sources") or []):
                    if i < len(sc) and sc[i] and ("/" in str(sname)):
                        safe = re.sub(r"[^A-Za-z0-9_.\-/]", "_", str(sname)).lstrip("/").replace("..", "_")
                        dst = os.path.join(src_root, safe)
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        open(dst, "w", encoding="utf-8", errors="ignore").write(sc[i])
                        restored += 1
            except Exception:
                pass
        for name, pat in SECRET_PATTERNS.items():
            for m in re.finditer(pat, raw):
                secrets.append({"type": name, "file": os.path.relpath(p, directory), "match": m.group(0)[:120]})
        for m in EP_RE.finditer(raw):
            endpoints[m.group(1)] += 1
        for m in ABS_EP_RE.finditer(raw):
            endpoints[m.group(1)] += 1
        for m in PARAM_RE.finditer(raw):
            params[m.group(1)] += 1

    report = {
        "scanned_files": len(files),
        "sourcemaps": maps,
        "restored_source_files": restored,
        "secrets": secrets[:60],
        "secret_count": len(secrets),
        "top_endpoints": endpoints.most_common(60),
        "top_params": params.most_common(40),
        "out_dir": out_dir,
    }
    rp = os.path.join(out_dir, "js_audit_report.json")
    open(rp, "w", encoding="utf-8").write(json.dumps(report, ensure_ascii=False, indent=1))
    return json.dumps(report, ensure_ascii=False, indent=1)


srv = MCPServer("artex-js")
srv.tool("js_audit", "Audit a local directory of JS bundles: restore sourcemaps (sourcesContent) into out_dir/sources, extract secrets (AWS/Aliyun/GCP/JWT/private keys), endpoints and query params. Report written to out_dir/js_audit_report.json.", {
    "type": "object",
    "properties": {"directory": {"type": "string"}, "out_dir": {"type": "string", "default": ""}, "max_files": {"type": "integer", "default": 400}},
    "required": ["directory"]})(js_audit)

if __name__ == "__main__":
    srv.serve()
