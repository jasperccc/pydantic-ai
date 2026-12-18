# 前端设计规范（UI / 交互 / 质量门禁）

> 目标：不是"能看"，而是**对标 Codex、Apple HIG、Google Antigravity、Linear、Vercel 那种大厂产品质感**——克制、精密、有秩序、动效短而准，一眼不像 AI 糊出来的。

## 1. 我们要的气质

大厂工具类界面（Codex 网页版、Antigravity、Linear、Raycast、Apple 系统设置）的共同点：

- **克制**：黑白灰为主，只留一个强调色；颜色只用来表达状态和焦点，不做装饰。
- **层级靠排版**：字号、字重、间距、1px 细线，而不是阴影、渐变、彩色卡片。
- **密度适中**：信息紧凑但呼吸感够；默认 13–14px 正文，不是满屏 16px。
- **动效短而准**：只动 `opacity` / `transform`，120–240ms，只在"回应用户操作"或"说明变化"时动。
- **细节完整**：空状态、加载、失败、禁用、焦点环、键盘操作、暗色模式全都想到。

反过来说，**AI 味**长这样（全部禁止）：紫色渐变、霓虹光晕、玻璃拟态满屏、每个卡片大圆角 + 灰阴影、卡片套卡片、emoji 当图标、标题上方小号全大写眉标、标题里单独染一个词、没有意义的 01/02/03 编号、假大空的"10,000+ 用户"数字、每个页面结尾都放订阅框。

## 2. 设计类 Skill 调研结果

这些 skill 都是"给 AI coding agent 看的专业手册"，不改变产品代码。我筛了一遍，结论如下：

| Skill | 来源 | 适合干什么 | 结论 |
|---|---|---|---|
| **frontend-design** | Anthropic 官方（anthropics/skills） | 定审美方向：先想清楚排版、配色、版式再写代码；避开"生成感"；两遍流程（先出设计计划再实现） | **主选**：每次做新页面前先过它 |
| **impeccable** | pbakaus（开源） | 针对**已有界面**迭代：24 个命令（`critique` / `audit` / `polish` / `typeset` / `layout` / `animate` / `harden` / `live` 等）+ 63 条确定性规则的反 AI 味扫描器（`npx impeccable detect`，不用 LLM、可进 CI）+ 浏览器实时改样式 | **主选**：每个界面做完必须过它的检查 |
| **web-design-guidelines** | Vercel Labs（开源） | 审查清单：交互、焦点、动画、布局、表单、暗色模式、性能、无障碍，共 100+ 条 | **主选**：审查用，和 impeccable 互补 |
| Taste Skill 2.6 | Leonxlnx（MIT） | 选布局、写文案、浏览器实测；内置 56 种站点风格 + 20 种仪表盘方向，明确支持 dashboard | 可选：做仪表盘/落地页时参考 |
| Hallmark | Together AI（MIT，2026-12 新出） | 50 套主题、四步流程（真实素材 → 选主题 → 排版 → 真实浏览器 + 新视角复审）；三层规则 Floor/Reflex/Finish | 备选：偏营销落地页，**不适合做主工作台**；它的三层规则思想我们借用 |
| UI UX Pro Max | nextlevelbuilder | 设计系统生成器：按产品类型出配色/字体/风格/反模式 | 可选：快速起设计系统时参考 |

**怎么用（写进流程）**

```bash
# 1. 主选三件套
npx skills add anthropics/skills --skill frontend-design           # Anthropic 官方
npx impeccable install                                             # 交互式选择你的 agent；装好后跑 /impeccable init
npx skills add https://github.com/vercel-labs/agent-skills --skill web-design-guidelines

# 2. 可选
npx skills add Leonxlnx/taste-skill --skill design-taste-frontend  # dashboard 方向参考
npx skills add nutlope/hallmark                                    # 以后做官网/落地页再用

# 3. 不依赖 agent 的命令行检查（进 CI / pre-commit）
npx impeccable detect frontend/src/          # 63 条规则扫 AI 味
```

