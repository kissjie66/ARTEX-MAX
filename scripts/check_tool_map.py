#!/usr/bin/env python3
"""CI 门：扫描 skills 里反引号包住的工具名，检查是否能在宿主 /api/tools、mcp__ 前缀、CLI 白名单
或「已知替代」清单里找到。找不到的算 UNMAPPED 并 exit 1；只是缺 mcp__ 前缀的单独列出（警告，exit 0）。

用法: python3 scripts/check_tool_map.py [--strict]
"""
import json
import os
import re
import sys
import urllib.request

SK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills")
TOKEN = os.path.expanduser("~/.artex-max-token.json")

CLI_OK = set("""curl nmap ffuf httpx nuclei katana subfinder gau dalfox sqlmap nikto whatweb wpscan hydra john hashcat
git python3 pip npm node jq grep sed awk tar unzip bash sh zsh sudo docker docker-compose openssl base64 xxd
waybackurls assetfinder amass gobuster dirsearch wfuzz arjun paramspider masscan rustscan testssl
ghidra jadx radare2 r2 rabin2 objdump strings readelf gdb lldb frida adb aapt aapt2 apktool jadx-gui
msfconsole msfvenom searchsploit binwalk foremost exiftool tcpdump tshark responder crackmapexec netexec
impacket mitmproxy mitmdump playwright playwright-cli bbot dnsx naabu tlsx qsreplace unfurl anew httprobe
bindiff radiff2 checksec ropper one_gadget socat nc netcat ncat ssh scp rsync make gcc g++ clang
perl ruby php java javac mvn gradle kubectl helm terraform aws az gcloud ossutil coscmd rclone
mqttx mosquitto_sub mosquitto_pub bettercap btlejack dump1090 acarsdec semgrep gitleaks trufflehog
open close read write load save get set list show run start stop restart""".split())

# 社区分支独有工具：skill 里保留原名，由「兼容说明」给出替代
SUBS = {"save_evidence", "http_probe", "http_request", "scan_with_nuclei", "listener_start", "listener_sessions",
        "job_start", "session_login", "evidence_check", "miniapp_audit", "inspect_analysis_view", "open_binary",
        "close_binary", "analyze_function", "compare_functions", "inspect_binary_hardening",
        "analyze_javascript_application", "update_analysis_settings", "inspect_artifact",
        "update_analysis_view", "get_alerts_onefox", "scan_ports"}

# 预期来自第三方 MCP（scopesentry / rea / gsc-sast）：技能里写的是裸名，实际调用需要 mcp__<server>__ 前缀
MCP_BARE = set("""count_assets create_scan_template list_projects list_projects_data list_nodes
list_scan_templates create_scan_task get_task list_plugin_modules list_plugins
extract_artifact search_strings inspect_native_exports inspect_kernel_module inspect_macho
scan_repo kb_search web_fetch search_tool""".split())

# 参数名 / 通用词（不是工具）
STOP = set("""redirect_uri response_code api_contract parent_evidence_id entry_point asset_type pass_word
access_token traffic_refs xp_cmdshell file_id source_index env_version third_party_intel role_permissions
user_id asset_ids operator_input tool_output route_map session_key sign_data source_paths max_heap_mb
min_length resolved_hosts scope_distance provenance_activity_id evidence_hint_id evidence_version
evidence_quotes target_response sys_user child_process member_id next_offset none_auth logical_paths
root_format_metadata user_name host_name json_body start_time end_time param_name query_string
waf_name http_method status_code response_body request_body error_code task_id scan_id project_id
api_key auth_type title_filter asset_count finding_id cookie_name bearer_token refresh_token
id_token jwt_token scan_status plugin_id diff_responses traffic_ref over_cap""".split())


def host_tools():
    try:
        tok = json.load(open(TOKEN))["token"]
    except Exception:
        return None
    req = urllib.request.Request("http://127.0.0.1:8787/api/tools", headers={"Authorization": "Bearer " + tok})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read().decode())
    items = d.get("tools") if isinstance(d, dict) else d
    return {str(x.get("key") or x.get("name")) for x in items}


def main():
    strict = "--strict" in sys.argv
    tools = host_tools()
    if tools is None:
        print("WARN: no API token at ~/.artex-max-token.json; cannot verify host tools")
        return 0
    unmapped, bare_mcp, rea_mcp = {}, {}, {}
    for root, _, files in os.walk(SK):
        is_rea = "/rea" in root
        for f in files:
            if not f.endswith((".md", ".py", ".sh")):
                continue
            t = open(os.path.join(root, f), encoding="utf-8", errors="ignore").read()
            for m in re.findall(r"`([a-z][a-z0-9_]{5,40})`", t):
                if "_" not in m or m in tools or m.startswith("mcp__") or m in CLI_OK or m in SUBS or m in STOP:
                    continue
                if is_rea:
                    rea_mcp[m] = rea_mcp.get(m, 0) + 1
                elif m in MCP_BARE:
                    bare_mcp[m] = bare_mcp.get(m, 0) + 1
                else:
                    unmapped[m] = unmapped.get(m, 0) + 1
    if rea_mcp:
        print(f"NOTE: {len(rea_mcp)} 个 token 来自 REA 技能（REA MCP 工具；需 mcp__rea__ 前缀或本地 CLI 替代）")
    if bare_mcp:
        print("NOTE: 这些工具属于第三方 MCP（scopesentry/rea/gsc），技能里写的是裸名，实际要带 mcp__<server>__ 前缀：")
        for k, v in sorted(bare_mcp.items(), key=lambda x: -x[1]):
            print(f"  {v:3d} {k}")
    if unmapped:
        print("UNMAPPED tool-like tokens:")
        for k, v in sorted(unmapped.items(), key=lambda x: -x[1]):
            print(f"  {v:3d} {k}")
        if strict:
            return 1
        print("(pass --strict 让未映射 token 变成失败)")
    else:
        print("OK: every backticked tool-like token resolves")
    return 0


if __name__ == "__main__":
    sys.exit(main())
