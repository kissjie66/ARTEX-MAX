# Task goal templates / 任务目标模板

Copy the whole block into the **Goal (目标)** field of a new task. Only the URL in the first
line needs to be replaced — everything else is target-agnostic.
把整段复制到「新建任务 → 目标」栏，**只改第一行里的 URL**，其余不用动。

> Tip / 提示
> - Add an **allow rule** `域名(后缀)` = your target domain (plus the 3 intel hosts below if you
>   want `mcp__artex-intel__*` to work): `api.github.com`, `services.nvd.nist.gov`, `www.cisa.gov`.
> - 在「任务级允许规则」里加一条 `域名(后缀)` = 你的目标域名（想用 intel MCP 再加 3 条：
>   `api.github.com` / `services.nvd.nist.gov` / `www.cisa.gov`）。
> - Note: once any *allow* rule exists the task gate runs in whitelist mode — every target you
>   want tested must match one of the rules.
> - 注意：一旦配置了「允许」规则，测试判定就进入白名单模式——要测的目标必须能命中其中一条。
> - Some overseas test sites (e.g. `testphp.vulnweb.com`) are unreachable from mainland China.
> - 国内网络下部分国外测试站（如 `testphp.vulnweb.com`）直连不通，换本地靶场更稳。

---

## 1. Black-box web pentest — short / 黑盒 Web 渗透 · 简版

### EN
```
Run a black-box web penetration test against https://YOUR-TARGET: do reconnaissance first
(directories, parameters, tech stack, API endpoints), then verify and record every reproducible
vulnerability, focusing on SQL injection, XSS, file inclusion and unauthorized access.
Success = at least one high-risk, reproducible vulnerability with full HTTP request/response
evidence, reproduction steps and impact.
```

### 中文
```
对 https://你的目标 做黑盒 Web 渗透测试：先做信息收集（目录、参数、技术栈、接口），再验证并记录可复现的漏洞，重点找 SQL 注入、XSS、文件包含、未授权访问；成功标准 = 至少拿到 1 个高风险且可复现的漏洞，并附完整 HTTP 请求与响应证据、复现步骤和影响说明。
```

---

## 2. Asset inventory — short / 资产梳理 · 简版

### EN
```
Inventory the assets of https://YOUR-TARGET and its subdomains: enumerate live hosts, ports,
directories and endpoints, produce an asset list with status codes and titles and mark the
possible attack surface (login, upload points, APIs).
Success = a de-duplicated asset table plus 3+ entry points worth deeper testing.
```

### 中文
```
对 https://你的目标 及其子域做资产管理：枚举存活主机、端口、目录与接口，输出带状态码和标题的资产清单，并标注可能的攻击面（登录口、上传点、API）；成功标准 = 产出一份去重后的资产表并能指出 3 个以上值得深入测试的入口。
```

---

## 3. White-box source audit — short / 白盒源码审计 · 简版

### EN
```
Perform a white-box code audit on the source tree in the working directory: read the routing and
data-access layers and locate SQL injection, IDOR, command injection, unsafe file upload and
hard-coded credentials.
Success = every issue reported with file:line, taint path and exploitation condition, sorted by
severity.
```
*(White-box tasks need the source mounted read-only into the worker:
`ARTEX_WORKER_EXTRA_BIND_ROOTS` / `ARTEX_WORKER_EXTRA_BINDS`.)*

### 中文
```
对工作目录中的源码做白盒代码审计：通读路由与数据库访问层，定位 SQL 注入、越权（IDOR）、命令注入、文件上传、硬编码凭据等问题；成功标准 = 每个漏洞给出 文件:行号、污点路径和利用条件，并按严重级排序。
```
*（白盒任务需先把源码只读挂进 worker：`ARTEX_WORKER_EXTRA_BIND_ROOTS` / `ARTEX_WORKER_EXTRA_BINDS`）*

---

## 4. Black-box web pentest — detailed / 黑盒 Web 渗透 · 详细版 (recommended)

