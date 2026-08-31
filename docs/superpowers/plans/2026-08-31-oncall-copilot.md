# 值班副驾 Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建一个全链路只读、可审计、输出带证据根因判断的 On-Call Copilot，从 Alertmanager 告警开始，完成 Kubernetes、Prometheus、Loki 和 Runbook 调查，并通过通知反馈闭环。

**Architecture:** 采用 Python 单仓多模块结构。FastAPI 网关负责验签、校验、标准化和异步调度；裸 Agent loop 只通过 MCP 白名单工具访问外部系统；工具层使用 Kubernetes/Prometheus/Loki 只读客户端；报告、审计和反馈写入 SQLite/JSONL；RAG 通过关键词+向量混合检索提供 Runbook 证据。任何写操作都不提供工具入口，建议动作只生成命令或 PR 草稿。

**Tech Stack:** Python 3.12, uv, FastAPI, Pydantic, FastMCP/python-sdk, kubernetes-client, httpx, SQLite, Chroma（默认）或 pgvector, pytest, ruff, pre-commit, Docker, Helm, kind/k3d, kube-prometheus-stack, Loki。

---

## 交付范围与不变约束

- 只读：ServiceAccount 仅绑定 `view`，MCP 工具不包含 apply/delete/exec/scale/restart 等能力。
- 秘密安全：不读取 Secret；被动返回的敏感字段必须 redact，日志和通知禁止出现 token、密码、Base64 内容。
- 可解释：每个 evidence 必须带来源查询；证据不足写入 `unknowns`，禁止模型补写事实。
- 可控：单工具超时、工具限流、结果 4KB 截断，Agent `max_steps=15`、总 token 预算和并发上限 3。
- 失败可用：模型或依赖超时后仍返回原始证据、失败原因和未确认项。

## 文件边界

```text
oncall-copilot/
├── pyproject.toml / uv.lock / Makefile / .pre-commit-config.yaml
├── src/oncall/
│   ├── schemas/events.py reports.py tools.py
│   ├── config.py security.py
│   ├── mcp_server/{server.py,k8s.py,prometheus.py,loki.py,runbook.py}
│   ├── agent/{loop.py,planner.py,llm.py,guardrails.py}
│   ├── gateway/{app.py,webhook.py,dedup.py,worker.py}
│   ├── notify/{base.py,dingtalk.py,feishu.py,wecom.py,render.py}
│   ├── audit/{jsonl.py,sqlite.py,repository.py}
│   ├── rag/{ingest.py,retriever.py,hybrid.py}
│   └── cli.py
├── tests/{unit,integration,fixtures}/
├── demo/{cluster,app,alertmanager,loki}/
├── eval/{scenarios,run_eval.py,report.py}
├── deploy/helm/oncall-copilot/
└── docs/{architecture.md,security.md,runbooks/}
```

## Task 1: 工程骨架与统一契约

**Files:** Create `pyproject.toml`, `Makefile`, `src/oncall/config.py`, `src/oncall/schemas/events.py`, `src/oncall/schemas/reports.py`, `tests/unit/test_schemas.py`, `.github/workflows/ci.yml`.

- [ ] 创建 uv 工程，锁定 Python 3.12，加入 FastAPI、Pydantic、httpx、FastMCP、kubernetes、pytest、ruff。
- [ ] 定义 `AlertEvent(alert_id, fingerprint, severity, labels, annotations, starts_at, source)`，时间统一 ISO-8601 UTC；拒绝缺失 fingerprint 或非法时间。
- [ ] 定义 `InvestigationReport(summary, evidence, root_cause_hypotheses, recommended_actions, unknowns)`；`evidence_refs` 只能引用 evidence 下标，`needs_human` 固定为 true。
- [ ] 统一配置从环境变量读取：LLM endpoint/model/key、Prometheus/Loki URL、审计目录、单步超时、预算和通知 webhook；启动时禁止打印密钥。
- [ ] 配置 ruff/pytest/pre-commit，CI 执行 `ruff check .`, `ruff format --check .`, `pytest -q`。

## Task 2: 只读 MCP 工具层

**Files:** Create `src/oncall/mcp_server/{server,k8s,prometheus,loki,runbook}.py`, `src/oncall/security.py`, `tests/unit/test_mcp_*.py`, `docs/security.md`.

