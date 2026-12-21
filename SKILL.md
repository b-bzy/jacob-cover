---
name: jacob-cover
description: 给 Jacob 的视频生成三画幅封面（4:3 B站 / 3:4 小红书 / 16:9）。十二个内置风格：宫崎骏·水彩田园（默认）、日系动画、黏土定格、未来主义、红金国潮、明亮画廊、梵高、蒸汽波、青花瓷绘、像素艺术、低多边形、Q版；白板支持抽帧证据卡（evidence，DeepSeek 多模态选块 + U1-Pro 重绘内容卡）、矢量关系图（funnel/split/balance/loopline/新造）、清单 / 截图。触发词：做封面、jacob-cover、出封面。开头必跑 Ask-gate；标题作者定稿后锁定原文，只断行不改写。
---

# jacob-cover

## 启动时同步技能

每次调用先运行 `python3 tools/update_skill.py`，以本技能目录为命令目录。在视频工作区可用 `./run python "jacob-cover/tools/update_skill.py"`。脚本检查 GitHub 的 `main`，有新版本时快进当前干净的克隆。更新完成后重新读取本文件再执行。离线、无仓库权限或本机有改动时，按脚本反馈继续使用可用版本。跨电脑请采用同一 GitHub 仓库的克隆，私有仓库使用有读取权的账号。


当工作区已启用 [jacob-pipeline](../Jacob风格库/jacob-pipeline/SKILL.md) 且委托直接出结果时，优先按该配置执行。用原片内容做键，三阶段联动时按 cut-cover-publish 配置显式使用 random 无放回抽取，独立使用时按 auto 顺序轮转。两种模式各自复用同片记录，复用风格内置人像，缺标题由 Agent 从本期稿件选定并记为 draft。使用 tools/agent_scene.py 提取稿件中的产品。优先从本机库抽取完整背景，作者需要新景时才生成。外部接口检测结果不代表宿主生图工具的可用性。此模式跳过下文的重复询问，保留校验和明确给定的原文。优先从当前原片取证，Logo 与原文、数据统一放入白板。

为一条视频生成三画幅封面。布局骨架不变，六个槽位（人物 IP / 题目 / 背景 / 白板内容 / 工具图标 / 风格包）按视频内容换。

## 定稿交接

将确定采用的 4:3、3:4、16:9 三张封面和标题原文一起交给 Jacob-publish。封面标题的断行保留在图中，文件名合并断行并统一用于三版 MP4 和三张 PNG。新封面发布前用 `jacob-publish/scripts/finalize_media.py` 更新三个画幅的第一帧。横屏使用 16:9 定稿，小红书使用 3:4 定稿，抖音使用同一张 3:4 定稿适配出的 9:16 首帧。

为一条视频生成三画幅封面。布局骨架不变，六个槽位（人物 IP / 题目 / 背景 / 白板内容 / 工具图标 / 风格包）按视频内容换。

## 位置与资产

- 引擎：`<本 skill 目录>/layout.py`（读 `styles/<名>/style.json` 的主题色，缺省=宫崎骏现值）
- 风格包：`styles/<名>/`（bg-4x3/3x4/16x9.png、portrait.png、font.ttf、可选 font_board.ttf、style.json）
  - `ghibli` 宫崎骏（默认）· `anime` 日系动画 · `claymation` 黏土定格 · `futurism` 未来主义 · `guochao` 红金国潮 · `gallery` 明亮画廊 · `vangogh` 梵高 · `vaporwave` 蒸汽波 · `porcelain` 青花瓷 · `pixel` 像素艺术 · `lowpoly` 低多边形 · `chibi` Q版
  - 2026-12-15 废弃：`lineart` 极简单线、`editorial` 清爽科技杂志（归档在仓库 `_资料/废弃风格-2026-12-15/`）
- 图标库：`icons/`（按视频实际用到的工具挑）
- 品牌 Logo：`brand-logos/`（28 个 AI 产品的透明 PNG，迁移自 oil-cover；按主产品匹配，见 `tools/match_logos.py`）
- 配置：`config.json`（每次生成前更新标题/白板/图标）

## 模型与 Key

| 用途 | 模型 | 入口 |
| --- | --- | --- |
| 多模态选块 / 起草标题 | `deepseek-v4.1-flash` | SenseNova `chat/completions`（钥匙 `SENSITIME_API_KEY`） |
| 生图（背景/人像/场景） | `sensenova-u1-pro` | SenseNova `images/generations` / `images/edits` |