- 开工时把这三个 skill 的 `SKILL.md` 拷进项目 `.skills/`，并在 `AGENTS.md` 里写明"写任何前端代码前先读 `docs/frontend-design.md` 和 `.skills/frontend-design/SKILL.md`；提交前必须过 `impeccable detect`"——这样以后换任何 coding agent 都不会跑偏。
- 第一次用：`/impeccable init`（写 `PRODUCT.md`）→ `/impeccable document`（把本文件的规范沉淀成 `DESIGN.md`）→ 之后每个页面 `/impeccable critique` + `/impeccable audit` + `/impeccable polish`。

## 3. 组件与依赖选型

| 用途 | 选型 | 说明 |
|---|---|---|
| 基础组件 | **shadcn/ui**（Radix + Tailwind） | 源码拷进项目，随便改；无障碍和键盘交互开箱可用 |
| AI 对话组件 | **AI Elements**（Vercel，基于 shadcn/ui） | 组件：Conversation、Message、PromptInput、Attachments、Reasoning、ChainOfThought、Shimmer、Tool、Terminal、CodeBlock、Confirmation（审批）、Task、Plan、Queue、Sources、Artifact、FileTree、WebPreview、ModelSelector、Context（上下文占用）、Suggestion。已宣布并入 shadcn/ui，但组件仍是 shadcn 风格、源码进项目，不影响使用 |
| 流式 Markdown | **streamdown**（Vercel） | 专为 AI 流式输出设计：未闭合的代码块、表格、公式不会闪；配 `remark-gfm` + Shiki 代码高亮 |
| 动效 | **motion**（原 framer-motion） | 只做布局过渡、展开/收起、进出场；能用 CSS 的就用 CSS |
| 图标 | **lucide-react** | 尺寸 14 / 16 / 20，描边 1.5–1.75，统一不混用 |
| 字体 | **Geist + Geist Mono**（`@fontsource-variable/geist`） | 中文走系统字体栈：PingFang SC / HarmonyOS Sans SC / Noto Sans SC / Microsoft YaHei |
| 分栏 | **react-resizable-panels** | 左会话栏 / 中间对话 / 右侧工作区，可拖拽可折叠 |
| 长列表 | **@tanstack/react-virtual** | 消息多时虚拟滚动（阶段 2 再加） |
| 提示 | **sonner** | 轻提示；错误不用 alert |
| 命令面板 | **cmdk** | 阶段 2 做 ⌘K 新建会话/切换模型 |

## 4. 设计 Tokens（直接照这个写 CSS 变量）

**颜色 · 亮色**

| Token | 值 | 用途 |
|---|---|---|
| `--bg` | `#FFFFFF` | 主背景 |
| `--surface` | `#F7F7F8` | 侧边栏、右侧面板 |
| `--surface-2` | `#EFEFF1` | 悬停、选中、标签底 |
| `--border` | `#E6E6E9` | 1px 细线 |
| `--border-strong` | `#D2D2D7` | 输入框聚焦前、分割线加重 |
| `--text` | `#111113` | 主文字（不用纯黑） |
| `--text-2` | `#55555C` | 次要文字 |
| `--text-3` | `#8E8E96` | 占位、时间戳 |
| `--accent` | `#2F6BFF` | 链接、焦点环、选中态（只做强调，不大面积铺） |
| `--success` / `--warning` / `--danger` | `#188A42` / `#B45309` / `#C62828` | 状态色 |
| `--approval-bg` / `--approval-border` | `#FFF8EB` / `#F1D08A` | 审批卡片底色与描边 |

**颜色 · 暗色**

| Token | 值 |
|---|---|
| `--bg` / `--surface` / `--surface-2` | `#0B0B0D` / `#111114` / `#1A1A1E` |
| `--border` / `--border-strong` | `#24242A` / `#34343C` |
| `--text` / `--text-2` / `--text-3` | `#F2F2F3` / `#A3A3AD` / `#6E6E78` |
| `--accent` / `--accent-soft` | `#6B93FF` / `#17203A` |

**字体与字号**

