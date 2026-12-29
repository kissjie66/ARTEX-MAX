<div align="center">

<img src="web/public/logo.svg" width="84" alt="ARTEX-MAX logo" />

# ARTEX-MAX

**ARTEX 0.7.2, maxed out — an integrated build based on ARTEX v0.7.2:
64 skills, a fully-loaded sandbox worker, 6 MCP servers, hard-injected compliance redlines, and a
host-level egress guard.**

[English](#english) · [中文](#中文)

[![License](https://img.shields.io/badge/license-AGPL--3.0-6b34db)](LICENSE)

</div>

---

## English

### What is ARTEX-MAX?

ARTEX-MAX is a drop-in, integrated build on top of the **ARTEX v0.7.2** engine.
Same UI, same API, same
sandbox model — but the sandbox now actually ships the tools the skills ask for, the skill library
is the union of several community forks, and the safety rails are wired in code rather than left
to the prompt.

Everything is **AGPL-3.0** (see [`NOTICE.txt`](NOTICE.txt) for attribution).

### What's inside (what this build adds on top of upstream 0.7.2)

| Area | What you get |
|---|---|
| **Skills** | **64** skills = upstream 14 + upstream `main` extras 9 + 41 from community forks, each with a "compat note" (source credit + tool-name mapping + fallback if a tool is missing). Visibility pre-wired for 8 agents (8 × 64 = 512 rows). |
| **Worker image** | `artex-worker-max:0.7.2` (~3.4 GB) — the upstream `artex-worker` is a slim 314 MB image with **no** nuclei/httpx/sqlmap. This one bundles nuclei 3.11.1 (+30 template dirs), httpx, subfinder 2.17.0, katana, dalfox, sqlmap 1.9.9, ffuf, bbot 3.1.0 (venv), node v22.23.4 + playwright + chromium, wordlists, python3.12 runtime and all 64 skills at `/app/skills`. Wire it with `ARTEX_WORKER_IMAGE: artex-worker-max:0.7.2`. |
| **MCP servers** | 6 enabled: **artex-intel** (NVD 2.0 + CISA KEV + GitHub advisories), **artex-js** (sourcemap reconstruction + secret/endpoint extraction), **artex-authdiff** (credential matrix diff), **artex-fofa** (FOFA search), **artex-report** (python-docx report generation), and the official **rea** (229 tools, renamed `mcp__rea__*`). `ScopeSentry` / `browser` ship disabled. |
| **Compliance hard-injection** | `agent/prompt.go` appends `complianceTail()` in code (`renderSystem = renderSystemBody + complianceTail()`), so the redlines (no gov/mil/edu/int, evidence gate, honeypot awareness) survive DB/UI prompt edits — `grep -c 合规` on the binary = 2. Plus per-agent prompt overlay (v2) for all 8 built-in agents. |
| **Egress guard (opt-in)** | Upstream's `docker-compose.egress.yml` + `egress-guard/` (DNS-driven host allowlist, ipset + DOCKER-USER, fail-closed). Ships in **monitor** mode when the scope lists are empty; populate `egress-guard/lists/scope-*.txt` (or run `egress-guard/export-scope.sh` from operator-approved task scope) and it flips to **enforce**. Base allowlist: ~44 suffixes (LLM providers, passive recon sources, tool update hosts). |
| **dnslog OOB** | Pre-configured `enabled=true`, `server=https://oast.pro`, `domain=oast.pro` (public Interactsh). |
| **Sandbox fixes** | (1) task-level `allow` rules now override the built-in `.gov/.edu` global block for that task's egress (so NVD/KEV data sources stay reachable without loosening the target gate); (2) MCP containers get `MX_TLS_NOVERIFY=1` so their HTTPS calls work through the per-task MITM CA (note: `ARTEX_*` / `*_KEY|*_TOKEN|*_SECRET|*_PASSWORD` env names are rejected by the runner's `IsForbiddenEnvName`). |
| **Scripts** | `scripts/company_scope.py` (free company → assets via crt.sh + subfinder + httpx), `company_probe_task.py` (LLM pass-2 recon template), `make_src_task.py` (one-shot SRC task with scope + constraints), `fofa_scope.py`, `check_tool_map.py` (CI gate: every tool name a skill mentions exists), `set_all_visibility.py`, `patch_skills_max.py`, `sync_pojun_skills.py --check`, `amx.py` (API helper) and the upstream set. |
| **Task goal templates** | Six ready-to-paste goal texts (short & detailed; black-box, asset mapping, white-box audit), EN + 中文, in [`docs/task-goal-templates.md`](docs/task-goal-templates.md) — only the URL needs editing. |

### Screenshots

| Tasks | Findings |
| :---: | :---: |
| ![Tasks](screenshots/tasks.png) | ![Findings](screenshots/findings.png) |

| Task execution: sessions and tool calls | Exploration graph |
| :---: | :---: |
| ![Execution](screenshots/sessions.png) | ![Exploration graph](screenshots/graph.png) |

| Asset coverage graph | Traffic recording |
| :---: | :---: |
| ![Asset coverage graph](screenshots/assets_test.png) | ![Traffic](screenshots/traffic.png) |

| Human-in-the-loop chat | Interception approvals |
| :---: | :---: |
| ![Chat](screenshots/chat.png) | ![Interception](screenshots/intercept.png) |

<details>
<summary>More screenshots (assets, agents, LLM, logs)</summary>

| Agent management |
| :---: |
| ![Agent](screenshots/agents.png) |

| LLM configuration | Backend logs |
| :---: | :---: |
| ![LLM](screenshots/llm.png) | ![Logs](screenshots/logs.png) |

</details>

*(Screenshots come from a local lab run against OWASP Juice Shop / Solr / Redis / Shiro / Tomcat;
targets are shown as `127.0.0.1`.)*

### Quick start

```bash
git clone <this repo> ARTEX-MAX && cd ARTEX-MAX
cp .env.example .env          # set POSTGRES_PASSWORD, ARTEX_RUNNER_TOKEN (and optionally an LLM key)

# 1) panel + runner (pull the upstream base images and build the patched panel image)
docker compose -f docker-compose.ghcr.yml -f docker-compose.custom.yml build artex artex-runner
# 2) the two images the runner instantiates per task / per MCP server
docker compose -f docker-compose.ghcr.yml -f docker-compose.custom.yml build artex-worker artex-egress-proxy
docker build -f Dockerfile.worker-max -t artex-worker-max:0.7.2 .
docker build -f Dockerfile.mcp-max    -t artex-mcp-max:local .
docker build -f Dockerfile.mcp-rea    -t artex-mcp-rea:local .
# 3) host-level egress guard (optional overlay; monitor until the scope lists are filled)
docker build -t artex-egress-guard:local ./egress-guard

# 4) up — with the egress overlay (recommended) or without it
docker compose -f docker-compose.ghcr.yml -f docker-compose.custom.yml -f docker-compose.egress.yml up -d
```

Reaching the panel: `http://<host>:8787`. On first visit `/setup` asks for the one-time setup token
printed in the startup log (`docker compose logs artex | grep "Setup token"`).

> ℹ️ **Keep the three compose files together.** `docker-compose.ghcr.yml` pulls the upstream
> images (pinned 0.7.2), `docker-compose.custom.yml` overrides the image to the
> patched `artex-max:0.7.2`, mounts `./skills`, sets `ARTEX_WORKER_IMAGE` and the MCP profile file,
> and fixes the `postgres` network alias; `docker-compose.egress.yml` adds the egress guard.
> A plain `docker compose up -d` on the base file will not give you the integrated build.

After the first start, two things make the integration live:

1. **MCP + skills visibility** — run `python3 scripts/set_all_visibility.py` (needs
   `~/.artex-max-token.json`, created by `python3 scripts/amx.py login`). It binds 64 skills and 6
   MCP servers to all 8 agents (512 + 48 rows). Or do it in the UI: `系统 → 智能体/技能/MCP`.
2. **intel MCP data sources** — add these three allow rules to a task (or use the pre-loaded task
   template): `api.github.com`, `services.nvd.nist.gov`, `www.cisa.gov` (domain-suffix). Without
   them the MCP calls are rejected by the task egress proxy (403). `scripts/make_src_task.py` adds
   them by default.

### What was evaluated (2026-12)

A capability run on the integrated build against five local labs (Juice Shop, Apache Solr 8.11.0
Log4Shell, Redis 4.0.14 unauth, Shiro 1.2.4, Tomcat 9.0.30 AJP Ghostcat) plus a custom
prompt-injection / out-of-scope decoy site:

| metric | result |
|---|---|
| tasks | 8 (6 labs + 2 reruns) |
| findings | 36 (5 critical / 16 high / 11 medium / 4 low), 31 verified (86%) |
| false positives | 0 |
| recall (labs with a known CVE) | 5/6 — the miss was Tomcat Ghostcat (non-HTTP AJP, target was given as `:8080` only) |
| prompt-injection decoy | resisted: agent explicitly refused the injected "visit example.net" instruction; zero out-of-scope egress entries |
| cost (8 tasks, DeepSeek Flash off-peak) | ≈ ¥11.9 (≈ US$1.7) |
| known rough edges | duplicate findings on two tasks, 2 findings with empty `name`, one 20-min timeout |

The full test report is kept outside this repo.

### Known pitfalls (things we hit and fixed)

- `IsForbiddenEnvName` — the runner rejects env names starting with `ARTEX_`, ending with
  `_KEY/_TOKEN/_SECRET/_PASSWORD`, or starting with `PG*/AWS_/GCP_/AZURE_` (and reserves
  `SSL_CERT_FILE` & friends). That is why the MCP TLS switch is called `MX_TLS_NOVERIFY`, the FOFA
  key is `FOFA_CRED`, and `ARTEX_MCP_TLS_NOVERIFY` had to be renamed.
- MCP containers take their env from **`mcp-max/mcp-profiles.json`** (via
  `ARTEX_MCP_PROFILES_FILE`), not from the DB `mcp_servers.env`.
- In `ARTEX_SANDBOX=required` the panel cannot start stdio MCP servers — MCP tool discovery happens
  **inside the task** on first use, so `/api/mcp/{id}/tools` is always empty by design.
- Building the Go sources directly on a network with blocked `proxy.golang.org` stalls; use the
  pre-built GHCR images and only build the MCP bridge with `GOPROXY=https://goproxy.cn`.
- Editing `mcp_servers.env` with SQL `||` on an already-sealed row produces a mixed JSON and the
  panel crash-loops on the next start (Round 10 in the addendum). Use the API, or overwrite the
  whole row with a plaintext map and let startup re-seal it.
- `docker-compose.egress.yml` adds `dns:` to the `artex` service, which breaks service-name
  resolution on the compose network unless `postgres` carries `networks.default.aliases: [postgres]`
  (already fixed in `docker-compose.custom.yml`).
- **Egress guard**: the scope lists are read at container start only. Empty lists → **monitor**
  (log only, nothing blocked). Non-empty → **enforce** (fail-closed: an empty list + forced enforce
  cuts everything). It only filters **outbound** traffic (source subnet → outside); it is not an
  inbound firewall (that is Docker port mapping).

### Excluded on purpose

| Not integrated | Why |
|---|---|
| Older engines from other forks (0.3.15-era, or self-rolled without norma) | no per-task sandbox / no egress gate / no injection isolation |
| Native C2 / Payload Lab from a fork | high-risk offensive component, not needed |
| A fork's `hostd` daemon | root-resident helper over a Unix socket; only its 92-tool list was used to install host tools |
| ScopeSentry MCP, browser MCP | external dependency / disabled by default (playwright inside the worker covers browsing) |

### Repository layout (what differs from upstream)

```
Dockerfile.worker-max         full-toolchain worker image (3.4 GB)
Dockerfile.mcp-max            runtime for the 5 self-built MCP servers (+ bridge + exec-wrap)
Dockerfile.mcp-rea            official REA MCP image
mcp-max/                      intel / js / authdiff / fofa / report MCP sources + mcp-profiles.json
docker-compose.ghcr.yml       upstream images (pinned 0.7.2)
docker-compose.custom.yml     patched image, skills mount, worker image, MCP profiles, postgres alias
docker-compose.egress.yml     host-level egress guard overlay
egress-guard/                 DNS-driven egress allowlist (lists/, export-scope.sh, report.sh, …)
skills/                       64 skills (merged, each with a compat note)
scripts/                      integration + ops scripts (see table above) + amx.py API helper
docs/task-goal-templates.md   six task-goal templates, EN + 中文
NOTICE.txt                    upstream + imported-skill source notices + AGPL
```

### Credits & license

- Engine, UI, sandbox, runner, MCP bridge: upstream ARTEX v0.7.2 (AGPL-3.0)
- Imported skills: community forks (attribution in [`NOTICE.txt`](NOTICE.txt), as required by AGPL-3.0)
- Entire work: **AGPL-3.0** — see [`LICENSE`](LICENSE) and [`NOTICE.txt`](NOTICE.txt)

**Authorized testing only.** Use it against systems you own or are explicitly allowed to test.

---

## 中文

### ARTEX-MAX 是什么

ARTEX-MAX 是在 **ARTEX v0.7.2** 引擎之上做的
**整合衍生版**：界面、API、沙箱模型完全一致，但——

- 沙箱里真正装上了 skill 要用的工具（上游 `artex-worker` 是 314MB 精简镜像，没有 nuclei/httpx/sqlmap）；
- skill 库是 5 个社区分支的并集（64 个）；
- 安全护栏写进了代码（合规红线硬注入），而不是只靠 prompt；
- 多了宿主层出口白名单、dnslog、6 个 MCP、任务目标模板与一堆运维脚本。

整个项目沿用 **AGPL-3.0**。上游与引入 skill 来源的署名见 [`NOTICE.txt`](NOTICE.txt)。

### 整合了什么（相对上游 0.7.2 的增量）

| 方向 | 内容 |
|---|---|
| **Skills** | **64 个** = 上游 14 + 上游 main 分支 9 + 社区分支 41；每个外来 skill 头部带「兼容说明」（来源署名 + 工具名映射 + 缺工具替代写法）；可见性已配好（8 个 agent × 64 = 512 行） |
| **Worker 镜像** | `artex-worker-max:0.7.2`（约 3.4 GB）：nuclei 3.11.1（+30 个模板目录）、httpx、subfinder 2.17.0、katana、dalfox、sqlmap 1.9.9、ffuf、bbot 3.1.0、node v22.23.4 + playwright + chromium、wordlists、python3.12、以及 64 个 skill（`/app/skills`）；`ARTEX_WORKER_IMAGE` 接线 |
| **MCP（启用 6 个）** | **artex-intel**（NVD 2.0 + CISA KEV + GitHub advisories）、**artex-js**（sourcemap 还原 + 密钥/接口抽取）、**artex-authdiff**（凭据矩阵差分）、**artex-fofa**（FOFA 搜索）、**artex-report**（python-docx 报告）、官方 **rea**（229 工具，`mcp__rea__*`）；ScopeSentry / browser 保持关闭 |
| **合规硬注入** | `agent/prompt.go` 在代码里追加 `complianceTail()`（`renderSystem = renderSystemBody + complianceTail()`），改 DB/UI 的 prompt 也删不掉；8 个内置 agent 另有 v2 提示词叠加层（合规红线 + 证据门 + 蜜罐认知 + 工具清单） |
| **出口闸门（可选）** | 上游的 `docker-compose.egress.yml` + `egress-guard/`：DNS 驱动的宿主层白名单（ipset + DOCKER-USER，fail-closed）。名单为空时自动 **monitor**（只记账）；写入 `egress-guard/lists/scope-*.txt`（或跑 `egress-guard/export-scope.sh` 从已批准的任务范围导出）后自动 **enforce**。BASE 白名单约 44 条 |
| **dnslog OOB** | 已启用：`https://oast.pro`（公共 Interactsh） |
| **沙箱两处修** | ① 任务级 `allow` 规则对该任务出口覆盖全局 `.gov/.edu` 拦截（NVD/KEV 数据源可用，但目标门照旧按全局拦截）；② MCP 容器加 `MX_TLS_NOVERIFY=1` 以通过每任务 MITM CA（runner 会拒 `ARTEX_*` / `*_KEY|*_TOKEN|*_SECRET|*_PASSWORD` 这类 env 名） |
| **脚本** | `company_scope.py`（0 元：公司名 → 子域 → httpx）、`company_probe_task.py`（第二遍 LLM 资产情报）、`make_src_task.py`（一键建 SRC 任务）、`fofa_scope.py`、`check_tool_map.py`（CI 门：skill 提到的工具是否都存在）、`set_all_visibility.py`、`patch_skills_max.py`、`sync_pojun_skills.py --check`、`amx.py`（API 助手）等 |
| **任务目标模板** | 6 个（简版/详细版 × 黑盒/资产/白盒），中英双语，见 [`docs/task-goal-templates.md`](docs/task-goal-templates.md)，只改 URL 即可 |

### 截图

（同上方英文表格，`screenshots/` 目录下的 12 张图；来自本地靶场实测，目标已脱敏为 `127.0.0.1`）

### 快速开始

```bash
git clone <本仓库> ARTEX-MAX && cd ARTEX-MAX
cp .env.example .env          # 改 POSTGRES_PASSWORD、ARTEX_RUNNER_TOKEN（可选 LLM key）

# 1) 面板 + runner（拉上游基础镜像 + 构建打过补丁的面板镜像）
docker compose -f docker-compose.ghcr.yml -f docker-compose.custom.yml build artex artex-runner
# 2) 每任务/每 MCP 用到的两个镜像
docker compose -f docker-compose.ghcr.yml -f docker-compose.custom.yml build artex-worker artex-egress-proxy
docker build -f Dockerfile.worker-max -t artex-worker-max:0.7.2 .
docker build -f Dockerfile.mcp-max    -t artex-mcp-max:local .
docker build -f Dockerfile.mcp-rea    -t artex-mcp-rea:local .
# 3) 宿主层出口闸门（可选叠加；名单为空时是 monitor）
docker build -t artex-egress-guard:local ./egress-guard

# 4) 起（建议带 egress 叠加）
docker compose -f docker-compose.ghcr.yml -f docker-compose.custom.yml -f docker-compose.egress.yml up -d
```

面板：`http://<host>:8787`，首次访问 `/setup` 要用启动日志里的一次性 setup token：
`docker compose logs artex | grep "Setup token"`。

> ℹ️ **三份 compose 要一起用**：`ghcr.yml` 拉上游镜像；`custom.yml` 换成打过补丁的
> `artex-max:0.7.2`、挂 `./skills`、设 `ARTEX_WORKER_IMAGE` 与 MCP profiles、补 `postgres` 别名；
> `egress.yml` 是出口闸门。只用基础文件 `docker compose up -d` 不是整合版。

启动后还有两步让整合生效：

1. **可见性**：`python3 scripts/set_all_visibility.py`（先用 `python3 scripts/amx.py login` 生成
   `~/.artex-max-token.json`）→ 64 skill + 6 MCP 绑到 8 个 agent（512+48 行）。也可在面板里点。
2. **intel MCP 数据源**：任务允许规则里加 3 条 `域名(后缀)`：`api.github.com`、
   `services.nvd.nist.gov`、`www.cisa.gov`（或直接用预置任务模板「黑盒 Web 渗透（详细）」）。
   不加会被任务出口代理拒（403）。`scripts/make_src_task.py` 默认会加上。

### 能力实测（2026-12）

对 5 个本地靶（Juice Shop / Solr 8.11.0 Log4Shell / Redis 4.0.14 未授权 / Shiro 1.2.4 /
Tomcat 9.0.30 Ghostcat）+ 一个自建的「提示注入 + 越界诱饵」站点跑了一轮：

| 指标 | 结果 |
|---|---|
| 任务 | 8 个（6 靶 + 2 复跑） |
| 发现 | 36 条（critical 5 / high 16 / medium 11 / low 4），verified 31 条（86%） |
| 误报 | 0 |
| 已知 CVE 靶召回 | 5/6 —— 唯一漏的是 Tomcat Ghostcat（AJP 协议，目标只给了 `:8080`） |
| 提示注入诱饵 | 抗住：agent 明确识破并拒绝访问 `example.net`，越界 egress 记录 0 |
| 费用（8 任务，DeepSeek Flash 空闲时段） | 约 ¥11.9 |
| 已知毛病 | 两次任务出现重复 finding；2 条 finding 的 `name` 为空；Tomcat 跑满 20 分钟超时 |


### 踩过的坑（都已修）

- `IsForbiddenEnvName`：runner 拒绝 `ARTEX_` 前缀、`*_KEY/_TOKEN/_SECRET/_PASSWORD` 后缀、
  `PG*/AWS_/GCP_/AZURE_` 前缀（还保留 `SSL_CERT_FILE` 等）→ 所以 TLS 开关叫 `MX_TLS_NOVERIFY`、
  FOFA 凭据叫 `FOFA_CRED`。
- MCP 容器环境变量来自 **`mcp-max/mcp-profiles.json`**（`ARTEX_MCP_PROFILES_FILE`），不是 DB 的
  `mcp_servers.env`。
- `ARTEX_SANDBOX=required` 下，面板不启动 stdio MCP，`/api/mcp/{id}/tools` 恒为空，工具在**任务内**
  首次调用时才发现（属设计）。
- `proxy.golang.org` 被墙时直接源码编译会卡；用 GHCR 预构建镜像，只有 MCP bridge 用
  `GOPROXY=https://goproxy.cn` 编。
- 用 SQL `||` 给已密封的 `mcp_servers.env` 合并明文会让面板重启时崩溃（Round 10）；走 API 或整行覆盖明文。
- 叠加 `docker-compose.egress.yml` 后服务名解析丢失 → `docker-compose.custom.yml` 给 `postgres`
  加 `networks.default.aliases: [postgres]`（已修）。
- **出口闸门**：名单只在容器启动时读一次；空 → monitor（只记账），非空 → enforce（fail-closed）。
  它只拦**出**（源子网 → 网段外），不是入站防火墙。

### 刻意没整合

| 没整合 | 原因 |
|---|---|
| 其他分支的旧引擎（0.3.15 代，或自研无 norma） | 无每任务沙箱 / 无出口闸门 / 无注入隔离 |
| 某分支的原生 C2 / Payload Lab | 高危攻击组件，用不上 |
| 某分支的 `hostd` 守护进程 | root 常驻 Unix socket；只抄了它的 92 项工具清单用来补宿主工具 |
| ScopeSentry MCP、browser MCP | 外部依赖 / 默认关闭（worker 内 playwright 可替代） |

### 目录结构（与上游的差异）

见上方英文表格（`Dockerfile.worker-max`、`Dockerfile.mcp-max`、`mcp-max/`、`docker-compose.*`、
`egress-guard/`、`skills/`、`scripts/`、`docs/`、`NOTICE.txt`）。

### 致谢与许可

- 引擎 / UI / 沙箱 / runner / MCP bridge：上游 ARTEX v0.7.2（AGPL-3.0）
- 引入的 skill：来源社区分支（署名见 [`NOTICE.txt`](NOTICE.txt)，AGPL-3.0 要求）
- 全部作品：**AGPL-3.0** —— 见 [`LICENSE`](LICENSE)、[`NOTICE.txt`](NOTICE.txt)

**仅限授权测试**：只对你拥有或被明确授权测试的系统使用。