- 钥匙只从环境变量 `SENSITIME_API_KEY` 或 `~/.dsh/.credentials.yaml` 读，**不写进 config、日志、prompt**。
- 日常出封面不调生图；只有新增风格包、换场景、换人像、跑证据白板清洗时才花额度。
- 两个模型都走同一把钥匙；没有钥匙时：多模态步骤会明确报错，不静默降级。
- **模型分工是硬约束（不许混用）**：`sensenova-u1-pro` / `u1.5-lite` / `u1.6-lite` 是**生图模型**（`mode=image`），只能在 `/images/generations`、`/images/edits` 里用；**绝不能**在模型选择器里把它们选成对话模型，也不要传给 `--analysis-model`、`--model` 或 `SN_CHAT_MODEL`——那样 `chat/completions` 会直接回 400「模型未找到」。对话/多模态统一用 `deepseek-v4.1-flash`（或 `sensenova-6.8-flash`）。
- 守卫已内置：`tools/sn_api.py` 的 `ensure_chat_model()` / `ensure_image_model()` 会在调用前校验模型能力并抛错；`gen_images.py`、`gen_scenes.py`、`script_mode.py`、`preflight.py record` 都接了守卫。选错模型会立刻失败，不会跑到超时。

## 两种执行模式（设一次，以后不问）

| | 脚本模式（默认） | Agent 自主模式 |
| --- | --- | --- |
| 怎么跑 | 跑 `tools/script_mode.py` | 代理按 `references/agent-native-flow.md` 自己跑 |
| 判形态 / 断标题 | DeepSeek V4.1 Flash（SenseNova 对话接口） | 代理自身多模态 |
| 背景 | SenseNova U1-Pro，缺哪张补哪张 | 宿主生图工具，按 `references/背景场景.md` |
| 依赖 | Python + Pillow + SenseNova key | 仅代理自身能力 |
| 适合 | 批量、可复现、无人值守 | 零 key、临时一条、要代理临场判断 |

选择顺序：

1. 本次用户明确指定 → 按指定跑，不改默认。
2. `state.json` 的 `mode` 有值 → 直接按它跑。
3. 都没有（首次）→ 问一次，然后落盘：

```bash
python3 tools/preflight.py record --mode script          # 或 agent-native
```

用户随时可以说「换自主模式 / 换脚本模式」覆盖默认。**模式只决定谁分析、谁生图；标题定稿、硬规则、四形态、体检标准两种模式完全一致。**

### 脚本模式入口（默认）

```bash
python3 tools/script_mode.py --video "…/02_视频文件/x.mp4" \
    --subtitle "…/01_稿件/V1.md" --title "第一行|第二行"
```

- **不给 `--title`**：只打印 3 个候选并退出码 3，等作者定稿；不落 config。
- **白板形态：视频里有真实界面/作品/数据面板 → 优先 `evidence`（抽帧选块 + U1 重绘内容卡）；有架构/关系 → `diagram`（`loopline` 主线+验收回环）；天然并列/流程 → `list`；已选截图 → `image`。**
- 场景缺背景自动用 SenseNova 补；没 key 回退风格包背景并提示。
- 写完 config 依次跑 `layout.py`（内含 guard）→ `board_check.py`；退出码 `0`=三画幅全 PASS / `3`=有 FAIL。
- 离线自测：`--analysis-json fake.json --no-render`（不调模型）。

### 自主模式入口

先读 `references/agent-native-flow.md`，按其中 9 步执行；背景与证据由代理自己的视觉/生图工具完成，拼版与体检仍用 `layout.py` + `board_check.py`。

## 第 0 步 · 启动提问（Ask-gate，不许跳）

每次触发本 skill，**先跑体检、再问人，问完才动版面**：

```bash
python3 tools/preflight.py --style <风格包名> --video <视频路径>
```

体检只读、不改任何文件，退出码 `0`=就绪 / `3`=有必修项（会列 `pending`）。然后按三条用 `ask_user_question` 问，一次问完本轮的项：

| 检查项 | 频次 | 问什么 | 选项至少给 |
| --- | --- | --- | --- |
| **执行模式** | **仅首次** | 脚本模式还是 Agent 自主模式 | 脚本（默认，可复现）/ 自主（零 key、代理临场判断） |
| **原始视频** | **每次启动** | 这次做哪条片子的封面，文件是否已导入 | 已导入的路径 / 项目 `02_视频文件` 里的候选 / 别的项目 / 本次只做风格实验 |
| **人物 IP** | **仅首次** | skill 里有没有这个人的人像，要不要现在换照片 | 用现有 `portrait.png` / 现在换照片 / 本次不要人像 |
| **生图模型** | **仅首次** | 用哪个生图后端 | 体检发现的（env / key 文件）/ Codex 侧 / 新给 API / 本次不重绘 |

