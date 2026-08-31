# 值班副驾 Agent（On-Call Copilot）开发任务清单

> 学习图谱阶段 3 的核心产出项目。目标：告警进来 → Agent 自动查 K8s → 查 Prometheus → 查日志 → 翻 runbook → 输出**带证据**的根因判断。全链路**只读 + 审计**。
> 预期周期：8 周（业余时间，每周 8–10 小时）。

---

## 项目定位与边界（先定死，后面所有任务围绕它）

```
职责：诊断 + 建议（只读）
不做：任何写操作、重启、扩缩容、发布
执行：只输出建议命令/PR 草稿，由人决定
```

对应 aiops.md 的责任边界：**AI 负责判断和建议，人负责授权**。这是面试时最值钱的设计决策。

## 技术选型

| 组件 | 选型 | 说明 |
|---|---|---|
| 语言/工程 | Python 3.12 + uv + ruff + pytest | 单仓多模块 |
| Agent 框架 | 裸写 agent loop（学习价值最高）；MCP 用官方 python-sdk/FastMCP | 不依赖重型框架，面试能讲清每层 |
| LLM | Claude sonnet（深查）+ haiku（分诊/摘要）；配置化支持 OpenAI 兼容接口 | 控制成本 |
| K8s 访问 | kubernetes python client + 只读 ServiceAccount（view ClusterRole） | RBAC 即第二道白名单 |
| 监控 | Prometheus HTTP API + Alertmanager webhook | |
| 日志 | Loki（LogQL） | 轻量，单机可跑 |
| 通知 | 钉钉/飞书/企微 webhook（markdown 卡片）+ Slack 可选 | |
| 存储 | SQLite（审计 + 反馈）；chroma 或 pgvector（RAG） | 零运维 |
| 测试环境 | k3d/kind + kube-prometheus-stack | `make demo-up` 一键拉起 |
| 部署 | Docker → Helm chart | 最后一个里程碑做 |

## 里程碑总览

| 里程碑 | 内容 | 周次 |
|---|---|---|
| M0 | 环境与骨架 | W1 |
| M1 | 只读 MCP 工具层 | W2–3 |
| M2 | Agent 调查循环 | W3–4 |
| M3 | 告警接入 | W4–5 |
| M4 | 通知 + 审计 + 反馈 | W5–6 |
| M5 | RAG runbook 检索 | W6–7 |
| M6 | 故障注入验证 + 打磨开源 | W7–8 |

---

## M0（W1）：环境与骨架

- [ ] k3d/kind 起测试集群，helm 装 kube-prometheus-stack（Prometheus/Grafana/Alertmanager）+ Loki
- [ ] 部署 demo 应用，**故意埋缺陷**：内存泄漏容器（可触发 OOMKilled）、错误镜像（ImagePullBackOff）、低资源 limit（CPU throttle）
- [ ] 配一条 Alertmanager webhook 指向本地 echo server，确认告警能打出来
- [ ] 仓库初始化：uv、ruff、pytest、pre-commit、GitHub Actions（lint + test）
- [ ] 设计统一事件 schema：`{alert_id, fingerprint, severity, labels, annotations, starts_at, source}` —— 所有告警进系统先规范化成它
- [ ] 写 README 骨架：项目目标、只读边界声明、架构图占位

**验收**：`make demo-up` 一键拉起全套环境；能手工触发一条真实告警并看到 webhook payload。

## M1（W2–3）：只读 MCP 工具层 —— 核心资产

把所有运维查询能力做成 MCP server 的只读工具。**工具面即白名单**：不存在的工具 = 不可能被调用的操作。

**K8s 工具**（~9 个）：
- [ ] `list_pods(namespace, status_filter)` / `get_pod(name, ns)`（等价 kubectl describe）
- [ ] `get_events(ns, involved_object)` —— 排障第一入口
- [ ] `get_pod_logs(name, ns, tail, container)` —— tail 上限 500 行，防大输出
- [ ] `list_deployments(ns)` / `get_deployment(name, ns)`（replicas、conditions、镜像）
- [ ] `top_pods(ns)` / `top_nodes()` / `get_nodes()`

**Prometheus 工具**（4 个）：
- [ ] `promql_instant(query)` / `promql_range(query, start, end, step)`
- [ ] `list_alerts()`（firing/pending）/ `list_rules()`

**日志工具**：
- [ ] `loki_search(logql, limit)` —— limit 上限 200 条

**runbook 工具**：
- [ ] `runbook_search(query)` —— M5 之前返回空 + 占位说明

**安全与健壮性任务**：
- [ ] 只读 ServiceAccount + view ClusterRole；不挂任何 write 权限；不读 Secret（或读取后 redact）
- [ ] 每个工具输出截断（max 4KB，截断时明确提示"已截断，可用更精确参数重查"）
- [ ] 每工具调用频率限制
- [ ] 每个 tool 配单测（mock k8s/prom client），CI 全绿

**验收**：MCP Inspector 里逐个调用成功；翻遍工具列表找不到任何写操作；单测覆盖每个工具的正常/异常路径。

## M2（W3–4）：Agent 调查循环

- [ ] Agent loop：接事件 → 规划 → 逐步调工具收集证据 → 收敛 → 输出结论
- [ ] 硬约束：`max_steps=15`（防死循环烧钱）、单工具超时、总 token 预算
- [ ] 系统提示词：SRE 角色 + 只读红线 + "证据不足就明说，禁止编造"
- [ ] **结构化输出 JSON schema**（这是产品核心）：