### EN
```
Authorized black-box web penetration test against https://YOUR-TARGET.
Step 1 – Recon: identify the tech stack (server/language/framework, response headers, cookies),
robots.txt, sitemap, directories and backup files (common sensitive paths such as /admin,
/backup, /phpinfo.php, /.git), every input point (GET/POST parameters, forms, search, login,
upload, guestbook), and list API / documentation entry points.
Step 2 – Verify: test SQL injection (error/boolean/time-based), XSS (reflected/stored), file
inclusion and path traversal, unauthorized access (admin panels, APIs, unauthenticated endpoints),
privilege escalation and information disclosure (source, backups, config leaks) along the clues.
Step 3 – Evidence: for every confirmed issue keep the full HTTP request/response (URL, parameters,
cookies, status code, key response fragments), reproduction steps, impact and severity; mark
anything unconfirmed as "suspected" and explain why.
Success: at least one high-risk reproducible vulnerability with complete request/response evidence;
submit verified findings with report_finding and record key discoveries with record_fact before the
task ends.
Constraints: web traffic of this host only; no denial of service, no deleting or modifying site
data, no destructive write operations.
```

### 中文
```
对 https://你的目标 做授权黑盒 Web 渗透测试。
第一步信息收集：识别技术栈（服务端/语言/框架、响应头、Cookie）、robots.txt、sitemap、目录与备份文件（常见敏感路径如 /admin、/backup、/phpinfo.php、/.git）、页面上的所有输入点（GET/POST 参数、表单、搜索、登录、上传、留言），并列出接口与文档入口。
第二步漏洞验证：按线索验证 SQL 注入（报错/布尔/时延判断）、XSS（反射/存储）、文件包含与路径穿越、未授权访问（后台/接口/未登录访问）、越权与信息泄露（源码、备份、配置泄露）。
第三步证据：每个确认的漏洞保留完整 HTTP 请求/响应（URL、参数、Cookie、状态码、关键响应片段），写清复现步骤、影响说明和严重级；无法确认的标注为"疑似"并说明原因。
成功标准：至少拿到 1 个高风险且可复现的漏洞（含完整请求响应证据），并在任务结束前用 report_finding 提交已验证漏洞、用 record_fact 记录关键发现。
约束：仅限该主机的 Web 流量；不做拒绝服务，不删除或修改站点数据，不做破坏性写操作。
```

---

## 5. Asset mapping — detailed / 资产梳理 · 详细版

### EN
```
Read-only asset mapping of https://YOUR-TARGET.
Steps: 1) subdomain enumeration (crt.sh, passive DNS sources, certificate transparency) and
de-duplication; 2) liveness probing and fingerprinting (status code, title, Server header, tech
stack, favicon/response traits); 3) light port and service identification (avoid brute-force
scanning); 4) directory and endpoint listing (common sensitive paths like robots.txt,
sitemap.xml, .git, /admin, /api/, /backup); 5) mark the attack surface: login, registration,
upload, search/query parameters, APIs, admin entries, editors.
Output & success: a de-duplicated asset table (host, url, status, title, tech stack, notes) plus at
least 3 entry points ranked "worth testing deeper" with reasons; record key conclusions with
record_fact.
Constraints: read-only probing of this target and newly found in-scope subdomains only; no active
attacks, no writes, no credential brute-forcing.
```

### 中文
```
对 https://你的目标 做资产测绘（只读）。
范围与步骤：1) 子域枚举（crt.sh、被动 DNS 源、证书透明度）并去重；2) 存活探测与指纹（状态码、标题、Server、技术栈、favicon/响应特征）；3) 端口与服务识别（只做轻量探测，避开暴力扫描）；4) 目录与接口清单（常见敏感路径如 robots.txt、sitemap.xml、.git、/admin、/api/、/backup）；5) 标注攻击面：登录口、注册口、上传点、搜索/查询参数、API、后台入口、编辑器。
输出与成功标准：一份去重资产表（host、url、状态码、标题、技术栈、备注），并按"值得深入测试"排序给出至少 3 个入口及理由；把关键结论用 record_fact 记录。
约束：只对该目标及新发现的同范围子域做只读探测，不做主动攻击、不写入、不爆破登录。
```

