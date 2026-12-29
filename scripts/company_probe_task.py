#!/usr/bin/env python3
"""company_probe_task.py —— “第二遍兜底”：让 ARTEX 用 LLM+搜索 找公司域名候选（只查不打）

两种模式：
  1) 情报模式（默认）：给公司名 → 建一个只做被动情报的任务 → 等它跑完 → 抽出候选根域清单（带证据）
       python3 scripts/company_probe_task.py --company "某某科技" --brand "某某科技,xxkj"
     产出：/tmp/candidates_<slug>.txt  + 屏幕打印
  2) 开打模式（你看完清单、选定根域后）：
       python3 scripts/company_probe_task.py --engage --roots a.com,b.com \
           --name "某某科技 SRC" --goal "对授权范围做黑盒测试，找可复现漏洞"
     直接建正式渗透任务（写 scope + 数据源 allow 规则）

安全设计：情报任务的 scope 为空，出口白名单只放行被动数据源 → worker 即使想打也没有路由；
goal 里也明确禁止 add_task_scope / 任何主动请求。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import amx

PASSIVE = [
    "crt.sh", "rapiddns.io", "otx.alienvault.com", "urlscan.io",
    "api.hackertarget.com", "api.threatminer.org", "api.certspotter.com",
    "web.archive.org", "archive.org", "api.osv.dev", "api.github.com", "fofa.info",
]
DATASRC = PASSIVE + ["services.nvd.nist.gov", "cisa.gov", "www.cisa.gov",
                     "oast.pro", "oast.live", "oast.site", "oast.online", "oast.fun"]
DOMAIN_RE = re.compile(r"\b((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?:com|cn|net|org|io|co|cc|top|vip|xyz|info|biz|me|tv|ai|app|dev|cloud|site|online|shop|tech|store|link|work|live|wang|ink|hk|tw|jp|us|uk|de|fr|ru|biz)\b)", re.I)
NOISE = {"example.com", "example.org", "test.com", "foo.com", "some.com", "github.com", "google.com",
         "baidu.com", "wikipedia.org", "microsoft.com", "qq.com", "weixin.qq.com", "qqmail.com",
         "sina.com", "sohu.com", "163.com", "taobao.com", "aliyun.com", "amap.com", "crt.sh",
         "urlscan.io", "rapiddns.io", "hackertarget.com", "threatminer.org", "certspotter.com",
         "osv.dev", "fofa.info", "nist.gov", "cisa.gov", "oast.pro", "archive.org", "w3.org",
         "schemas.android.com", "goo.gl", "bit.ly", "cloudflare.com", "apache.org", "python.org"}


def allow(rules_list):
    return [{"enabled": True, "action": "allow", "kind": "exact_domain", "pattern": h,
             "note": "ARTEX-Max 数据源/被动情报源"} for h in rules_list]


def psql(sql):
    r = subprocess.run(["docker", "exec", "baa-artex-postgres-1", "psql", "-U", "artex", "-d", "artex",
                        "-tAc", sql], capture_output=True, text=True)
    return r.stdout.strip()


def slug(s):
    return re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "_", s)[:40].strip("_")


def extract_facts(tid, out, brands):
    """从情报任务的 fact 里抽候选根域（置信度/极性判定），分组输出。"""
    eid = psql("select exploration_id from tasks where id='%s'" % tid)
    rows = psql("select coalesce(payload->>'summary','') || ' || ' || coalesce(payload->>'detail','') "
                "from exploration_nodes where exploration_id=%s and kind='fact' order by id" % int(eid or 0))
    keep, drop = {}, {}
    for line in rows.split("\n"):
        if not line.strip():
            continue
        m = DOMAIN_RE.search(line)
        if not m:
            continue
        d = m.group(1).lower().strip(".")
        # 只要根域（两个标签 + 常见后缀），跳过子域
        parts = d.split(".")
        if len(parts) > 3 or (len(parts) == 3 and parts[-2] not in ("com", "net", "org", "gov", "edu")):
            continue
        if d in NOISE:
            continue
        tag = "高" if ("置信度：高" in line or "置信度: 高" in line) else (
            "低" if ("置信度：低" in line or "置信度: 低" in line) else "中")
        neg = any(k in line for k in ("非官方", "否定", "无任何", "不属于", "未确认", "很可能非", "疑似"))
        rec = (tag, line.strip()[:150])
        tgt = drop if (neg or tag == "低") else keep
        if d not in tgt or (tag == "高" and tgt[d][0] != "高"):
            tgt[d] = rec
    for d in list(drop):
        if d in keep:
            drop.pop(d, None)
    bk = sorted(keep, key=lambda x: (0 if keep[x][0] == "高" else 1, x))
    bd = sorted(drop)
    with open(out, "w", encoding="utf-8") as f:
        f.write("# task %s | 品牌: %s\n" % (tid, ",".join(brands)))
        f.write("# ---- 建议核对后可选（置信度 高/中）----\n")
        for d in bk:
            f.write("%s\t%s\t%s\n" % (d, keep[d][0], keep[d][1].replace("\n", " ")))
        f.write("# ---- 排除/待定（低置信或非官方）----\n")
        for d in bd:
            f.write("%s\t%s\t%s\n" % (d, drop[d][0], drop[d][1].replace("\n", " ")))
    print("candidates: keep=%d drop=%d -> %s" % (len(bk), len(bd), out))
    for d in bk:
        print("  +", d, keep[d][0])
    for d in bd:
        print("  -", d, drop[d][0])


def probe(args):
    brands = [b.strip() for b in (args.brand or [args.company]) if b.strip()]
    goal = (
        "【只做被动情报，绝不主动探测】\n"
        "目标：查清「%s」（品牌词/别名：%s）这家公司可能拥有哪些域名。\n"
        "要求：\n"
        "1) 只用被动公开数据源：crt.sh 证书透明（关键字 %%公司名%%/%%品牌词%%）、web_search 联网搜索、"
        "otx.alienvault.com、urlscan.io、api.hackertarget.com、api.threatminer.org、web.archive.org、"
        "rapiddns.io 等；\n"
        "2) 每个候选根域都要给证据（哪条证书里出现、哪条搜索结果显示它是该公司官网/招聘/备案）；\n"
        "3) 用 record_fact 记录候选根域清单（每条一个 fact：域名 + 证据 + 置信度 高/中/低）；\n"
        "4) **严禁**：调用 add_task_scope、insert_assets、任何 HTTP 请求工具或 Bash 爬虫；"
        "不要尝试访问任何域名（本任务 scope 为空，出口只放行被动数据源）；\n"
        "5) 结束时在回答里列出最终候选根域清单。"
        % (args.company, "、".join(brands))
    ) + " [targetless]"
    body = {
        "name": "情报: %s 域名候选（只查不打）" % args.company,
        "description": "被动情报：公司名 -> 候选根域清单，供人工确认",
        "goal": goal,
        "timeout_seconds": args.timeout,
        "seed_first_intent": True,
        "turbo": True,
        "coverage_enabled": False,
        "intercept_rules": allow(DATASRC),
    }
    t = amx.call("POST", "/api/tasks", body)
    tid = str(t.get("id") or (t.get("task") or {}).get("id") or "")
    print("probe task:", tid, flush=True)

    st = None
    for i in range(args.timeout // 10):
        time.sleep(10)
        r = amx.call("GET", "/api/tasks/" + tid)
        st = r.get("status")
        if i % 3 == 0 or st not in ("running", "created"):
            print("  t+%ds %s" % ((i + 1) * 10, st), flush=True)
        if st in ("done", "failed", "timeout", "stopped"):
            break
    print("probe status:", st)

    # 从 exploration 的 fact 里抽候选根域（分组：可选用 / 排除待定）
    out = args.out or ("/tmp/candidates_%s.txt" % slug(args.company))
    extract_facts(tid, out, brands)
    if args.archive:
        try:
            amx.call("POST", "/api/tasks/%s/archive" % tid, {})
            print("archived", tid)
        except SystemExit as e:
            print("archive err", str(e)[:100])


def engage(args):
    roots = [r.strip().lower().lstrip("*.") for r in (args.roots or []) if r.strip()]
    if not roots:
        raise SystemExit("--engage 需要 --roots a.com,b.com")
    body = {
        "name": args.name or "SRC: %s" % roots[0],
        "description": args.name or "SRC",
        "goal": args.goal,
        "timeout_seconds": args.timeout,
        "seed_first_intent": True,
        "turbo": True,
        "coverage_enabled": True,
        "intercept_rules": allow(DATASRC),
    }
    t = amx.call("POST", "/api/tasks", body)
    tid = str(t.get("id") or (t.get("task") or {}).get("id") or "")
    print("engagement task:", tid)
    for r0 in roots:
        try:
            out = amx.call("POST", "/api/tasks/%s/scope" % tid,
                           {"kind": "root_domain", "value": r0, "reason": "人工确认的候选根域"})
            print("  scope ok", r0, str(out)[:60])
        except SystemExit as e:
            print("  scope ERR", r0, str(e)[:120])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--company", default="", help="公司名（情报模式）")
    ap.add_argument("--brand", action="append", default=[], help="品牌词/别名，可多次")
    ap.add_argument("--out", default="", help="候选清单输出路径")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--archive", action="store_true", help="情报任务跑完自动归档")
    ap.add_argument("--engage", action="store_true", help="第二种模式：用人工确认的根域建正式任务")
    ap.add_argument("--roots", default="", help="逗号分隔的根域（--engage）")
    ap.add_argument("--name", default="")
    ap.add_argument("--goal", default="")
    ap.add_argument("--extract", default="", help="只抽已跑完任务(tid)的候选清单，不新建任务")
    a = ap.parse_args()
    if a.extract:
        out = a.out or ("/tmp/candidates_task%s.txt" % a.extract)
        extract_facts(a.extract, out, a.brand or ([] if not a.company else [a.company]))
        return
    if a.engage:
        a.roots = [x for x in a.roots.split(",")] if isinstance(a.roots, str) else a.roots
        if not a.goal:
            raise SystemExit("--engage 需要 --goal")
        engage(a)
    else:
        if not a.company:
            raise SystemExit("情报模式需要 --company")
        probe(a)


if __name__ == "__main__":
    main()