- [ ] 实现 K8s 查询工具：Pod、Event、Pod logs、Deployment、Pod/Node metrics、Nodes；日志 `tail<=500`，禁止 Secret/API write client。
- [ ] 实现 Prometheus instant/range query、alerts、rules；校验 query 和时间范围，限制响应体。
- [ ] 实现 Loki `logql` 查询，强制 `limit<=200`，返回 stream、时间和消息摘要。
- [ ] 实现 `runbook_search` 占位响应，明确数据尚未接入，接口与后续 RAG 保持一致。
- [ ] 所有工具经过统一 `call_readonly_tool` 包装：超时、限流、4KB 截断，并返回 `truncated` 和重查提示。
- [ ] 为每个工具覆盖成功、依赖异常、参数越界、超时和敏感字段 redact 测试；静态扫描工具名确认不存在写操作。

## Task 3: Agent 调查循环与结构化输出

**Files:** Create `src/oncall/agent/{loop,planner,llm,guardrails}.py`, `tests/unit/test_agent_loop.py`, `tests/fixtures/oom_alert.json`.

- [ ] 实现裸 loop：解析事件 -> 生成调查计划 -> 逐个调用 MCP -> 更新证据集 -> 判断是否收敛 -> 生成报告。
- [ ] 系统提示词写明 SRE 角色、只读红线、禁止编造和 unknowns 要求；工具调用只能来自注册表。
- [ ] 强制 `max_steps=15`、单工具 timeout、总 token budget；超限时停止调用并生成降级报告。
- [ ] 校验并修复 LLM JSON 输出：非法 JSON、未知字段、越界 evidence ref 都转为可审计错误，不直接信任模型。
- [ ] 模型失败时报告 `summary`、已收集 evidence、错误 unknown，并保留原始工具返回。
- [ ] 使用 OOMKilled fixture 做离线测试，断言 JSON 合法、证据来源可追溯、建议动作 `needs_human=true`。

## Task 4: Alertmanager 网关与异步执行

**Files:** Create `src/oncall/gateway/{app,webhook,dedup,worker}.py`, `src/oncall/cli.py`, `tests/unit/test_webhook.py`, `tests/unit/test_dedup.py`, `tests/integration/test_cli.py`.

- [ ] 实现 `POST /webhook/alertmanager`：HMAC 验签、Content-Type/JSON 校验、Alertmanager payload 到 `AlertEvent` 的标准化。
- [ ] 用 SQLite 或内存 TTL 实现 fingerprint 10 分钟去重，返回 `accepted|deduplicated`，重复事件不得启动调查。
- [ ] 后台 worker 使用有界 semaphore 并发 3；接口在入队后立即返回 200；失败写入审计。
- [ ] CLI 支持 `oncall investigate alerts/sample.json`、`--dry-run` 和指定输出文件，完全离线可使用 fixture。
- [ ] 结构化记录 investigation_id、step、tool、参数摘要、耗时、结果大小、truncated 和错误类型。

## Task 5: 审计、通知、反馈与历史关联

**Files:** Create `src/oncall/audit/{jsonl,sqlite,repository}.py`, `src/oncall/notify/{base,render,dingtalk,feishu,wecom}.py`, `tests/unit/test_audit.py`, `tests/unit/test_notify.py`.

- [ ] 设计 SQLite 表：investigations、evidence、feedback、fingerprint_history；JSONL 追加写入并保证单条记录完整。
- [ ] 渲染通知卡片：摘要、关键证据、假设、建议、unknowns、investigation_id 和反馈入口；超长内容折叠/截断。
- [ ] 提供钉钉/飞书/企微 webhook 适配器，httpx timeout、重试上限和失败审计；Slack 保留为可选适配器。
- [ ] 提供反馈回调或回复命令，将 👍/👎、操作者和时间关联到完整调查记录。
- [ ] 按 fingerprint 查询最近报告并在新调查上下文中注入历史摘要，避免注入整份无限增长的报告。

## Task 6: Runbook RAG

**Files:** Create `src/oncall/rag/{ingest,retriever,hybrid}.py`, `docs/runbooks/*.md`, `tests/unit/test_rag.py`, `eval/golden_queries.json`.