“首次”的判定是 `state.json` 里没有 `onboarded_at` 或没有 `mode`。四项问完后落一条记录（**只记标签和路径，不记 key 明文**）：

```bash
python3 tools/preflight.py record --mode script --video <路径> --ip <路径|keep|none> \
    --backend <标签> [--api-base ...] [--model ...] [--key-env <环境变量名>]
```

之后每次启动只问 **视频** 这一项，模式/人像/后端按记录直接复用，除非用户说要换。
确认的视频路径就是本次 `config.json` 的 `video`，写进 config 再跑 `layout.py`。

### 第二波 · 这条片子的两个决定（**每次都问**）

第一波确认视频后立刻问，这两项是按片子走的，不是一次性配置。

**1. 题目**

**代理只草拟，作者定稿才锁。** 顺序：

1. 先读字幕/稿（ChatCut `read_captions`，或项目 `01_稿件/`），跑：
   ```bash
   python3 tools/title_draft.py --text <字幕或稿件> --json
   ```
   它按 A/B 规则一次给 3 个候选，每个两行：
   - **A 类**（新模型/新工具评测）：第一行短名 ≤14 字符，第二行 4–6 字直给发问或判断（`MiniMax M4 / 效果如何？`）
   - **B 类**（痛点/方法/复盘）：两行各 4–5 字（`AI写网页 / 少点AI味`）
   - 全部直白：一眼说清「是什么 + 怎么样」或「干什么 + 什么结果」；禁悬念、隐喻、反转短语、悬空数字（`成本仅1/5`）、空洞模板副行
2. 把 3 个候选**原样**放进 `ask_user_question`（每项两行写死），再加一项「我自己写，原文给你」。
3. **作者自己给的一律优先**，只断行、不改写、不加标点；英文名、版本号不从中间断开。
4. 定稿后写进 config：`title`（两行）+ `title_raw`（定稿原文，用于校验没被改写）+ `title_source: author|draft`。锁定后再也不许"顺手优化"。

> 一眼看懂自检：两行连读，要停半秒想「这啥意思」就是绕了，换下一个候选。

**2. 图片风格**

- **先出示例图，再问**：`python3 tools/style_board.py --out /tmp/style-board.png`
  它把 `styles/<包>/sample.png` 拼成一张风格板（每款一张真实成品封面）。把这张图在对话里放出来，
  再发 `ask_user_question` —— 提问工具只能带文字选项，图必须提前贴，否则用户只能看名字瞎选。
- 选项 = `styles/` 现有包（`preflight --json` 的 `styles` 字段给出名字 / 定位 / 字体 / `sample` 路径）
- 现有十二款：`ghibli`（默认）`anime` `claymation` `futurism` `guochao` `gallery` `vangogh` `vaporwave` `porcelain` `pixel` `lowpoly` `chibi`，背景与人像都是 `sensenova-u1-pro` 出的图
- 另给一项「先出 2–3 个风格的对比图再定」→ 走 `tools/preview_styles.py`（重渲染，不是读缓存）
- 定了只写 `config.json` 的 `style`，引擎、骨架、字号和硬规则一概不动
- **新增/替换风格包时同步更新 `styles/<包>/sample.png`**，否则风格板上那张图会是旧的

两项定了用一条命令落盘（同时同步 config.json 的 title / style / video）：

```bash
python3 tools/preflight.py record --style anime \
    --title "第一行|第二行" --title-source author   # 或 draft
```

**硬规矩**

- 视频不存在就**停**：字幕、取帧、白板证据全依赖它；不猜目录、不拿别的项目顶替、不做“先出个草稿”。唯一例外是用户明确说“本次只做风格实验”，此时 `record --video none` 记一笔。
- IP 人像只认 `styles/<风格>/portrait.png`。没有就问；用户说没有就走无人物版，并在交付时写明“本次无人像”。
- 生图后端：体检发现 env / key 文件 / Codex 配置就报出来请用户点头；**Codex 侧必须模型目录里真的有生图模型才算可用**，只有对话模型时如实说“没有”，再请用户给 API。Codex 侧真可用时，在它的会话里发起生图（按本机 `codex` 实际能力核实调用方式，别写死），拿回图片路径再当背景或 `board.image`。
- key 只写环境变量名或文件路径，**绝不写进 `state.json`、日志、提示词或仓库**。
- 任一必修项没解决 → 停在问完这一步，不往下走。
- 题目只有一条规矩最硬：**谁写的就照谁的原话**，只许断行。风格只换包，不许为了"更好看"改布局。

## 流程

> 全局链路（四种入口 → 七带流程 → 一到三张出口，含返工回路）：
> 图 `references/运行框架图.png`，说明与 14 条线路 `references/运行框架.md`。
> 每个元素（背景/人像/白板/标题/图标/品牌/字体）各自的产线与落盘：`references/元素生产线.md` + `references/元素生产线.png`。