- UI：`"Geist Variable", "PingFang SC", "HarmonyOS Sans SC", "Noto Sans SC", "Microsoft YaHei", sans-serif`
- 等宽：`"Geist Mono Variable", "JetBrains Mono", ui-monospace, monospace`
- 字号：12（元信息）/ 13（次要 UI）/ 14（正文默认）/ 16（小节标题）/ 20（页面标题）/ 28（空状态大标题）
- 行高：正文 1.55，标题 1.3；字重只用 400 / 500 / 600；标题字距 `-0.01em`
- 对话正文最大宽度 **760px**，每行 60–75 个字符

**间距 / 圆角 / 阴影**

- 间距基数 4px：常用 4 / 8 / 12 / 16 / 20 / 24 / 32 / 48
- 圆角：6（小控件）/ 8（按钮、输入框）/ 12（卡片）/ 16（输入框大框）/ full（胶囊、头像）
- 阴影几乎不用：默认 1px 边框 + `0 1px 2px rgba(0,0,0,.04)`；只有弹层才给柔和投影

**布局尺寸**

- 顶栏 48px；左侧会话栏 260px（可折叠）；右侧工作区 380px（可折叠）；中间对话流弹性，内容居中最大 760px
- 侧边栏条目高 32px；输入框最小高 56px、最大 200px 自适应；发送/停止按钮 32px 圆形

## 5. 页面与组件规范

**整体布局（三栏）**

```
┌───────────┬──────────────────────────────┬──────────────────┐
│ 会话列表   │ 顶栏：标题 · 模型 · 用量       │ 工作区 / 产物     │
│ 260px     ├──────────────────────────────┤ 380px            │
│           │ 消息流（居中，最大 760px）      │ 文件树 / 预览 /   │
│ ＋ 新建    │                              │ diff / 下载      │
│           │                              │                  │
│ 今天/昨天  ├──────────────────────────────┤                  │
│           │ 输入框（含上传、发送/停止）     │                  │
└───────────┴──────────────────────────────┴──────────────────┘
```

**空状态（新会话）**：居中放产品名（20px 中等字重）+ 一句话说明（14px 次要色）+ 3 张示例任务卡片（细边框、悬停变 surface-2、无渐变）+ 下方就是输入框。不画大插画、不放 emoji。

**消息流**
- 用户消息：右对齐浅底气泡（`--surface-2`，圆角 12，最大宽 70%）；助手消息：占满宽度、无气泡、直接排版（Codex 风格）。
- 流式输出：文本末尾 2px 闪烁光标；Markdown 用 streamdown 增量渲染；代码块带语言标签、行号（可选）、复制按钮；表格可横向滚动。
- 思考过程：默认折叠，一行"思考了 12 秒" + 展开箭头；流式时用轻微 shimmer（文字从左到右扫过），结束后停止。
- 每条助手消息底部一行元信息（悬停才明显）：步数 · tokens · 费用 · 耗时。

**工具调用时间线（核心视觉）**
- 连续的工具调用合成一组，左侧一条 1px 竖线串起来，每项一行：状态图标（转圈 / 对勾 / 感叹号）+ 工具名（等宽 12px）+ 一句摘要（如 `shell · python analyze.py`）+ 展开箭头。
- 展开后：`shell` 显示命令行 + 等宽终端输出（折叠超过 12 行）；`write_file` 显示路径 + 行数；`edit_file` 显示红绿 diff；`read_file` / `grep` 显示摘要；`web_search` / `web_fetch` 显示来源列表（favicon + 标题 + 域名）。
- 失败：整行淡红底 + 红色描边 + 失败原因 + "重试"文字按钮。
- `delegate_task`：嵌套卡片，显示子任务描述和状态，可展开看子时间线（阶段 1 只显示折叠卡片）。

**审批卡片（视觉重点，但不吓人）**
- 琥珀色描边 + 浅底；左上盾牌图标 + "需要你的确认"（14px 中等字重）；中间等宽代码块显示要执行的命令；下面一行"原因：……"；右侧按钮：`拒绝`（次按钮）+ `批准`（主按钮，黑底白字）+ 文字按钮"本次会话内总是允许"；右下角倒计时（10:00 递减，10 分钟自动拒绝）。
- 决定后收成一行："已批准 · rm temp.log"（对勾）或 "已拒绝"（灰）。

