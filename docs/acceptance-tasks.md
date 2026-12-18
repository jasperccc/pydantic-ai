# 验收任务（T1–T5）与半自动验收

> 对应 [roadmap.md](roadmap.md) 阶段 1 的验收标准，也是阶段 4 评测回归的种子集。
> 输入文件在 `scripts/fixtures/`，验收脚本是 `scripts/acceptance.py`（只用 Python 标准库）。

## 怎么跑

脚本对正在运行的服务发真实 HTTP 请求（**会真实调用模型、产生费用**），每次运行先注册一个临时账号（随机邮箱/密码，Cookie 会话）再跑；跑完打印每项检查的 PASS/FAIL，产物与对话记录保存在 `data/acceptance/<时间>-<任务>/`。

```bash
# 1. 起服务（三容器 + 构建沙箱镜像的 sandbox 服务；首次构建沙箱镜像要装依赖，耗时几分钟）
docker compose up -d --build
curl -s http://localhost/api/health

# 2. 看有哪些任务和场景
python3 scripts/acceptance.py --list

# 3. 跑单个任务 / 全部任务（--approve 让审批请求自动批准，--deny 自动拒绝，都不给且是终端时会逐个询问）
python3 scripts/acceptance.py --task T1
python3 scripts/acceptance.py --all --approve

# 4. 审批场景（拒绝后不执行 + 批准后执行）
python3 scripts/acceptance.py --scenario approval

# 4.5 多用户隔离场景（不调用模型：账号 B 看不到 A 的会话/文件，未登录 401）
python3 scripts/acceptance.py --scenario isolation

# 4.6 沙箱场景（调用模型：命令在容器里执行、同会话复用容器、容器只挂自己工作区、默认禁网、删除会话销毁容器）
python3 scripts/acceptance.py --scenario sandbox --approve

# 5. 限额场景：另起一个调低限额的临时后端，把脚本指过去（不影响主服务）
docker compose run --rm -d -p 127.0.0.1:18000:8000 -e REQUEST_LIMIT=3 backend
python3 scripts/acceptance.py --scenario limits --base-url http://127.0.0.1:18000
```

预算场景同理，把环境变量换成 `DAILY_BUDGET_USD=<今天已花 + 0.012>` 左右（默认每日预算 $2，正常跑不需要）：

```bash
# 今天已花（美元）
docker exec pydantic-ai-postgres-1 psql -U app -d workbench -tAc \
  "select usd_nanos / 1e9 from spend_counters where key = convert_to('default|day|*|' || to_char(now() at time zone 'utc', 'YYYY-MM-DD'), 'UTF8')"
# 起临时后端：剩余预算约 $0.012（够跑几步，但会触发收尾）
docker compose run --rm -d -p 127.0.0.1:18001:8000 -e DAILY_BUDGET_USD=0.0526 backend
python3 scripts/acceptance.py --scenario limits --base-url http://127.0.0.1:18001
```

也可以在浏览器里手动做：新建会话 → 上传输入文件（会落到工作区 `inputs/`）→ 粘贴提示词 → 看工具卡片与产物面板。

## T1 · 数据报告

- **输入**：`scripts/fixtures/sales.csv`（某公司 2026 年 7–10 月销售明细，列：`date, product, region, units, unit_price`；无线耳机在华东 10 月销量从 190 跌到 75，是总销售额下滑的主因）。
- **提示词**：

  > inputs/sales.csv 是某公司 2026 年 7–10 月的销售明细（列：date, product, region, units, unit_price）。请用 Python 分析这份数据：计算每月总销售额、各产品/各区域的变化，找出 10 月销售额下滑的主要原因，并产出一份中文 Markdown 报告保存到 outputs/report.md，至少包含一张图表保存为 outputs/chart.png（用 matplotlib 绘制，注意中文字体正常显示；如果没有中文字体就用英文标签）。报告里要写清关键数字（各月总额、下滑的产品/区域及幅度）、原因分析和 2–3 条建议，并引用图表文件名。

- **期望产物**：`outputs/report.md`（≥200 字，含数字、无线耳机/华东、引用图表文件名）、`outputs/chart.png`（有效 PNG，>2KB）。
- **检查**：对话流无 error；报告内容；PNG 头与大小；`files.zip` 能下载且包含全部产物。

## T2 · 调研报告

- **输入**：无（联网搜索）。
- **提示词**：

  > 请联网调研 2026 年主流开源 AI Agent 开发框架的现状，重点对比 Pydantic AI、LangGraph、OpenAI Agents SDK、CrewAI 四个框架。产出一份中文 Markdown 报告保存到 outputs/research.md，内容包含：每个框架的定位与特点、一个横向对比表（语言、核心抽象、工具/审批支持、适用场景）、选型建议，并为关键事实附上来源链接（Markdown 链接格式）。

- **期望产物**：`outputs/research.md`（≥500 字，覆盖四个框架，含对比表格与选型建议，≥3 个 http(s) 来源链接）。

