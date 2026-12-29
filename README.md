<div align="center">

<img src="web/public/logo.svg" width="84" alt="ARTEX-MAX logo" />

# ARTEX-MAX

**ARTEX-MAX 是在 ARTEX v0.7.2 引擎之上做的整合衍生版。**

</div>

---

## 截图

| 任务列表 | 漏洞发现 |
| :---: | :---: |
| ![任务](screenshots/tasks.png) | ![漏洞](screenshots/findings.png) |

| 任务执行：会话与工具调用 | 探索图谱 |
| :---: | :---: |
| ![执行](screenshots/sessions.png) | ![图谱](screenshots/graph.png) |

| 资产覆盖图谱 | 流量录制 |
| :---: | :---: |
| ![资产](screenshots/assets_test.png) | ![流量](screenshots/traffic.png) |

| 人机对话 | 拦截审批 |
| :---: | :---: |
| ![对话](screenshots/chat.png) | ![拦截](screenshots/intercept.png) |

<details>
<summary>更多截图（Agent 管理、LLM 配置、后台日志）</summary>

| Agent 管理 |
| :---: |
| ![Agent](screenshots/agents.png) |

| LLM 配置 | 后台日志 |
| :---: | :---: |
| ![LLM](screenshots/llm.png) | ![日志](screenshots/logs.png) |

</details>

（截图来自本地靶场实测，目标已脱敏为 `127.0.0.1`。）

## 快速开始

```bash
git clone https://github.com/kissjie66/ARTEX-MAX.git && cd ARTEX-MAX
cp .env.example .env          # 改 POSTGRES_PASSWORD、ARTEX_RUNNER_TOKEN（可选 LLM key）

# 1) 面板 + runner（拉上游基础镜像 + 构建打过补丁的面板镜像）
docker compose -f docker-compose.ghcr.yml -f docker-compose.custom.yml build artex artex-runner
# 2) 每任务 / 每 MCP 用到的镜像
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

## AI 一键部署（把这段直接发给任意 AI 助手）

> 目标：在装好 Docker（含 Compose v2）的 Linux 主机上，把 ARTEX-MAX 跑起来并让整合生效。
> 按步骤执行，不要改镜像 tag，不要跳过验证。

1. 取代码
   ```bash
   git clone https://github.com/kissjie66/ARTEX-MAX.git && cd ARTEX-MAX
   ```

2. 写配置（别手填弱密码）
   ```bash
   cp .env.example .env
   sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(openssl rand -hex 16)|" .env
   sed -i "s|^ARTEX_RUNNER_TOKEN=.*|ARTEX_RUNNER_TOKEN=$(openssl rand -hex 24)|" .env
   ```

3. 构建镜像（顺序别变）
   ```bash
   docker compose -f docker-compose.ghcr.yml -f docker-compose.custom.yml build artex artex-runner artex-worker artex-egress-proxy
   docker build -f Dockerfile.worker-max -t artex-worker-max:0.7.2 .
   docker build -f Dockerfile.mcp-max    -t artex-mcp-max:local .
   docker build -f Dockerfile.mcp-rea    -t artex-mcp-rea:local .
   docker build -t artex-egress-guard:local ./egress-guard
   ```

4. 启动并等健康
   ```bash
   docker compose -f docker-compose.ghcr.yml -f docker-compose.custom.yml -f docker-compose.egress.yml up -d
   until curl -fsS http://127.0.0.1:8787/api/health >/dev/null; do sleep 2; done
   ```

5. 初始化管理员：从启动日志取一次性 setup token
   ```bash
   docker compose logs artex | grep "Setup token"
   ```
   用它打开 `http://127.0.0.1:8787/setup`（按页面提示）创建管理员账号。

6. 让整合生效
   ```bash
   python3 scripts/amx.py login           # 生成 ~/.artex-max-token.json
   python3 scripts/set_all_visibility.py  # 64 skill + 6 MCP 绑到 8 个 agent
   ```

7. 汇报：面板地址 `http://<host>:8787`、管理员账号、运行中的容器（应为 5 个）、`/api/health` 返回。
   新建任务时在「允许规则」里加 3 条 `域名(后缀)`：`api.github.com`、`services.nvd.nist.gov`、`www.cisa.gov`
   （intel MCP 数据源要用），或用 `python3 scripts/make_src_task.py` 自动带上。

约束：只在获授权的目标上使用；不要把 `.env` 提交或外发；报错先看 `docker compose logs artex | tail -50`。

## 仅限授权测试

仅限授权测试：只对你拥有或被明确授权测试的系统使用。
