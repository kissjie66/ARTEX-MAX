#!/usr/bin/env python3
"""公司名 → 资产范围（零成本：不用 FOFA/F点，全走免费被动源 + httpx title 匹配）

用法:
  python3 scripts/company_scope.py --company "某科技有限公司" --brand "某科技,example" \
      [--seed-domain example.com ...] [--limit 200] [--out /tmp/scope.txt] \
      [--no-probe] [--rate 5] [--threads 10]
  # 直接建任务：
  python3 scripts/company_scope.py --company "某科技" --brand "某科技" \
      --create --name "某科技 SRC" --goal "对授权范围做黑盒测试"

流程:
  1) 关键词: crt.sh 证书透明关键字检索 (%kw%) + 可选 --seed-domain
  2) 根域 → subfinder -d root -silent (免费被动源) 扩子域
  3) 域名含品牌词的全部保留；否则等 httpx 探测
  4) httpx -title -status-code (rl/threads 按 noise balanced) → title 命中品牌词则保留
  5) 输出 host 列表；--create 时用 amx 建任务并写 scope（附数据源 allow 规则）
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request

# 常见多段公共后缀（避免把 xx.com.cn 的根域判成 com.cn）
MULTI_SUFFIX = {"com.cn", "net.cn", "org.cn", "gov.cn", "edu.cn", "ac.cn", "com.hk", "com.tw",
                "com.au", "co.jp", "co.kr", "co.uk", "com.sg", "com.my", "com.br", "co.in",
                "com.ru", "org.uk", "ac.uk", "gov.uk"}
UA = {"User-Agent": "Mozilla/5.0 (artex-max company_scope)"}
HOST_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$")


def root_domain(host):
    parts = host.lower().strip(".").split(".")
    if len(parts) <= 2:
        return ".".join(parts)
    last2 = ".".join(parts[-2:])
    if last2 in MULTI_SUFFIX and len(parts) >= 3:
        return ".".join(parts[-3:])
    return last2


def http_get(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def crt_keyword(kw):
    """crt.sh 证书透明关键字检索 -> host 集合"""
    out = set()
    q = urllib.parse.quote("%" + kw + "%")
    url = "https://crt.sh/?q=%s&output=json" % q
    raw = ""
    for i in range(3):
        try:
            raw = http_get(url, timeout=90)
            if raw.lstrip().startswith("["):
                break
        except Exception as e:
            print("[crt] %s try%d error: %s" % (kw, i + 1, e), file=sys.stderr)
            time.sleep(2)
    if not raw.lstrip().startswith("["):
        return out
    try:
        for row in json.loads(raw):
            for nv in (row.get("name_value") or "").split("\n"):
                h = nv.strip().lower().lstrip("*.")
                if HOST_RE.match(h):
                    out.add(h)
    except Exception as e:
        print("[crt] %s parse error: %s" % (kw, e), file=sys.stderr)
    return out


def subfinder(domain):
    try:
        r = subprocess.run(["subfinder", "-d", domain, "-silent"], capture_output=True, text=True, timeout=120)
        hs = [l.strip().lower() for l in r.stdout.splitlines() if l.strip()]
    except Exception as e:
        print("[subfinder] %s error: %s" % (domain, e), file=sys.stderr)
        hs = []
    if not hs:  # 回退 crt.sh
        q = urllib.parse.quote("%." + domain)
        try:
            for row in json.loads(http_get("https://crt.sh/?q=%s&output=json" % q, timeout=60)):
                for nv in (row.get("name_value") or "").split("\n"):
                    h = nv.strip().lower().lstrip("*.")
                    if HOST_RE.match(h):
                        hs.append(h)
        except Exception as e:
            print("[crt-dom] %s error: %s" % (domain, e), file=sys.stderr)
    if domain not in hs:
        hs.append(domain)
    return sorted(set(hs))


def httpx_probe(hosts, rate=5, threads=10, timeout=8):
    """返回 [(host, url, status, title)]"""
    if not hosts:
        return []
    args = ["httpx", "-silent", "-json", "-title", "-status-code", "-no-color",
            "-rl", str(rate), "-threads", str(threads), "-timeout", str(timeout)]
    try:
        r = subprocess.run(args, input="\n".join(hosts) + "\n", capture_output=True, text=True, timeout=900)
    except Exception as e:
        print("[httpx] error: %s" % e, file=sys.stderr)
        return []
    out = []
    for line in r.stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        out.append((d.get("input") or d.get("host") or "", d.get("url") or "",
                    d.get("status_code"), d.get("title") or ""))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--company", required=True, help="公司全称/关键词（crt.sh 关键字）")
    ap.add_argument("--brand", action="append", default=[], help="品牌词/域名关键词，可多次")
    ap.add_argument("--seed-domain", action="append", default=[], help="已知根域，可多次（跳过 crt 猜测）")
    ap.add_argument("--limit", type=int, default=300, help="最终 host 上限")
    ap.add_argument("--probe-limit", type=int, default=150, help="httpx 探测的 host 数上限（按层级短优先）")
    ap.add_argument("--roots-limit", type=int, default=12, help="subfinder 扩子域的根域数量上限（短域优先）")
    ap.add_argument("--out", default="", help="把结果写到文件")
    ap.add_argument("--no-probe", action="store_true", help="不做 httpx 探测（只列域名）")
    ap.add_argument("--rate", type=int, default=5, help="httpx -rl（默认 5，符合 noise balanced）")
    ap.add_argument("--threads", type=int, default=10)
    ap.add_argument("--create", action="store_true", help="用 amx 建任务并写 scope")
    ap.add_argument("--name", default="")
    ap.add_argument("--goal", default="")
    a = ap.parse_args()

    brands = [b.strip().lower() for b in (a.brand or [a.company]) if b.strip()]

    # 1) 候选根域
    roots = set()
    if a.seed_domain:
        roots |= {d.lower() for d in a.seed_domain}
    if not a.seed_domain or a.company:
        for h in crt_keyword(a.company):
            roots.add(root_domain(h))
        for b in brands:
            if "." in b and HOST_RE.match(b):
                roots.add(root_domain(b))
    # 过滤掉明显无关的 crt 结果（保留品牌词命中的根域）
    if a.seed_domain:
        keep = {d.lower() for d in a.seed_domain}
        for r0 in roots:
            if any(b in r0 for b in brands):
                keep.add(r0)
        roots = keep
    else:
        roots = {r0 for r0 in roots if any(b in r0 for b in brands)} or roots
    roots = sorted(roots, key=lambda r: (r.count("."), len(r)))[: max(1, a.roots_limit)]
    print("[1] roots (%d): %s" % (len(roots), ", ".join(roots)), file=sys.stderr)

    # 2) 扩子域
    hosts = set()
    for r0 in roots:
        hosts |= set(subfinder(r0))

    def looks_random(h):
        sub = h.split(".")[0]
        return len(sub) >= 18 and (sum(c.isdigit() for c in sub) >= 4 or not any(c in "aeiou" for c in sub))

    hosts = {h for h in hosts if not looks_random(h)}
    # 3) 域名命中品牌词（层级浅的优先，杂乱的 random 子域靠后）
    bydepth = lambda h: (h.count("."), len(h))
    hit_hosts = sorted((h for h in hosts if any(b in h for b in brands)), key=bydepth)
    rest_hosts = sorted((h for h in hosts if h not in set(hit_hosts)), key=bydepth)
    print("[2] hosts=%d  brand-hit=%d" % (len(hosts), len(hit_hosts)), file=sys.stderr)

    # 4) httpx 探测（域名命中 + 其余）并 title 匹配
    final = []
    if a.no_probe:
        final = hit_hosts + rest_hosts[: max(0, a.limit - len(hit_hosts))]
    else:
        probe = hit_hosts[: a.probe_limit] + rest_hosts[: a.probe_limit]
        res = httpx_probe(probe, rate=a.rate, threads=a.threads)
        print("[3] httpx responded=%d" % len(res), file=sys.stderr)
        seen = set()
        for h, url, code, title in res:
            if h in seen:
                continue
            low = (h + " " + (title or "")).lower()
            if any(b in low for b in brands) or h in set(hit_hosts):
                seen.add(h)
                final.append((h, url, code, title))
    print("[4] final=%d" % len(final), file=sys.stderr)

    lines = []
    for it in final:
        if isinstance(it, tuple):
            h, url, code, title = it
            lines.append("%s\t%s\t%s\t%s" % (h, url, code or "", (title or "")[:80]))
        else:
            lines.append(it)
    text = "\n".join(lines[: a.limit]) + "\n"
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)
        print("[5] wrote %s" % a.out, file=sys.stderr)
    print(text, end="")

    # 5) 建任务
    if a.create:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import amx
        if not (a.name and a.goal):
            raise SystemExit("--create 需要 --name 和 --goal")
        rules = [{"enabled": True, "action": "allow", "kind": "exact_domain", "pattern": h,
                  "note": "ARTEX-Max 数据源/OOB"} for h in
                 ("services.nvd.nist.gov", "cisa.gov", "www.cisa.gov", "api.osv.dev", "api.github.com",
                  "oast.pro", "oast.live", "oast.site", "oast.online", "oast.fun", "fofa.info")]
        t = amx.call("POST", "/api/tasks", {"name": a.name, "description": a.name, "goal": a.goal,
                                            "timeout_seconds": 3600, "seed_first_intent": True,
                                            "turbo": True, "coverage_enabled": True,
                                            "intercept_rules": rules})
        tid = t.get("id") or (t.get("task") or {}).get("id")
        print("[6] task id: %s" % tid, file=sys.stderr)
        for r0 in roots:
            try:
                amx.call("POST", "/api/tasks/%s/scope" % tid,
                         {"kind": "root_domain", "value": r0, "reason": "company_scope.py 自动范围"})
            except SystemExit as e:
                print(" scope err %s: %s" % (r0, str(e)[:120]), file=sys.stderr)


if __name__ == "__main__":
    main()