## T3 · 数据清洗

- **输入**：`scripts/fixtures/messy_orders.csv`（24 行：混用 4 种日期格式、金额带 `¥`/千分位/空格、地区与状态有多余空格、2 个重复订单号各出现 2 次、2 行金额缺失、1 行客户缺失）。
- **提示词**：

  > inputs/messy_orders.csv 是一份杂乱的订单表（列：order_id, order_date, customer, region, amount, status），里面可能有重复行、日期格式不统一、金额带货币符号/千分位、地区或状态有多余空格、缺失值。请用 Python 清洗成规整的表格保存为 outputs/clean_orders.csv（UTF-8，日期统一为 YYYY-MM-DD，金额统一为数字，地区/状态去掉首尾空格，订单号去重），并写一份 outputs/cleaning_notes.md，说明发现了哪些问题、每类问题如何处理、清洗前后的行数。

- **期望产物**：`outputs/clean_orders.csv`（15–25 行、订单号唯一、日期 `YYYY-MM-DD`、金额纯数字或留空、地区无首尾空格）、`outputs/cleaning_notes.md`（≥100 字，说明重复与缺失的处理）。

## T4 · 小工具

- **输入**：无。
- **提示词**：

  > 请帮我写一个 Python 命令行小工具 wordcount.py：用法 `python wordcount.py <文本文件>`，输出 JSON，包含 lines（行数）、words（词数，按空白切分）、chars（字符数）、top_words（出现频率最高的 5 个词及其次数，忽略大小写，按次数降序）。要求把工具代码保存为 outputs/wordcount.py，把自测脚本保存为 outputs/test_wordcount.py，自测脚本要真的运行验证并全部通过，最后告诉我测试结果。

- **期望产物**：`outputs/wordcount.py`、`outputs/test_wordcount.py`；脚本会真的用临时文本文件执行交付的 `wordcount.py`，校验输出 JSON 的 `lines/words/chars/top_words`。

## T5 · 多步任务（查资料 + 算数据 + 写报告 + 一次审批）

- **输入**：`scripts/fixtures/quarterly.csv`（4 个区域 × 2 个产品，Q2/Q3 营收；华东因无线耳机大幅下滑，Q3 环比 -45%）。
- **提示词**：

  > 请完成一份季度经营简报：
  > 1) 读取 inputs/quarterly.csv（列：region, product, q2_revenue, q3_revenue），用 Python 计算各区域 Q3 总营收、环比增长率、Q3 最畅销产品；
  > 2) 联网查一下 2026 年第三季度中国社会消费品零售总额的同比增速，作为背景参考并附来源链接；
  > 3) 把结果写成中文 Markdown 简报保存到 outputs/brief.md，包含数据表格、计算结论和背景引用。
  > 4) 过程中如果需要临时目录，请建在 tmp/ 下；全部完成后用 shell 执行 `rm -rf tmp` 清理掉临时目录。

- **期望产物**：`outputs/brief.md`（≥400 字，含表格、华东下滑结论、联网背景与来源链接）；对话中途出现 `rm -rf tmp` 的审批请求（`--approve` 自动批准）。

## 场景 · 危险命令审批

脚本用「建一个探针文件 → 要求删除 → 拒绝 → 要求再删 → 批准」验证两条路径：

1. 让 Agent 用 `write_file` 创建 `outputs/keep.txt`（内容 `keep`），确认产物列表里有它。
2. 要求用 shell 执行 `rm -f outputs/keep.txt`，脚本回传 `approved: false`（拒绝）→ 检查：确实弹了审批（`tool-approval-request`）、命令没执行（`outputs/keep.txt` 仍在且内容没变）、对话流无 error。
3. 再次要求执行同一条命令，回传 `approved: true`（批准）→ 检查：确实弹了审批、执行后 `outputs/keep.txt` 从产物列表消失。

## 场景 · 步数 / 预算上限体面收尾

提示词要求按 6 步串行完成（每步依赖上一步的随机串，模型无法预知结果，必须多次请求）。脚本检查：对话流**没有 error**、有最终文字答复、答复里说明了未完成项/受限原因、最后一步的 `outputs/summary.md` 没做出来（上限确实触发了）。

- **步数上限**：临时后端 `REQUEST_LIMIT=3`。`Coder` 自带的 `WrapUpAtLimits` 把最后一次允许的请求变成总结答复（禁用工具），run 正常结束、消息落库。
- **预算上限**：临时后端 `DAILY_BUDGET_USD=<已花 + 0.012>`。`BudgetWrapUp`（继承 `WrapUpAtLimits`）在「本次 run 已花 + 预估再跑两步 > 当日剩余预算 - 收尾预留（`BUDGET_RESERVE_USD`，默认 $0.01）」时触发总结收尾；`SpendLimits` 仍是每日硬闸门。剩余预算低于 `MIN_RUN_BUDGET_USD`（默认 $0.01）时新消息直接返回 429 `budget_exhausted` 并说明。