0. 跑 Ask-gate（见上），拿到视频路径、执行模式（脚本/自主）和人像/后端结论
1. 读视频字幕或文稿（ChatCut `read_captions`）→ 提炼白板要点
2. **标题：代理跑 `tools/title_draft.py` 出 3 个 A/B 候选 → 作者定稿 → 锁原文**；只做两行断行，不改写、不加标点
3. 选白板形态（先读 `references/白板形态.md`）：
   **判形态只问一句：把这几项排成五行，观众会不会误以为它们平级？**
   - `diagram`（默认优先）：内容是流向/分叉/收窄/层级/占比/架构闭环 → 走「关系抽取四步」：抽实体 → 抽关系（串/分/收/比/闭环）→ 选形状 → 填 2–4 字标签
     - 已实现：`funnel`（收窄+漏出）、`split`（分叉）、`balance`（天平）、`loopline`（串行主线+验收回环，适合架构拆解/质量闭环）；配 `board.content` 即可
     - `arrows3` / `metro` / `steps` 按配方手绘，先用 `custom` 传图；不合用时按 `references/新形状设计.md` 新造并登记
   - `list`（仅当内容天然是并列/清单）：五行（序号、主词、副题）。主词只能 2 字，副题 ≤ 12 字；**不要默认并列式**
   - `evidence`：内容是真实界面/作品/数据，观众要看到「实物」而不是抽象概括 → 抽帧选块，再用 U1-Pro 重绘成干净内容卡（见下）
   - `image`：已经手动选好一帧，直接传 `board.image` / `board.images`
   四种形态的窗口栏（三个圆点 + 横条标题）**一律由引擎叠加**，图里不画；换画幅时引擎各画一张

   **证据白板（抽帧选块 + U1 重绘内容卡）**

   ```bash
   python3 tools/board_evidence.py --video <视频> --aspect 4x3 --header "<可选眉标>"
   python3 tools/evidence_style.py --input <裁块> --style <风格包> --mode ai --out <成品>   # 风格统一（默认 ai；失败退 local）
   ```

   它做四步：本地预筛（降采样扫全片，按清晰度/亮度/内容度硬过滤，分桶取最清晰帧）→
   **DeepSeek flash（`deepseek-v4.1-flash`，多模态）** 按 `references/提示词骨架.md`（A 段）看候选帧，
   选「最能证明主题的一块」并给归一化裁切框 → 裁出 `evidence_raw_<aspect>.png` →
   **SenseNova `sensenova-u1-pro` 图生图**把裁块重绘成**编辑级内容卡** `evidence_<aspect>.png`：小眉标 + 细分割线 + 超大 hero 标题 + 大字要点（三层硬层级，标题原文逐字，5 个要点不丢）；不带外框和窗口栏（由 `board_chrome` 叠加）。
   - 选块标准：有完整边框/背景的一块界面或卡片（结果面板 / 对比视图 / 作品卡 / 高完成度展示）；避开纯标题页、空白加载、密麻小正文墙、散落装饰大字
   - 裁切：最短边 ≥ 画面 40%，四周留 6%，必须完整包住这块、不切半截字；**不因网址/价格换帧**（清洗交给 U1 重绘）
   - `--no-rebuild` 直接用原始裁块（文字绝对准确时用，可再跑 `tools/evidence_style.py` 只统一画风）；`--frame N --box "x,y,w,h"` 手动指定帧与裁框；`--header` 眉标、`--headline` hero 标题原文
   - 三个画幅各跑一次；`board.images` 映射到各自文件：`{"board":{"type":"evidence","images":{"4x3":"…","3x4":"…","16x9":"…"},"header":"…"}}`
   - `state.json` 的 `evidence_enabled` 默认 true；设为 false 才关闭（脚本模式会拒绝 `--board-type evidence`）
3.5. **复用还是新造（必跑，不许跳）**

   形状库里已经有 `list` / `funnel` / `split` / `balance` / `loopline`，但**先证明这次能用它**，再决定画什么：

   | 问 | 答不上来的后果 |
   | --- | --- |
   | ① 内容关系是不是恰好这一种（串/分/收/比）？ | 把层级画成并列 |
   | ② 几何会不会让人读错（等宽 ≠ 等量）？ | 观众以为三份一样多 |
   | ③ 节点能压到 6 个以内吗？ | 手机上一团 |

   有一个答不上来 → 换形状，别改内容。四个「该换」信号：靠"其他/等等"凑节点、要靠文字解释才看得懂、同层却被读成有先后、比例悬殊但图上等宽。

   **没有合适形状时，按 `references/新形状设计.md` 的五步自己造**：
   S1 把关系写成一句话（主语→动词→宾语 + 方向/数量/是否闭环/有无侧支）→ S2 选几何映射（位置=层级、大小=占比、虚线=断裂）→ S3 最小草图（只画节点/连线/一个重心）→ S4 写进 `diagram.py`（坐标全比例、字号走 `FS`、每个元素走 `p.chip/p.text` 记录包围盒）→ S5 过体检并入册。

   ```bash
   python3 tools/board_check.py <config.json> --verbose   # 三画幅全 PASS 才能交付
   ```