```json
{
  "summary": "一句话结论",
  "evidence": [{"claim": "...", "source": "promql:up{...} | kubectl: describe pod xxx | loki: ..."}],
  "root_cause_hypotheses": [
    {"cause": "...", "confidence": "high|medium|low", "evidence_refs": [0, 2]}
  ],
  "recommended_actions": [
    {"action": "...", "command": "只读建议命令或 PR 描述", "risk": "low", "needs_human": true}
  ],
  "unknowns": ["本次调查无法确认的事项"]
}
```

- [ ] `unknowns` 字段是设计亮点：明确暴露"Agent 不知道什么"，面试时用来讲边界意识
- [ ] 失败兜底：模型报错/超时 → 把已收集的原始证据 dump 出来，不能让值班同学拿不到任何东西

**验收**：手工喂一条 OOMKilled 告警，产出合法 JSON；每条 evidence 可追溯到具体查询（Prometheus 链接 / 等价 kubectl 命令 / LogQL）；预算超限时优雅降级。

## M3（W4–5）：告警接入

- [ ] FastAPI 实现 `/webhook/alertmanager`：验签、payload 校验、规范化为统一事件 schema
- [ ] 简单去重：fingerprint + 时间窗（同指纹 10 分钟内合并/跳过）
- [ ] 异步执行调查（后台任务 + 并发上限 3），webhook 秒回 200
- [ ] CLI 入口 `oncall investigate alerts/sample.json` —— 调试与后续 eval 全靠它
- [ ] 调查全过程结构化日志（每步：调了什么工具、返回多大、耗时多少）

**验收**：Alertmanager 触发真实告警 → 自动开始调查；CLI 单测可离线复现。

## M4（W5–6）：通知 + 审计 + 反馈闭环

- [ ] 通知卡片（钉钉/飞书 markdown）：告警摘要 / 关键证据 / 根因假设 / 建议动作 / unknowns / 反馈按钮
- [ ] 审计日志 JSONL：`{ts, investigation_id, step, tool, args, duration, result_size, truncated}` —— 能回答"Agent 这一步为什么这么判断"
- [ ] 反馈闭环：卡片上 👍/👎（或回复命令）→ 写回 SQLite，关联本次调查全量记录
- [ ] 调查报告落库，支持按 fingerprint 查历史（同故障复发时自动带上上次结论 —— 事件关联的雏形）

**验收**：手机收到卡片；审计文件完整还原一次调查；反馈能写回；复发告警能带出历史结论。

## M5（W6–7）：RAG runbook 检索

- [ ] 收集 5–10 篇真实 runbook/故障复盘文档，写 chunking 规则（按排障步骤分段，保留标题层级）
- [ ] embedding → chroma/pgvector；`runbook_search` 工具接真数据
- [ ] 混合检索：关键词 + 向量，避免纯向量检索"字面不匹配就找不到"的坑
- [ ] 建 10 条金标 query（如"OOMKilled 排查"→ 必须命中哪篇哪节），跑检索质量报告

**验收**：给 OOM 场景能检索出对应 runbook 步骤并出现在 Agent 输出的 recommended_actions 里；金标集召回 ≥ 80%。

## M6（W7–8）：故障注入验证 + 打磨开源

- [ ] 故障注入场景清单（每个写成本子/K8s 资源，可重复触发）：
  - CrashLoopBackOff / ImagePullBackOff / OOMKilled
  - CPU throttle 导致延迟上升 / HPA 打满无法扩
  - Node NotReady / PVC Pending
- [ ] eval 脚本：每个场景 → 触发告警 → 跑 Agent → 断言 root_cause 命中关键词 → 输出准确率报告
- [ ] README 终稿：架构图（告警→Agent→证据→结论→通知→审计）、demo GIF、**设计取舍章节**（为什么只读、为什么白名单、为什么必须有 unknowns、失败怎么兜底）
- [ ] 加分项（可选）：Helm chart 部署进集群；MCP server 发 PyPI；并联 k8sgpt 跑同一场景比对结论

**验收**：eval 报告准确率 ≥ 70%（诚实标注失败案例更加分）；README 能支撑一次 15 分钟面试讲解。

---

## 建议目录结构

```
oncall-copilot/
├── mcp-server/      # M1：只读工具层（可独立发布的 MCP server）
├── agent/           # M2：调查循环 + 输出 schema
├── gateway/         # M3：webhook 接入 + 去重
├── notify/          # M4：通知卡片 + 反馈
├── audit/           # M4：审计 + SQLite
├── rag/             # M5：runbook 检索
├── eval/            # M6：故障注入 + 准确率报告
├── deploy/          # helm chart
└── demo/            # k3d 环境一键拉起 + 缺陷应用
```

## 面试讲法（三个故事，对应 work.md 的证明方式）

1. **边界**："我的 Agent 全链路只读——工具面即白名单，加上 RBAC view 权限双保险，任何写操作在两层都不存在。"
2. **兜底**："输出里有 unknowns 字段，模型证据不足必须明说；模型挂了也会把原始证据 dump 出来，值班同学永远能拿到东西。"
3. **验证**："我没有说'感觉它挺准'，而是做了 8 个故障注入场景的 eval，准确率 X%，失败案例和原因写在 README 里。"

## 风险与成本注意

- 模型成本：haiku 做分诊和摘要，sonnet 只在真正调查时用；max_steps 硬上限
- 大输出：日志 tail 限制 + 工具级截断，防止单次工具结果吃掉上下文
- 红线：绝不把 admin kubeconfig、SSH 私钥、cluster-admin 交给模型（aiops.md 的生产建议）
