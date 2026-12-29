#!/usr/bin/env python3
"""ARTEX-Max 上游同步：
  python3 scripts/sync_pojun_skills.py           # 拉上游最新 skills 覆盖已移植的 31 个 + 重打补丁
  python3 scripts/sync_pojun_skills.py --check   # 只看有没有新 skill / 变化，不写
随后请跑 scripts/check_tool_map.py 验证工具名。
"""
import filecmp
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request

SK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills")
KEEP = """active-directory-attack ai-llm-app-attack apk-reverse attack-surface-recon binary-mobile-reversing
blackgray-hunting business-fraud-testing cloud-attack-methods cloud-k8s-hunting cn-oa-hunting
component-vuln-intel java-middleware-hunting mini-program network-service-enumeration payment-security
pentest-output-standards pentest-verification rea-app-behavior-analysis rea-binary-reversing
rea-vuln-verification redteam-ops redteam-opsec smart-contract-audit source-code-hunting src-acceptance
src-hunting threat-modeling vuln-hunting web-attack-methods wireless-hardware-attack zero-day-research""".split()
URL = "https://codeload.github.com/chu0119/Pojun/tar.gz/refs/heads/main"
TMP = "/tmp/upstream-sync"


def fetch():
    if os.path.exists(TMP + ".tgz"):
        os.remove(TMP + ".tgz")
    for attempt in range(3):
        try:
            urllib.request.urlretrieve(URL, TMP + ".tgz")
            return
        except Exception as e:
            print("retry", attempt, e)
    raise SystemExit("download failed")


def main():
    check = "--check" in sys.argv
    fetch()
    if os.path.exists(TMP):
        shutil.rmtree(TMP)
    with tarfile.open(TMP + ".tgz") as tf:
        tf.extractall("/tmp", filter="data")
    _repo = URL.split("codeload.github.com/")[1].split("/")[1]
    _branch = URL.rsplit("/", 1)[1]
    src_root = f"/tmp/{_repo}-{_branch}/skills"
    changed, new_upstream = [], []
    for name in sorted(os.listdir(src_root)):
        s = os.path.join(src_root, name, "SKILL.md")
        if not os.path.exists(s):
            continue
        if name not in KEEP:
            new_upstream.append(name)
            continue
        d = os.path.join(SK, name, "SKILL.md")
        if not os.path.exists(d) or not filecmp.cmp(s, d, shallow=False):
            changed.append(name)
            if not check:
                dst = os.path.join(SK, name)
                shutil.rmtree(dst, ignore_errors=True)
                shutil.copytree(os.path.join(src_root, name), dst)
    print("changed:", changed)
    print("upstream skills not imported (dedup or new):", new_upstream)
    if changed and not check:
        subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "patch_skills_max.py")], check=False)
        print("patches re-applied; now run scripts/check_tool_map.py")


if __name__ == "__main__":
    main()
