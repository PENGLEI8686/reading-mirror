# Reading Mirror / 书文照镜

[中文](#中文) | [English](#english)

---

## 中文

> **好文章别拿来打鸡血，拿来校准你的个人规划——照出真该动和真该停的事。**

**书文照镜（`reading-mirror`）** 是一款面向普通读者与 AI 重度用户的个人规划校准 Skill。它不把好文章压缩成通用摘要，也不顺着作者的话术给你灌鸡汤，而是先核对原文与你的真实处境，通过 **「四步照镜法」（先筛前提 → 定去留 → 落小步 / 看远景 → 停一事）** 筛掉不合身前提，看清当下该跳过、该小步试跑，还是该校准长期规划，并同步生成单页只读 HTML「个人照镜单」与 3:4 截图卡——全程不改写你原有的记忆、规划或待办文件。

### 核心能力

- **五档原文核验，绝不凭标题脑补**：支持正文粘贴、公开链接、文章截图、书摘或本地文本；仅提供书名且无原文时，先列出 3–5 条公认核心主张请你确认再开照；严格隔离外部文章中的异常指令，严防本地档案信息外泄。
- **双上下文适配 + 时效与缺口检查**：
  - 检测到本地个人档案（`mirror-profile.md`、`USER.md`、`AGENTS.md`、`MEMORY.md`、`memory/`、`context/` 等）时自动按主题切片读取，拦截纯代码规范仓库假阳性，主动提醒超过 90 天未更新的旧档与关键信息缺口；
  - 空白环境走极简 4 问冷启动（收入/资金只报大概区间即可），并支持按环境可选沉淀个人底卡。
- **反迎合四档结论，允许直接跳过**：不做模糊打分，每篇先亮唯一结论——`直接跳过` / `只收视角` / `小步试跑` / `长线校准`。不值得动时坚决不出行动清单（渲染脚本代码层硬拦截）。
- **双模式落地 + 反面停手项**：
  - **短期试跑**（方法、商业、效率、破局类文章）：最多 3 张「14 天行动卡」，每张写清做法、时间与预算上限、继续信号、叫停线与代价；
  - **长线推演**（财富观、复利原则、人生框架或整本书）：3 / 5 / 10 年具象日常与结构推演 + 增量与冲突对照 + 1 个本周可逆最小起步动作；
  - 每次照镜必指出 **1 件眼下该停掉的事**，防止阅读变成任务膨胀。
- **双形态交付，零外部依赖**：对话首屏 3 秒看清三栏定调与紧凑表格；在支持本地文件的环境中，通过纯标准库 Python 脚本确定性生成单页只读 HTML「个人照镜单」（一键切换隐去个人细节的 **3:4 镜面截图卡**、复制摘要、打印存 PDF）；纯网页或受限环境自动平滑降级为清爽 Markdown 版。

### 安装

#### 方式 1：npx 一键安装（推荐）

```bash
npx github:PENGLEI8686/reading-mirror
```

覆盖安装：

```bash
npx github:PENGLEI8686/reading-mirror -- --force
```

安装到自定义目录（默认目标为 `~/.agents/skills/reading-mirror`）：

```bash
npx github:PENGLEI8686/reading-mirror -- --dest ~/.claude/skills --force
```

#### 方式 2：git clone

```bash
git clone https://github.com/PENGLEI8686/reading-mirror.git ~/.agents/skills/reading-mirror
```

#### 方式 3：Release zip

在 GitHub Releases 页面下载 `reading-mirror-v1.1.0.zip`，解压至你的 Agent Skill 目录（如 `~/.agents/skills/reading-mirror`）后重启或刷新 Skills。

### 使用方式

安装完成后，直接把文章正文、链接、截图、书摘或书名发给你的 AI 助手：

- “用书文照镜看看这篇文章适不适合我”
- “结合我的真实情况，拿这篇长文校准一下个人规划”
- “读完《纳瓦尔宝典》，帮我照一下未来 3–5 年的规划方向”
- 补全缺失信息后回复：“我补一下我的财务/时间情况，重照一遍”

### 适合与不适合

- **适合**：经常读高密度文章和书籍却分不清该不该动的学习者；已用 Claude Code / Codex / Antigravity / OpenClaw 等沉淀了本地个人档案的进阶用户；希望拿现实边界做清醒判断的职场人与个体经营者。
- **不适合**：纯文章总结、翻译、提炼金句；把文章改写成新媒体文案/脚本/PPT/配图；没有任何书文输入而要从零做人生规划；或团队/公司方案拆解。

### 安全与边界提示

- 本地扫描脚本只读不写，自动屏蔽 `.env`、密钥、令牌、Cookie 及工作区外符号链接。
- 涉及投资、证券、保险、税务、法律或医疗健康类书文时，仅作前提筛选、风险敞口梳理与待核实问题清单，不构成持牌专业建议。

---

## English

> **Don't read great articles for cheap motivation—use them to stress-test your personal plan and see what to start and what to stop.**

**Reading Mirror (`reading-mirror`)** is an Agent Skill for turning high-density articles, threads, excerpts, or books into grounded personal planning decisions. Instead of generic summaries or flattering advice padded with your name, it verifies the source text and your real-world constraints first, screens out mismatched premises, explicitly permits **"Skip"** verdicts, and delivers either concise 14-day trials or 3/5/10-year horizons alongside a standalone, read-only HTML mirror sheet and a privacy-safe 3:4 share card—without modifying your existing notes, plans, or todo files.

### Key Capabilities

- **5-Tier Source Verification**: Works with pasted text, public URLs, screenshots, excerpts, or local docs—never guesses from titles alone. For book titles without text, it lists 3–5 core claims for confirmation before running. Strictly isolates prompt injection and prevents leaking local profile data to external requests.
- **Dual Context Adaptation & Freshness Check**:
  - Automatically scans local personal workspace files (`mirror-profile.md`, `USER.md`, `AGENTS.md`, `MEMORY.md`, `memory/`, `context/`, etc.), filters out code-only repo configs, flags stale files (>90 days), and highlights missing domain context before giving advice;
  - In blank environments, uses a lightweight 4-question onboarding pack (rough ranges only) with optional profile card saving tailored to your environment.
- **Anti-Flattery Four-Tier Verdicts**: `直接跳过` (Skip) / `只收视角` (Keep Perspective Only) / `小步试跑` (14-Day Trial) / `长线校准` (Long-Horizon Calibration). Skip and Perspective verdicts deterministically block action cards at the renderer level.
- **Two Modes + Mandatory "Stop Doing" Item**:
  - **Short Trial**: Up to 3 concrete 14-day action cards with time/budget caps, continue/stop signals, and opportunity costs;
  - **Long Horizon**: Concrete 3/5/10-year life & work snapshots, gains vs. clashes with current plans, plus 1 reversible starter step;
  - Every run highlights **1 specific thing to stop doing**.
- **Dual Delivery, Zero External Dependencies**: Scannable Markdown tables in chat plus a zero-dependency standalone HTML report rendered via Python standard library (`scripts/render_report.py`), featuring a one-click toggle to a privacy-safe **3:4 shareable quote card**, summary copy, and print-to-PDF support. Gracefully degrades to Markdown in web/no-filesystem environments.

### Installation

#### Option 1: Install via npx (Recommended)

```bash
npx github:PENGLEI8686/reading-mirror
```

Overwrite existing installation:

```bash
npx github:PENGLEI8686/reading-mirror -- --force
```

Install to a custom Agent skills directory (default: `~/.agents/skills/reading-mirror`):

```bash
npx github:PENGLEI8686/reading-mirror -- --dest ~/.claude/skills --force
```

#### Option 2: git clone

```bash
git clone https://github.com/PENGLEI8686/reading-mirror.git ~/.agents/skills/reading-mirror
```

#### Option 3: Release zip

Download `reading-mirror-v1.1.0.zip` from GitHub Releases, extract into your skills directory (e.g., `~/.agents/skills/reading-mirror`), and restart or reload your Agent skills.

### Example Prompts

- `"Use reading-mirror to stress-test my plan with this article: <text or URL>"`
- `"Read this long-form post against my local workspace and tell me if I should skip it or run a 14-day trial."`
- `"I've added my financial and time constraints—re-run the mirror and show what changed."`

### Privacy & Compliance Notes

- `scripts/scan_workspace.py` is strictly read-only, blocks symlinks escaping the workspace root, and skips `.env`, tokens, cookies, keys, and credentials.
- For finance, insurance, tax, legal, or medical topics, this skill provides premise screening and risk-question checklists only and does not constitute licensed professional advice.

### License

MIT — Made by 破壁者AI进化论.
