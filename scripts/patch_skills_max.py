#!/usr/bin/env python3
"""ARTEX-Max 第二步：修正/重建 skill 的兼容说明块（去掉已确认存在的平台同名工具；listener_* 指到内置 dnslog）。"""
import os
import re

SK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills")
PREFIX = "## 兼容说明（ARTEX-Max 整合版）"

FORK_A = """active-directory-attack ai-llm-app-attack apk-reverse attack-surface-recon binary-mobile-reversing
blackgray-hunting business-fraud-testing cloud-attack-methods cloud-k8s-hunting cn-oa-hunting
component-vuln-intel java-middleware-hunting mini-program network-service-enumeration payment-security
pentest-output-standards pentest-verification rea-app-behavior-analysis rea-binary-reversing
rea-vuln-verification redteam-ops redteam-opsec smart-contract-audit source-code-hunting src-acceptance
src-hunting threat-modeling vuln-hunting web-attack-methods wireless-hardware-attack zero-day-research""".split()
FORK_B = "artex-auth-rce iot-protocols mqtt-iov satcom-recon".split()
FORK_C = """business-logic-testing container-security-testing cloud-security-audit
mobile-app-security-testing incident-response report-generation""".split()
UPSTREAM_MAIN = """ad-network-audit ai-app-security android-device android-surface binary-security-review
cloud-k8s-audit electron-fuses greybox-source homoglyph""".split()

MAP = {
    "search_vulns": "mcp__artex-intel__search_vulns",
    "get_vuln": "mcp__artex-intel__get_vuln",
    "get_poc": "mcp__artex-intel__get_poc",
    "js_audit": "mcp__artex-js__js_audit",
    "auth_request": "mcp__artex-authdiff__auth_request",
    "diff_responses": "mcp__artex-authdiff__diff_responses",
}

# 平台确认存在的同名工具（不写进兼容说明）：record_fact report_finding insert_assets list_assets
# list_companies list_untested_assets add_task_scope add_company_scope add_hint add_intent graph_overview
# traffic_search traffic_get traffic_messages traffic_blob traffic_surface ingest_scan_output ingest_bbot
# save_task_credential list_task_credentials steer_work kill_work spawn_task set_goals set_constraints
# goal_met prove_goal bind_finding_traffic ask_operator diff_identity dnslog
SUBST = {
    "save_evidence": "证据落盘任务工作区文件，再在 report_finding 的 evidence 字段引用（流量由录制代理自动留痕）",
    "http_probe": "Bash 用 curl / httpx（镜像内置）",
    "http_request": "Bash 用 curl（或 mcp__artex-authdiff__auth_request）",
    "scan_with_nuclei": "Bash 直接 nuclei（模板已内置 /opt/nuclei-templates），或走 nuclei-scan 技能",
    "listener_start": "用平台内置 `dnslog` 工具起 DNSLog OOB（外部 interactsh 亦可）",
    "listener_sessions": "用平台内置 `dnslog` 工具查回调记录",
    "job_start": "用 Bash 后台起任务并落日志文件",
    "session_login": "用 Bash + curl 自行保养会话（或 `mcp__artex-authdiff__auth_request` register=true 登记凭据组）",
    "evidence_check": "用 src-acceptance 的 13 项自查表自检",
    "miniapp_audit": "Bash 解包小程序包（wxapkg）后跑 `mcp__artex-js__js_audit`",
    "inspect_analysis_view": "REA MCP 专有工具；未配 REA 时改用 ghidra / rea 技能的本地 CLI（ghidra headless、jadx、radare2）",
    "open_binary": "REA MCP 专有工具；改用 ghidra/rea 本地 CLI",
    "close_binary": "REA MCP 专有工具；改用本地 CLI",
    "analyze_function": "REA MCP 专有工具；改用 ghidra/rea 本地 CLI",
    "compare_functions": "REA MCP 专有工具；改用本地 CLI（radiff2 / bindiff）",
    "inspect_binary_hardening": "REA MCP 专有工具；改用本地 CLI（checksec 等）",
    "analyze_javascript_application": "REA MCP 专有工具；改用 `mcp__artex-js__js_audit`",
    "update_analysis_settings": "REA MCP 专有工具；忽略",
    "inspect_artifact": "REA MCP 专有工具；改用本地 CLI",
    "update_analysis_view": "REA MCP 专有工具；忽略",
    "get_alerts_onefox": "FOFA 查询改用 `mcp__artex-fofa__fofa_search`（需配 FOFA key）",
    "scan_ports": "Bash 用 nmap",
    "ingest_source_surface": "宿主 v0.7.2 无此工具：用 `insert_assets` + `record_fact` 把 surface JSON 写入双图",
    "ingest_android_surface": "宿主 v0.7.2 无此工具：用 `insert_assets` + `record_fact` 写入面结果",
    "traffic_ai_surface": "宿主无此流量分类工具：用 `traffic_search`/`traffic_surface` 自行筛选 AI 相关请求",
    "cve_lookup": "用 `mcp__artex-intel__search_vulns`（组件/版本 → CVE）",
}


def origin(name):
    if name in UPSTREAM_MAIN:
        return "上游 main（晚于 v0.7.2 tag 的上游主干）(AGPL-3.0)"
    if name in FORK_A:
        return "社区分支 (AGPL-3.0)"
    if name in FORK_B:
        return "社区分支 (AGPL-3.0)"
    if name in FORK_C:
        return "社区分支 (AGPL-3.0)"
    return "ARTEX v0.7.2 上游 (AGPL-3.0)"


def main():
    n = 0
    for name in sorted(os.listdir(SK)):
        p = os.path.join(SK, name, "SKILL.md")
        if not os.path.exists(p):
            continue
        t = open(p, encoding="utf-8").read()
        # 去掉旧块（到下一个一级标题前）
        if PREFIX in t:
            head, rest = t.split(PREFIX, 1)
            m = re.search(r"\n(?=# )", rest)
            rest = rest[m.end():] if m else ""
            t = head + rest
        if name not in (FORK_A + FORK_B + FORK_C + UPSTREAM_MAIN):
            # 宿主自带 skill 不动
            open(p, "w", encoding="utf-8").write(t) if PREFIX in t else None
            continue
        m = re.match(r"^---\n.*?\n---\n", t, re.S)
        fm, body = (m.group(0), t[m.end():]) if m else ("", t)
        used = sorted({k for k in SUBST if re.search(r"`" + re.escape(k) + r"`|\b" + re.escape(k) + r"\b", body)})
        mcp_used = sorted({k for k in MAP if re.search(r"mcp__artex-[a-z]+__" + re.escape(k), body)})
        lines = [PREFIX, f"来源：{origin(name)}；宿主引擎 ARTEX v0.7.2（AGPL-3.0）。"]
        if mcp_used:
            lines.append("工具已接到整合版 MCP：" + "、".join(f"`{MAP[k]}`" for k in mcp_used) + "。")
        if used:
            lines.append("以下工具本平台无同名实现，按以下方式替代：")
            lines += [f"- `{k}` → {SUBST[k]}" for k in used]
        block = "\n".join(lines) + "\n\n"
        open(p, "w", encoding="utf-8").write(fm + block + body)
        n += 1
    print("rebuilt compat blocks:", n)


if __name__ == "__main__":
    main()