4. 品牌识别（先跑匹配，再决定放不放）：

   ```bash
   python3 tools/match_logos.py --title "<两行标题连读>" --json
   ```

   - 命中 → `board` 之外加 `brand: {"path": "<brand-logos/…>", "name": "…", "text": ""}`；引擎把纯图形 Logo 画在标题上方
   - 标题已含品牌名 → **只放纯图标，旁边不写品牌字**；标题不含 → 可给 `brand.text` 补小字标
   - 没命中 → 不加 `brand`，外层用纯文字品牌词标（**禁止编造图标**）；字幕里的次要品牌不能顶替主产品
   - 品牌 Logo 只认 `brand-logos/` 里的真实文件，不跨视频借用上次的品牌

5. 按视频实际用到的工具，从 `icons/` 挑图标（本机没有的从 app bundle 提取：`sips -s format png -Z 512 <app>/Contents/Resources/icon.icns`）
6. 更新 `config.json`，先体检再开画：

   ```bash
   python3 tools/guard.py config.json          # 只补缺、幂等，写 guard_notes.json
   python3 layout.py config.json               # 会自动再跑一次 guard
   ```

   引擎出三张 PNG + 几何自检（右缘/底缘）。`guard_notes.json` 里每条都写明「补了什么、为什么」，没有补缺就是空。
7. 交付前视觉抽检至少一张（`see_image`），确认标题逐字、品牌/图标齐全、无遮挡、白板底边完整

## config.json 字段

```json
{
  "video": "作品/xxx.mp4",
  "style": "ghibli",
  "title": ["第一行", "第二行"],         // 作者定稿后的断行
  "title_raw": "第一行第二行",           // 可选：定稿原文，guard 校验没被改写
  "title_source": "author",             // author | draft
  "board": {"type": "list", "header": "…", "rows": [["01","主词","副题"], …]},

  // 关系图版：
  "board": {
    "type": "diagram",
    "shape": "funnel",              // funnel | split | arrows3 | metro | balance | steps | custom
    "header": "钱去哪了 · 一张图",   // 窗口栏标题，引擎画
    "content": { …按 shape 填，见 references/白板形态.md… }
  },
  // 证据白板：boards_evidence 产出的裁块
  "board": {"type": "evidence", "header": "实测 · 三栏", "image": "…/evidence_4x3.png"},
  "brand": {"path": "brand-logos/codex-openai.png", "name": "Codex", "text": ""},  // 可选；text 有值才画小字标
  "scene": "sea-island",              // 可选；styles/<style>/scenes/<scene>/bg-*.png
  "icons": ["chatcut.png", "dsh.png"],
  "aspects": ["4x3", "3x4", "16x9"],
  "output_dir": "封面/<视频名>"
}
```

`<视频名>` 会替换成 video 的文件名。

- `board.type=image` 时提供 `board.image`；要分画幅出不同图用 `board.images={"4x3":…,"3x4":…,"16x9":…}`
- `board.type=evidence` 与 image 同渲染；图由 `tools/board_evidence.py` 产出，别手裁
- `board.type=diagram` 时由 `diagram.py` 按三个白板尺寸各画一张，无需给图
- `board.chrome=false` 可关掉窗口栏（仅当图里自带、且确认过三画幅都不裁时用）
- `brand` 可选：有就画在标题上方；没有就纯文字，**不要编图标**
- `scene` 指定场景背景目录；缺 `bg-<aspect>.png` 时引擎会打印 warn 并回退风格包背景
- 引擎加载 config 时会自动跑 `tools/guard.py`：只补缺（aspects/output_dir/品牌/scene/图标），写 `guard_notes.json`，不改已有值

## 布局硬规则（引擎内置，violated 即 FAIL）

