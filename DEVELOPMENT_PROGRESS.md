# 值班副驾 Agent 开发进度

## 项目位置

- 仓库：`/Users/wuqixiang/Documents/changliang/work/aiops-agent`
- 需求文件：`值班副驾Agent-开发任务清单.md`
- 开发方案：`docs/superpowers/plans/2026-08-31-oncall-copilot.md`

## 当前完成情况

- Pydantic 事件契约：`src/oncall/schemas/events.py`
- Pydantic 调查报告契约：`src/oncall/schemas/reports.py`
- Alertmanager 标准化：`src/oncall/gateway/webhook.py`
- fingerprint 10 分钟去重：`src/oncall/gateway/dedup.py`
- FastAPI 入口：`src/oncall/gateway/app.py`
  - `GET /healthz`
  - `POST /webhook/alertmanager`
- 只读工具安全包装器：`src/oncall/security.py`
  - 超时
  - 限流
  - 结果截断
  - 截断提示
- Agent 失败降级：`src/oncall/agent/loop.py`
- 工程配置：`pyproject.toml`、`.gitignore`

## 验证结果

当前测试和静态检查均通过：

```bash
PATH="$HOME/Library/Python/3.11/bin:$PATH" pytest -q
PATH="$HOME/Library/Python/3.11/bin:$PATH" ruff check .
```

结果：`10 passed`，ruff 检查通过。

注意：当前机器没有 `uv`，实际使用 Python 3.11 临时依赖验证；项目目标环境仍为 Python 3.12 + uv。

## 已提交变更

- `dfc7198` docs: add on-call copilot implementation plan
- `3f14119` feat: add validated alert ingestion foundation
- `6c0fe24` chore: ignore Python build artifacts
- `1ba55e1` feat: add readonly tool guardrails
- `b07b485` feat: preserve evidence on agent failure

## 下次继续顺序

1. 安装/初始化 Python 3.12 + uv，生成 `uv.lock`。
2. 实现 Task 2：Kubernetes、Prometheus、Loki、runbook MCP 只读工具。
3. 为每个工具补正常、异常、超时、参数边界和敏感字段测试。
4. 实现 Task 3：Agent 调查循环、LLM adapter、`max_steps=15`、Token budget 和 JSON 输出校验。
5. 实现 Task 4：后台 worker、并发上限 3 和调查全过程审计日志。

## 不可突破的边界

- 不加入 `kubectl exec`、apply/delete、重启、扩缩容或发布工具。
- 不输出 Secret、Token、密码、Base64 或其他敏感值。
- 当前 `fallback_report` 只是模型失败兜底，不是完整调查循环。
- 根目录中文需求清单是用户原始未跟踪文件，不要删除或自动提交。