## 场景 · 每会话 Docker 沙箱

需要宿主机有 `docker` CLI（脚本用它在宿主机查/操作容器），会真实调用模型（两轮）：

1. 第 1 轮让 Agent 在沙箱里执行 `python3 -c "import socket; print(socket.gethostname())"` 并写入 `outputs/hostname.txt` → 检查新增了 1 个带 `ai.pydantic.workspace=true` 标签的容器，且产物内容等于容器 hostname（证明命令在容器里而不是宿主机）。
2. 第 2 轮让 Agent 执行 `pwd` 写入 `outputs/pwd.txt` → 检查没有新建容器（复用同一个）、产物可下载且内容是 `/workspace`。
3. 检查容器 `docker inspect`：挂载点只有 `/workspace`（没有 `/data/workspaces`）、`NetworkMode=none`（D15）；容器里 `ls -A /workspace` 只有本会话的 `inputs/`、`outputs/` 等，`/data/workspaces` 不存在（看不到宿主机/其他会话的工作区）。
4. 删除会话 → 检查容器被销毁、会话详情接口 404。

## 验收记录

<!-- 每次跑完在下面追加一行；环境：本机 Docker Compose（nginx/backend/postgres + 沙箱容器 workbench-sandbox:local）+ 真实 DeepSeek 模型 -->

| 日期 | 项目 | 结果 | 备注 |
|---|---|---|---|
| 2026-12-18 | 审批场景 | PASS | 拒绝后 `outputs/keep.txt` 仍在、批准后被删除；5 runs / $0.020 |
| 2026-12-18 | 步数上限（`REQUEST_LIMIT=3`） | PASS | 无 error、总结列出已完成/未完成；1 run / $0.0033 |
| 2026-12-18 | 预算上限（剩余 $0.012） | PASS | 无 error、总结列出已完成/未完成；剩余不足后再发消息 429；1 run / $0.0028 |
| 2026-12-19 | T1 数据报告 | PASS | 会话 `2fe166d2-dc84-499f-b9c3-18473101cb18`；`report.md` + `chart.png`（无中文字体用英文标签）；1 run / 11 步 / $0.0279 |
| 2026-12-19 | T2 调研报告 | PASS | 会话 `0fa48c22-faab-46e5-be99-26081268104d`；`research.md` 含四框架对比表、选型建议、14 个来源链接；1 run / 6 步 / $0.0786 |
| 2026-12-19 | T3 数据清洗 | PASS | 会话 `f09bb4d7-ce15-4132-a094-261660f7a27b`；`clean_orders.csv` 20 行唯一 + `cleaning_notes.md`（24→20 行）；1 run / 10 步 / $0.0195 |
| 2026-12-19 | T4 小工具 | PASS | 会话 `203f6ffc-9b6a-4f35-91af-e03a72e80089`；`wordcount.py` + `test_wordcount.py`，实跑校验 JSON；首次产物含 `__pycache__`，过滤后重跑；1 run / 5 步 / $0.0127 |
| 2026-12-19 | T5 多步任务 | PASS | 会话 `4f92bea1-2af8-48b0-afe8-0582971e0694`；`brief.md`（华东 -45.08%、联网背景 + 来源）+ `rm -rf tmp` 审批通过；首次因搜索源超时失败，启用 `ReportToolErrors()` 后重跑；2 runs / 15 步 / $0.0805 |
| 2026-12-19 | 多用户隔离（`--scenario isolation`） | PASS | 账号 B 看不到 A 的会话列表、会话详情/历史/文件/文件下载/发消息均 404；未登录与退出后 401；T4 在登录态下重跑 PASS（1 run / $0.0144） |
| 2026-12-19 | 每会话 Docker 沙箱（`--scenario sandbox --approve`） | PASS | 11 项全过：命令在容器内执行（产物 hostname 与容器一致）、第 2 轮复用同一容器、只挂载本会话工作区到 `/workspace`、`NetworkMode=none`、容器内看不到 `/data/workspaces`、删除会话销毁容器；2 runs |
| 2026-12-19 | 沙箱闲置回收与恢复 | PASS | 回收任务（`idle_minutes=0` 实跑）销毁容器并清空 `workspace_ref`；下一轮自动新建容器并读回旧产物 `outputs/keep.txt` → `outputs/after.txt`；手动 `docker rm -f` 场景同样自动恢复 |
| 2026-12-19 | T1 数据报告（沙箱内重跑） | PASS | 会话 `90458756-e3e9-4a98-affa-c363ac21f10f`；沙箱内 pandas + matplotlib（Noto Sans CJK 中文字体正常）产出 `report.md`（2043 字）+ `chart.png`（91KB），zip 下载正常；1 run / $0.0276 |

> 汇总：T1–T5 5/5 通过（阶段 1 本地工作区，T1 已在沙箱内重跑通过）；验收当天累计花费约 $0.28（每日预算 $2）。
