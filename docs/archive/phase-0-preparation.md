# 阶段 0 · 准备（不写产品代码）

**目标**：把"不确定"变成"确定"，避免边写边改。

**时间参考**：1-3 天。

## 做什么

1. **拍板问题**：回答 `decisions.md` 里的 Q1–Q9，确认 D7–D12。
2. **技术验证**（用最小脚本或现有 playground，不搭产品）：
   - [ ] FastAPI + `VercelAIAdapter` 起一个 `/api/chat`，React `useChat` 能收到流式文字（`sdk_version=6`）。
   - [ ] `Coder` 在 playground 完成"跑测试 → 改文件 → 复测"，前端能看到工具卡片（至少 shell 与 write/edit）。
   - [ ] 工具审批：`requires_approval=True` 的调用在 v6 下能弹卡片，批准后继续、拒绝后不执行。
   - [ ] `PostgresConversationStore`：Docker 起 PostgreSQL，能存、能读、能续聊，刷新页面历史还在。
   - [ ] 沙箱冷启动耗时：Docker 容器从创建到能执行命令要几秒；评估是否可接受、要不要预热。
   - [ ] 成本统计：一次 run 的 tokens 与美元成本能写进数据库。
3. **定验收任务**：把 `agent-design.md` 里的 T1–T5 写成具体输入与期望产物（后面每个阶段都用它们验收）。
4. **定非目标**：第一版明确不做的事写进阶段 1 文档。

## 退出标准

- Q1–Q9 全部有答案。
- 技术验证 6 项至少通过 4 项；没通过的写清原因和替代方案。
- 5 个验收任务定稿。

## 产出

- 更新后的 `decisions.md`、`agent-design.md`、阶段 1 文档。
- 一份验证记录：哪个验证怎么做的、结论、踩的坑。
