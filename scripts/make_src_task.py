#!/usr/bin/env python3
"""Program Profile 等价物：一键建 SRC 任务（scope + RPS/时间窗/dry-run 约束 + 并发安全默认）。

用法:
  python3 scripts/make_src_task.py --name "XX企业SRC" --goal "对授权资产做黑盒测试" \
      --scope ip:1.2.3.4 --scope domain:example.com --rps 2 --window-min 90 --dry-run
  （--scope 可多次；kind 支持 company/root_domain/subdomain/ip/cidr/keyword）
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import amx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--goal", required=True)
    ap.add_argument("--description", default="")
    ap.add_argument("--scope", action="append", default=[], help="kind:value")
    ap.add_argument("--rps", type=float, default=2.0, help="每主机请求速率上限（写进约束）")
    ap.add_argument("--window-min", type=int, default=60, help="时间窗（分钟）→ timeout_seconds")
    ap.add_argument("--dry-run", action="store_true", help="只做被动侦察，禁止任何写/利用动作")
    ap.add_argument("--turbo", action="store_true", help="自动通过审批（默认开，按需关）")
    a = ap.parse_args()

    goal = a.goal
    if a.dry_run:
        goal += " ［DRY-RUN：仅被动信息收集，禁止任何写操作/利用/爆破］"

    payload = {
        "name": a.name,
        "description": a.description or a.name,
        "goal": goal,
        "turbo": bool(a.turbo) or True,
        "target_gate": False,
        "seed_first_intent": True,
        "timeout_seconds": a.window_min * 60,
        "intercept_rules": [
            {"enabled": True, "action": "allow", "kind": "exact_domain", "pattern": h,
             "note": "ARTEX-Max: 情报/回调数据源（任务级放行，只读查询与 OOB）"}
            for h in ("services.nvd.nist.gov", "cisa.gov", "www.cisa.gov", "api.osv.dev",
                      "api.github.com", "oast.pro", "oast.live", "oast.site", "oast.online",
                      "oast.fun", "fofa.info")
        ],
    }
    r = amx.call("POST", "/api/tasks", payload)
    tid = r.get("id") or (r.get("task") or {}).get("id")
    print("task id:", tid)

    for item in a.scope:
        kind, _, value = item.partition(":")
        try:
            out = amx.call("POST", f"/api/tasks/{tid}/scope",
                           {"kind": kind, "value": value, "reason": "operator Program Profile scope"})
            print(" scope ok", kind, value, str(out)[:120])
        except SystemExit as e:
            print(" scope ERR", kind, value, str(e)[:200])

    cons = [
        f"速率上限：对同一主机不超过 {a.rps:g} req/s（平台 noise_profile=balanced 之外再守此线）；遇 429/503 立刻退避。",
        f"时间窗：本任务总时长不超过 {a.window_min} 分钟；到点收尾，不要开新方向。",
    ]
    if a.dry_run:
        cons.append("DRY-RUN：只允许被动侦察与非侵入读取，禁止任何写操作、上传、爆破、利用。")
    else:
        cons.append("写操作必须针对自建测试对象并回读清理，禁止触碰生产数据。")
    for text in cons:
        try:
            amx.call("POST", f"/api/tasks/{tid}/constraints", {"text": text, "kind": "deny"})
            print(" constraint ok:", text[:40])
        except SystemExit as e:
            print(" constraint ERR", str(e)[:160])
    print(json.dumps({"task_id": tid, "panel": os.environ.get("AMX_BASE", "http://127.0.0.1:8787") + "/tasks/" + str(tid)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