- [ ] 收集 5-10 篇脱敏 runbook/复盘，按标题层级和排障步骤 chunk，保留文档名、章节和 URL 元数据。
- [ ] 实现 embedding 入库；默认 Chroma，抽象 VectorStore 接口以便切换 pgvector。
- [ ] 实现关键词 BM25/简单倒排 + 向量相似度混合排序，返回 top-k 文本、来源和相似度。
- [ ] 将真实检索接入 MCP `runbook_search`，并把命中的章节加入 Agent evidence/recommended_actions。
- [ ] 建立 10 条金标 query，脚本输出命中率、Top-k 召回和失败案例，目标召回率 >=80%。

## Task 7: Demo、故障注入与评估

**Files:** Create `demo/{cluster,app,alertmanager,loki}`, `eval/{scenarios,run_eval.py,report.py}`, `tests/integration/test_demo.py`.

- [ ] 编写 `make demo-up`, `make demo-down`, `make demo-alert`，启动 kind/k3d、kube-prometheus-stack、Loki 和 webhook echo server。
- [ ] 提供可重复 demo 资源：OOMKilled、错误镜像、CPU throttle、CrashLoopBackOff、HPA、Node NotReady、PVC Pending。
- [ ] 每个场景声明触发命令、预期告警 fingerprint、根因关键词和清理命令；清理不得影响宿主机其他资源。
- [ ] eval 脚本逐场景触发告警、等待调查、校验根因关键词和 evidence 来源，输出 JSON/Markdown 准确率报告。
- [ ] 记录失败案例和原因；最终准确率目标 >=70%，不得用人工修改结果替代评估。

## Task 8: 容器化、Helm 与发布文档

**Files:** Create `Dockerfile`, `deploy/helm/oncall-copilot/*`, `docs/architecture.md`, `README.md` updates.

- [ ] 多阶段构建非 root 镜像，运行时只注入必要 URL 和 webhook，Secret 通过 Kubernetes Secret 引用但不打印。
- [ ] Helm 提供 Deployment、Service、ServiceAccount、只读 ClusterRole/RoleBinding、ConfigMap、NetworkPolicy 和资源限制。
- [ ] README 补齐架构图、启动步骤、只读边界、工具白名单、失败兜底、设计取舍、eval 结果和已知限制。
- [ ] 发布前执行 `ruff check .`, `ruff format --check .`, `pytest -q`, `docker build`, `helm lint`, `git diff --check`，并保存 demo/eval 结果。

## 推荐实施顺序与里程碑

1. **M0（第 1 周）**：Task 1，完成契约、工程和 CI。
2. **M1（第 2-3 周）**：Task 2，先完成 K8s/Prometheus，再补 Loki 和工具治理。
3. **M2（第 3-4 周）**：Task 3，先用 fixture 和 fake MCP 做 Agent 离线闭环。
4. **M3（第 4-5 周）**：Task 4，接入真实 webhook 和并发 worker。
5. **M4（第 5-6 周）**：Task 5，通知、审计、反馈和历史报告。
6. **M5（第 6-7 周）**：Task 6，接入 RAG 并完成金标检索报告。
7. **M6（第 7-8 周）**：Task 7-8，故障注入、评估、容器化和开源文档。

## MVP 验收门槛

- `make demo-up` 可启动测试环境并触发 OOMKilled 告警。
- `/webhook/alertmanager` 能验签、标准化、去重并在 3 并发以内启动调查。
- Agent 在离线 OOM fixture 上输出通过 schema 校验的 JSON，至少包含一条可追溯 evidence 和一条 `unknowns`（若确有未知）。
- MCP 工具清单无写操作；工具结果有上限、超时、限流和 redact 测试。
- 模型失败或预算超限时仍能返回原始证据和明确失败原因。

## 计划自检

- 已覆盖原清单 M0-M6：环境、MCP、Agent、告警接入、通知/审计/反馈、RAG、故障注入/eval、Helm/README。
- 未引入写操作、自动修复或超出值班副驾边界的发布能力。
- 所有关键接口（事件、报告、工具包装、去重、审计）均有明确文件边界和测试任务。
- 计划中的命令、路径、字段和预算约束保持一致，无待定占位项。