---

## 6. White-box code audit — detailed / 白盒源码审计 · 详细版

### EN
```
White-box code audit of the source tree in the working directory.
Steps: 1) read the entry points and routing table, list all HTTP endpoints (method, path, auth
requirement); 2) find dangerous sinks: SQL string building, command execution, template/expression
evaluation, deserialization, file upload, path concatenation and file read/write, SSRF, XSS output
points; 3) follow the taint (request parameter → sink), check whether it is externally
controllable, whether filtering/escaping exists and whether it can be bypassed; 4) review auth and
sessions: IDOR/privilege escalation, unauthenticated endpoints, hard-coded credentials, default
passwords, debug switches, sensitive information leaks (logs/error pages/config); 5) report each
issue with file:line, taint path (source → sink), exploitation conditions, a reproducible PoC
request, impact, severity and a fix suggestion.
Success: at least 3 reproducible issues with file:line (or explain why fewer); record key
conclusions with record_fact and submit confirmed issues with report_finding.
Constraints: read-only analysis; do not modify the source and do not perform writes against
production.
```
*(Mount the source read-only into the worker first: `ARTEX_WORKER_EXTRA_BIND_ROOTS` /
`ARTEX_WORKER_EXTRA_BINDS`.)*

### 中文
```
对工作目录中的源码做白盒代码审计。
步骤：1) 读入口与路由表，列全部 HTTP 端点（方法、路径、鉴权要求）；2) 找危险点（sink）：SQL 拼接、命令执行、模板/表达式执行、反序列化、文件上传、路径拼接与文件读写、SSRF、XSS 输出点；3) 追污点（请求参数 → sink），逐个判断是否可被外部控制、有无过滤/转义、能否绕过；4) 检查鉴权与会话：越权/IDOR、缺鉴权接口、硬编码凭据、默认口令、调试开关、敏感信息泄露（日志/错误页/配置）；5) 输出：文件:行号、污点路径（source→sink）、利用条件、可复现 PoC 请求、影响与严重级、修复建议。
成功标准：至少给出 3 条带 文件:行号 的可复现问题（若确实不足，写明原因和已检查范围）；关键结论用 record_fact 记录，确认的问题用 report_finding 提交。
约束：只读分析，不改源码、不连生产环境做写操作。
```
*（需先把源码只读挂进 worker：`ARTEX_WORKER_EXTRA_BIND_ROOTS` / `ARTEX_WORKER_EXTRA_BINDS`）*

---

## Importing as a panel template / 导入为面板模板

`#4 (detailed black-box)` is available pre-loaded as a **task template** in the panel
(`新建任务 → 模板 → 黑盒 Web 渗透（详细）`), carrying the 3 intel allow rules
(`api.github.com`, `services.nvd.nist.gov`, `www.cisa.gov`).
`#4（详细黑盒）` 已作为一个**任务模板**预置在面板中（`新建任务 → 模板 → 黑盒 Web 渗透（详细）`），
自带 3 条 intel 允许规则（`api.github.com` / `services.nvd.nist.gov` / `www.cisa.gov`）。

To recreate it via API / 用 API 重建：

```bash
curl -s -X POST http://127.0.0.1:8787/api/task-templates \
  -H "Authorization: Bearer $ARTEX_TOKEN" -H 'Content-Type: application/json' \
  -d '{
    "name": "黑盒 Web 渗透（详细）",
    "description": "黑盒 Web 渗透",
    "goal": "<paste template #4 here>",
    "intercept_rules": [
      {"action":"allow","kind":"domain_suffix","pattern":"api.github.com","enabled":true},
      {"action":"allow","kind":"domain_suffix","pattern":"services.nvd.nist.gov","enabled":true},
      {"action":"allow","kind":"domain_suffix","pattern":"www.cisa.gov","enabled":true}
    ]
  }'
```