- 三种白板都必须有窗口栏：三点（0.024w/0.045w/0.066w）+ 横条高 0.135h + 标题在 0.095w（引擎统一画）
- 标题左上，两行，占画宽 86–90%；**标题高度按剩余空间收缩**，短标题也不会把白板挤出画布
- 白板紧跟标题下方（间距 0.022H），标题过长时按剩余高度收缩；底边不超过 H - 0.035H；宽 80–88%，右缘在画布内 ≥15%
- 品牌锚点在标题上方（可选），纯图形 Logo 高 5% 画高；标题已含品牌名时不重复写字
- 人像默认画高 37.5%、右下、只压白板右端、不越画布；`config.portrait` 可调 `scale`（0.22–0.55）/ `pos`（`br` 右下 · `bl` 左下 · `rm` 右中 · `bc` 底部居中）/ `flip`（水平镜像让人物朝向标题）/ `x_off`（右侧内缩或外压）
- 白板分隔线只画到文字尾部
- 图标贴内容块尾部、垂直居中、纯图标
- 层序：白板 → 人像 → 标题

## 换件指南

| 要换 | 怎么做 |
| --- | --- |
| 题目 | 每条视频必换；`title_draft.py` 出 3 个 A/B 候选 → 作者定稿 → 锁原文 |
| 白板内容 | 每条视频必换；四形态见流程第 3 步；关系图必做「关系抽取四步」+ 第 3.5 步复用判断 |
| 白板真实画面 | 跑 `tools/board_evidence.py`：预筛抽帧 → DeepSeek flash 选块 + 裁切框 → `board.type=evidence` |
| 白板形状 | 已有形状不合适就**新造**（`references/新形状设计.md` 五步），造完过 `board_check.py` 入册 |
| 品牌 Logo | `tools/match_logos.py` 匹配 `brand-logos/`；命中写 `config.brand`，标题已含品牌只放图标 |
| 工具图标 | 按视频实际工具换 `icons` 列表 |
| 人物 IP | 用户提供新照片 → SenseNova 图生图转当前风格 → rembg 抠像 → 存 `styles/<风格>/portrait.png` |
| 背景风格 | 文生图出三画幅 bg → 新建 `styles/<名>/` 目录（bg×3 + font + portrait） |
| 背景场景 | 每片换一个场景：`references/背景场景.md` 选类型 → 按 `references/提示词骨架.md` 的六段式（`tools/prompt_framework.py`）出三画幅 → 存 `styles/<名>/scenes/<scene>/` → `config.scene` 指向它 |
| 风格包 | 换 `config.style` 指向新目录，引擎不动；背景可用 `tools/build_style_packs.py` 程序化生成，也可文生图 |
| 主题色 | 写 `styles/<名>/style.json` 的 `theme`（墨色/白板底/分隔线/窗口三圆点），白板跟风格一起变 |

生图走本机 SenseNova（`/images/edits` 图生图、`/images/generations` 文生图，`size` 宽高须 64 的倍数）；抠像走 `rembg u2net`（venv：`/tmp/segvenv/bin/python`）。

没有生图 key 时：`tools/build_style_packs.py` 可程序化画背景、派生人像，`tools/preview_styles.py` 出多风格对比图。`style.json` 的 `prompt` 段记录该风格的背景/人像描述，换风格或复跑时照抄。

## 白板形态的积累

| 已用过的形态 | 案例 | 沉淀成 |
| --- | --- | --- |
| 列表（流水线） | OPC 内容流水线：选题→脚本→拍摄→成品→复盘 | `board.type=list`（主词 2 字） |
| 关系图（漏斗） | 钱去哪了：入口→模型→卡→芯片→漏到海外 + 两个侧支 | `board.shape=funnel` |
| 关系图（分叉） | 只有画法，未上过片子 | `board.shape=split`，待验证 |
| 证据块（真实画面） | OPC 工作台：多模态选中拍摄流程面板并裁块 | `board.type=evidence` + `board_evidence.py` |

新形态跑通一次后，把画法补进 `diagram.py`，并在上表加一行。**形状库只增不换。**

但「有库」不等于「套库」：每次先走第 3.5 步的三问，答不上来就新造。**复用省时间，新造省误读。**

## 禁令

- 不擅自改写标题
- 标题必须作者定稿；代理草稿不许直接上封面
- 品牌图标只从 `brand-logos/` 取真实文件，不许让模型画近似标识，不许跨视频借用上次的品牌
- 证据块只从当前视频抽，不许拿别的项目的截图顶替；裁块只裁内容，不裁到看不清
- 不给图标加叉号、箭头、循环符号、底卡
- 不做窗口满幅出血（人像只"压"不"越"）
- 分析与出图素材不跨视频混用
- 交付前不目测就宣称完成
- 不许把上一条视频的形状当默认；关系对不上还硬套形状，比画得丑更严重
- 不许把上一条视频的背景场景当默认；`_placeholder/` 下的程序化占位图禁止交付

## 版式（editorial）与风格包

