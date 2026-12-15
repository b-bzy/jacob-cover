# jacob-cover · Agent 自主模式（SOP）

这是 jacob-cover 的**第二种执行轨道**。和默认的脚本模式不同，本模式不跑 `tools/script_mode.py`、不需要 DeepSeek 与 SenseNova 的 Key：由执行的 Agent 用自己的多模态读稿判形态，用自己的生图工具出背景，最后仍由 `layout.py` 拼版。

视觉标准仍然只有一份：`SKILL.md` 的硬规则 + `references/白板形态.md` + `references/背景场景.md`。本文件只规定「怎么跑」，不重复标准。

## 何时走这一轨

按 `SKILL.md` 的模式选择顺序执行：用户本次明确指定 > `state.json` 里记的 `mode` > 首次询问。依赖缺失只决定能否执行，不擅自改模式。

## 前提（不满足就别硬跑）

1. **能读稿/字幕**（或用户直接给要点）：白板内容必须来自视频内容，不猜。
2. **有生图工具**，能按 `references/背景场景.md` 的 prompt 出三画幅背景；没有就复用 `styles/<风格>/scenes/` 里现成的场景，或回退风格包背景，并说明。

## 与脚本模式的对照

| 环节 | 脚本模式（默认） | Agent 自主模式（本文件） |
| --- | --- | --- |
| 读稿 | `tools/script_mode.py` 读 srt/ass/txt/md | Agent 自己读 |
| 形态判断 | DeepSeek V4.1 Flash 出 JSON | Agent 自己按三问判断 |
| 标题 | `--title` 定稿后逐字锁定 | 用户定稿后写 config |
| 背景 | SenseNova U1-Pro 缺啥补啥 | 宿主生图工具按 prompt 出 |
| 拼版 | `layout.py` | 同一份 `layout.py` |
| 体检 | `board_check.py` + 像素自检 | 同一份 `board_check.py` + 目测 |

## 执行步骤

### 1. 建工作目录

```bash
VIDEO_DIR="<视频或截图所在目录>"
VIDEO_STEM="<视频文件名，不含扩展名>"
RUN_DIR="$VIDEO_DIR/$VIDEO_STEM.jacob-cover"
mkdir -p "$RUN_DIR"
```

### 2. 读内容，提炼两行标题

- 先读字幕/文稿（`01_稿件/` 里的 md/srt，或 ChatCut `read_captions`）。
- 草拟 **3 个候选**，每个写死两行（`第一行 / 第二行`），直白说清「是什么+怎么样」或「干什么+什么结果」。
- 用户定稿后逐字锁定：只断行，不改写、不加标点、英文名/版本号不从中间断。

### 3. 判白板形态（先读 `references/白板形态.md`）

只问一句：**把这几项排成五行，观众会不会误以为它们平级？**

> 证据白板（`evidence` + `board_evidence.py`）可用：视频里有真实界面/作品/数据面板时优先它（抽帧选块 → U1 重绘内容卡）。

- `diagram`（默认优先）：流向、分叉、收窄、层级、占比、架构闭环 → 抽实体 → 抽关系 → 选形状 → 填 2–4 字标签
  - 已实现：`funnel`、`split`、`balance`、`loopline`（串行主线+验收回环）；其他按 `references/新形状设计.md` 五步自造
  - 节点 ≤6；靠“其他/等等”凑数、要文字解释才懂的，换形状
- `list`（仅当内容天然是并列/清单）→ 恰好 5 行（序号 / 2 字主词 / ≤12 字副题）；不要默认并列式
- `image`：工具实操，作者已手动选好图，直接传 `board.image` / `board.images`

主词必须真的 2 个字。

### 4. 写 config.json

字段见 `SKILL.md`。标题已定稿、白板已成形、`scene` 从 `references/背景场景.md` 的场景清单里按气质选（不要沿用上一条），`icons` 只放视频里真的用到的。

### 5. 背景：按 prompt 出三画幅（或复用）

- 场景缺图时，按 `references/背景场景.md` 的 prompt 模板（共用 `styles/<风格>/style.json` 的 lineage/negatives，只换场景段）出 `bg-4x3.png` / `bg-3x4.png` / `bg-16x9.png`，存进 `styles/<风格>/scenes/<场景>/`。
- 构图三铁律：左上留白给标题、右下有落脚地、地平线压在下三分之一。
- 没有生图工具：复用已有场景，明确说明“本次未新出背景”。

### 6. 拼版

```bash
python3 layout.py config.json
```

### 7. 几何体检（三画幅全 PASS 才交付）

```bash
python3 tools/board_check.py config.json --verbose
```

### 8. 目测抽检

至少看一张（`see_image`）：标题逐字、图标齐全、人像不越画布、无遮挡。

### 9. 收尾

把 `config.json`、`analysis`（若脚本模式跑过）、三张成品路径写进 `$RUN_DIR/cover_plan.md`，列出实际尺寸、用到的背景/图标和逐画幅结论。

## 不可违反

- 标题不改写，只断行；用户给的原文优先。
- 白板由引擎画，不本地贴字、贴图；文字只用 `layout.py`/`diagram.py` 渲染。
- 一片一景；不把上一条的场景当默认；`_placeholder/` 占位图不许交付。
- 形态对不上就新造或换 list，不硬套上一条的形状。
- 所有文字来自当前视频/稿件，不编造数字、工具名、结论。
- 交付前不目测就宣称完成。
