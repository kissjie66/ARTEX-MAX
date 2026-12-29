#!/usr/bin/env python3
"""God 版「公司名 → 资产合集」流水线的等价脚本：FOFA 查询 → 去重输出 assets.txt / scope 行。

用法:
  export FOFA_EMAIL=xxx FOFA_CRED=xxx          # 或写进 ~/.artex-max-fofa.env
  python3 scripts/fofa_scope.py --org "XX科技有限公司" --size 100 --out /tmp/assets.txt
  python3 scripts/fofa_scope.py --query 'domain="example.com"' --print-scope

输出：每行 host|ip|port|title|domain|protocol，--print-scope 时额外打印可直接喂给
make_src_task.py 的 --scope 参数（domain:/ip: 自动去重）。
"""
import argparse
import base64
import json
import os
import sys
import urllib.parse
import urllib.request
import urllib.error

ENV_FILE = os.path.expanduser("~/.artex-max-fofa.env")


def _env():
    if os.path.exists(ENV_FILE):
        for line in open(ENV_FILE, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    return os.environ.get("FOFA_EMAIL", ""), (os.environ.get("FOFA_CRED") or os.environ.get("FOFA_KEY") or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--query", default="")
    ap.add_argument("--org", default="")
    ap.add_argument("--size", type=int, default=100)
    ap.add_argument("--out", default="")
    ap.add_argument("--print-scope", action="store_true")
    a = ap.parse_args()
    q = a.query or (f'org="{a.org}"' if a.org else "")
    if not q:
        raise SystemExit("need --query or --org")
    email, key = _env()
    if not key:
        raise SystemExit("FOFA creds missing: export FOFA_EMAIL/FOFA_CRED or write ~/.artex-max-fofa.env")
    fields = "host,ip,port,title,domain,protocol"
    url = ("https://fofa.info/api/v1/search/all?email=" + urllib.parse.quote(email) +
           "&key=" + urllib.parse.quote(key) +
           "&qbase64=" + urllib.parse.quote(base64.b64encode(q.encode()).decode()) +
           "&size=" + str(max(1, min(a.size, 10000))) + "&fields=" + urllib.parse.quote(fields))
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "artex-max-fofa/1.0"}), timeout=40) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.URLError as e:
        raise SystemExit(f"FOFA request failed: {e}")
    if d.get("error"):
        raise SystemExit("FOFA error: " + str(d.get("errmsg")))
    rows = d.get("results", [])
    lines = ["|".join(str(x) for x in r) for r in rows]
    if a.out:
        open(a.out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"{len(rows)} results for {q}")
    if a.print_scope:
        doms, ips = set(), set()
        for r in rows:
            host = str(r[0] or "")
            ip = str(r[1] or "")
            dom = str(r[4] or "")
            if dom:
                doms.add(dom.lstrip("*."))
            elif "." in host:
                doms.add(host.lstrip("*."))
            if ip:
                ips.add(ip)
        for x in sorted(doms):
            print("--scope root_domain:" + x)
        for x in sorted(ips):
            print("--scope ip:" + x)
    else:
        for l in lines[:30]:
            print(l)


if __name__ == "__main__":
    main()