`config.layout = "editorial"` 启用 oil 那套布局，用代码复刻（不是整图生成）：

1. 满幅背景（风格包 `bg-<aspect>.png` 或 `scenes/<场景>/`）
2. 左上：小眉标 + 两行超大标题 + 极淡笔刷下划线
3. 中下：一张轻微倾斜的白卡（眉标 + 细线 + 超大 hero 标题 + 流程/五行）
4. 右下：人像（默认画高 36%–42%，压住卡片右端）

```json
{
  "layout": "editorial",
  "style": "ghibli",
  "title": ["B端产品第一步", "先做自己的一人公司"],
  "board": {"type": "card", "header": "OPC 内容工作流", "hero": "先梳理流程",
            "flow": ["选题", "脚本", "拍摄", "成品"]},
  "portrait": {"scale": 0.36}
}
```

- 卡片内容支持 `flow`（流程箭头）或 `rows`（五行清单）
- 人像左侧自动留安全区，流程文字不会被人像压住
- `style: "random"`：从「bg×3 + portrait + style.json」齐全的包里随机选

### 风格包附录

| 包 | 定位 | 生成方式 |
| --- | --- | --- |
| `ghibli` | 宫崎骏 · 水彩田园 | 原有 10 场景 + `sea-island-v2` |
| `anime` | 日系动画 · 都市黄昏（暮色天空/暖窗灯光/电车楼群） | `build_new_style --name anime` |
| `claymation` | 黏土定格 · plasticine（橡皮泥质感/指纹捏痕） | `build_new_style --name claymation` |
| `futurism` | 未来主义 · 科技发光（暗底 + 冷光，浅色标题） | `build_new_style --name futurism` |
| `guochao` | 红金国潮 · 喜庆华丽 | `build_new_style --name guochao` |
| `vaporwave` | 蒸汽波 · 复古霓虹（粉紫渐变/霓虹网格/古典雕塑） | `build_new_style --name vaporwave` |
| `porcelain` | 青花瓷绘 · 钴蓝白瓷 | `build_new_style --name porcelain` |
| `pixel` | 像素艺术 · 16bit | `build_new_style --name pixel` |
| `lowpoly` | 低多边形 · 几何雕塑 | `build_new_style --name lowpoly` |
| `chibi` | Q版 · 大头小身 | `build_new_style --name chibi` |
| `vangogh` | 梵高 · 厚涂油画 | `tools/build_new_style.py --name vangogh` |
| `gallery` | 明亮画廊 · 杂志浅底（对齐 oil-cover：暖瓷白 + 淡彩雾气，亮色不灰暗） | `tools/build_new_style.py --name gallery` |

`tools/build_new_style.py` 一次建齐：`bg-4x3/3x4/16x9.png`、`portrait.png`（原照片转该画风 + 本地白底抠像）、`font.ttf`、`style.json`、`sample.png`。
新增风格三步：改 `PACKS` 的 prompt → 跑脚本 → `--style` 写包名。

### 用参考照片出场景底图（推荐）

写 prompt 生成"某某场景"容易跑偏；给一张真实风景照做图生图，构图、光影、树形都能守住，只换画风。

```bash
# 单张
python3 tools/ref_style_scenes.py --ref "_公共/素材库/风景参考/01_托斯卡纳柏树环山路.webp" \
    --style ghibli --name 托斯卡纳柏树环山路
# 一个目录里的全部（三画幅）
python3 tools/ref_style_scenes.py --ref-dir "_公共/素材库/风景参考" --style ghibli
```

- 产出 `styles/<风格>/scenes/<name>/bg-{4x3,3x4,16x9}.png`，并登记进 `scenes.json`
- prompt 里写死三件事：保留原照片构图与光线；转成该风格的手绘画风（无照片感/无焦外）；留出标题区与右下落脚地
- 自动去掉人物、车辆、招牌、水印、UI、建筑上的字

已接入的参考景（`_公共/素材库/风景参考/`）：

| name | 参考 | 适合气质 |
| --- | --- | --- |
| 托斯卡纳柏树环山路 | 01 | 远方、路径、开阔 |
| 秋雾山谷 | 02 | 清晨、开始、柔 |
| 高山公路与旅馆 | 03 | 转折、孤绝、险 |
| 秋树隧道 | 04 | 深秋、回望、沉 |
| 柏树笔直公路 | 05 | 直线、执行、目标 |
| 多洛米蒂与木屋 | 06 | 稳、山、家 |

> 左上被树冠压住时（如「秋树隧道」），靠眉标小底片（`board.header` 自动垫半透明圆角片）保证可读；**不要**整幅加纱，会把画面压灰。
> 确需整幅柔化时才用 `config.veil={"color":"#FBF6EA","alpha":70}`。