**产物区**
- 一次运行结束后，消息流末尾出现"交付物"块：文件卡片（类型图标 + 文件名 + 大小 + 下载按钮），点击在右侧面板预览。
- 右侧面板：顶部"文件 / 产物"切换 + "全部下载"（zip）；文件树悬停显示下载图标；预览支持 md / txt / csv（表格）/ png / svg / pdf，其余显示"该格式不支持预览，请下载"。

**输入框**
- 大圆角 16、1px 边框、聚焦时边框变 `--accent` + 3px 淡光环；多行自适应；左下角回形针（上传）+ 模型胶囊；右下角圆形发送按钮（空内容时禁用变灰；运行中变方形"停止"）。
- 拖拽文件到窗口时出现整页虚线蒙层"松开上传"。
- 下方一行小字：`Enter 发送 · Shift+Enter 换行`。

**状态规范**：每个异步区域都要有 加载（骨架屏，延迟 150–300ms 出现、至少显示 300–500ms 防闪）/ 空 / 失败（原因 + 下一步按钮）三态；不要只留转圈。

## 6. 动效规范

- 时长：悬停/按下 120ms；展开/收起 180ms；面板折叠 220ms；新消息进场 180ms。
- 缓动：`cubic-bezier(0.2, 0, 0, 1)`（快出慢停）；不要弹跳弹簧满屏。
- 只动 `opacity` / `transform`（以及用 Motion 的 layout 动画做高度展开）；**禁止 `transition: all`**。
- 会动的地方：新消息淡入上移 4px、工具卡片展开、审批卡片出现、侧栏折叠、按钮按下 scale 0.98、shimmer。
- 不动的地方：正文文字不逐字跳动、不做视差、不做背景光晕动画。
- `prefers-reduced-motion: reduce` 时全部退化为瞬时切换。

## 7. 反 AI 味禁止清单（写代码时对照）

- 不用紫色/蓝色渐变背景、霓虹光晕、玻璃拟态、3D 漂浮卡片
- 不用 emoji 当图标；不用"01 / 02 / 03"除非真是步骤；不做全大写加宽字距的眉标；不在标题里单独染一个词
- 不卡片套卡片；不同层级不用同一个圆角；不给所有东西加阴影
- 不用纯黑 `#000`、纯白文字配彩色底、彩色底上放灰字
- 不用 `Inter` 渲染中文（显式写中文字体栈）
- 不编造假数据、假头像、假 logo
- 表单/按钮文案说人话：按钮写"批准"而不是"提交"；错误说清原因和下一步

## 8. 质量门禁（以后每个界面都这么过）

1. **写前**：对照本文件的 tokens 和组件规范；新页面先写 5 行设计计划（版式、层级、强调点）。
2. **写后**：Playwright 截图四张——1440×900 亮色、1440×900 暗色、1280×800、768 宽；逐张自查：对齐、溢出、焦点环、对比度、空/错状态。
3. **自动检查**：`npx impeccable detect frontend/src/`（0 条 P0/P1 才算过）；用 `web-design-guidelines` skill 审一遍改动的文件。
4. **人工过一遍**：用 `/impeccable critique` 打分并按优先级修；`/impeccable polish` 做最终打磨。
5. **阶段 2 起**：把 `impeccable detect` 放进 CI，前端改动必须过。

## 9. 阶段 1 前端落地顺序

1. 初始化 Vite + React + TS + Tailwind，写入上面的 CSS 变量（亮/暗两套）和字体。
2. 装 shadcn/ui 基础件（button、input、textarea、tooltip、dropdown、dialog、tabs、scroll-area、sonner）+ AI Elements 的 conversation / message / prompt-input / reasoning / tool / confirmation / artifact / file-tree / code-block / terminal / sources。
3. 搭三栏布局外壳（react-resizable-panels），先做亮色，再做暗色。
4. 对话流：`useChat` 接 `/api/chat`，streamdown 渲染，工具卡片（先 shell / write_file / edit_file / read_file / grep / web_search / delegate_task 7 种），审批卡片，产物卡片。
5. 空状态、骨架屏、错误态、断线重试。
6. 截图 + `impeccable detect` + web-design-guidelines 审查，修完才算阶段 1 前端完成。