### 风格怎么选（只有两种：轮转 / 特批）

**默认 = 固定顺序轮转**，不随机、不按标签猜。每出一次封面往前走一格，走完一圈回到起点。

```
顺序：ghibli → anime → claymation → futurism → guochao → gallery
      → vangogh → vaporwave → porcelain → pixel → lowpoly → chibi
起点：chibi（最后一款），之后**倒着往前走**：chibi → lowpoly → pixel → …
```

```json
{ "style": "auto" }
```

- 指针存在 `state/style_rotation.json`；同一条视频重复渲染**不跳格**（沿用上次那款）
- 出片日志会打印：`[style] auto -> chibi（Q版 · 大头小身）`
- 想看下一次轮哪款：`python3 tools/pick_style.py --peek`
- 重置起点：`python3 tools/pick_style.py --reset --start chibi`

**例外 = 特批**：节日/品牌等特殊需求，直接把包名写进 `config.style`（或 `pick_style.py --explicit guochao` 记一笔）。
特批**不推进轮转指针**——手工指定这张不影响后面按顺序继续轮。

**不该出现的做法**：不写 `style` 就让引擎回落 `ghibli`（等于永远第一张）。没想好就写 `"auto"`。

### editorial 白板的四条硬规矩（强制）

1. **必须有图标，且必须相关**：`board.icons` 或自动匹配（`tools/auto_icons.py`）。
   - 平台类内容（小红书/B站/抖音/视频号）用**平台自己的官方图标**（已在 `brand-logos/`：xiaohongshu / bilibili / wechat / tiktok）
   - 匹配不到相关图标 → `layout.py` 直接报错，**绝不拿无关图标凑数**（2026-12-17 修掉的 bug：「小红书防封」挂了剪辑工具图标）
2. **形状跟随内容关系，不许默认环形**（2026-12-17 修掉的 bug：批量出图全变成环）：
   - 单向流水线 → `flow`（横向箭头线）
   - 有反馈/迭代闭环 → `ring`（环形图：分段着色圆环带 + 编号节点 + 标签色条 + 弧箭头 + 中心「N 步」徽标）
   - 收窄/漏出（钱、流量、转化层层变窄）→ `funnel`（漏斗：收窄梯形 + 泄出口）
   - 真并列清单 → `rows`
   - 批量渲染多条视频时，各视频的形态按各自内容分别定，**不许共用一个模板**
3. **白板卡必须由 U1 重绘，不是代码直接画完就交**（2026-12-18 修掉的 bug：editorial 中间那块一直是 PIL 画的，难怪总差一口气）。
   ```bash
   python3 tools/board_u1.py --config <封面config.json> --aspect 3x4
   ```
   流程：代码先画草稿卡（文字 100% 正确）→ U1 用 `prompt_framework.editorial_card_prompt` 重绘成
   编辑级内容卡（画廊纸感 + 微网格 + 淡彩雾气、纯炭黑标题 + 单一 Editorial Marker Wash 高亮、
   手绘笔刷下划线、彩色 chip 步骤 + 手绘箭头）→ 存 `board_u1_<aspect>.png` 并写回 `board.card_image`。
   layout 渲染时优先用这张生成卡（图标由代码叠加，保证正确）；U1 失败/无额度时会退回代码卡，
   **必须如实说明是代码卡不是生图卡**。
4. **人像必须纯轮廓，不许带底色块**（2026-12-19 修掉的 bug：水彩/纸感底图被泛洪漏掉，人像变成一块米白矩形）
   ```bash
   python3 tools/portrait_cutout.py --in styles/<风格>/_portrait_raw.png \
       --out styles/<风格>/portrait.png --tol 34 --report
   ```
   - 种子取四边 + 四角 2%，容差自适应，只留最大前景块，腐蚀 2px + 羽化，边缘去白
   - 验收看 `--report`：`近白 ≤ 2%`、`底行/右列不透明数` 不应是整行整列（否则就是矩形残留）
   - **根因在源图**：生成人像时提示词必须写死「纯白 #FFFFFF 底、硬轮廓、溅射不出体」；带纸纹/水彩溅射的底图再怎么抠都会留白边
   - 需要更锐时再跑 `tools/portrait_polish.py`（锐化/提对比），顺序：先 cutout 再 polish

### 白板丰富度自检

| 检查 | 不合格的表现 |
| --- | --- |
| 有没有 1–2 个**相关**图标 | 没图标，或图标与内容无关 |
| 形状是否跟随内容关系 | 所有视频都是同一种形状 |
| 节点有没有配色与编号 | 全灰、等宽、无层次 |
| 人像边缘是否清晰 | 发虚、白边、像贴纸 |
