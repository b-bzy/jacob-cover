# jacob-cover

给口播视频生成三画幅封面：**4:3（B 站）· 3:4（小红书/抖音）· 16:9（视频号/快手/YouTube）**。

版式由代码拼装（PIL），AI 只负责背景、人像和"从视频里选一块画面"——标题和文字 100% 逐字可控。

![Jacob Cover 十二款风格实测，同一标题和白板在十二个风格包中的效果](references/cover-styles-12.png)

## 它做什么

一条视频 → 三张封面，骨架固定、内容换件：

- **标题**：代理先出 3 个 A/B 候选，作者定稿后锁定原文；只断行不改写
- **白板**：`evidence` 抽帧证据卡（DeepSeek 多模态选最佳一块 → U1-Pro 重绘成内容卡）/ `diagram` 关系图（漏斗、分叉、天平、流水线回环…）/ `list` 清单 / `image` 截图
- **品牌 Logo**：`brand-logos/` 28 个产品图标，命中主产品就画在标题上方（纯图标）
- **工具图标**：贴白板内容块尾部，3D 挤出效果
- **人像**：风格包内置 `portrait.png`，画高 37.5%，右下角
- **风格包**涵盖日系动画、黏土、国潮、像素等 12 款。首图按轮转顺序从左到右排列。
- **背景**包含每款的原配背景和 17 套可共用的风景。下方有三画幅背景的横版预览。

## 十二款风格

同一条周复盘视频，固定标题和白板，比较 12 套人像、背景与配色。点击单张封面可以查看原图。

<table>
<tr>
<td align="center" width="25%"><img src="styles/ghibli/sample.png" width="210"><br><sub><b>ghibli</b> · 宫崎骏 · 水彩田园<br>暖斜阳 / 大片天空 / 草坡团树</sub></td>
<td align="center" width="25%"><img src="styles/anime/sample.png" width="210"><br><sub><b>anime</b> · 日系动画 · 都市黄昏<br>清晰线条 / 暮色天空 / 暖窗灯光</sub></td>
<td align="center" width="25%"><img src="styles/claymation/sample.png" width="210"><br><sub><b>claymation</b> · 黏土定格 · plasticine<br>橡皮泥质感 / 指纹捏痕 / 柔棚光</sub></td>
<td align="center" width="25%"><img src="styles/futurism/sample.png" width="210"><br><sub><b>futurism</b> · 未来主义 · 科技发光<br>冷蓝金属 / 发光界面 / 暗底浅字</sub></td>
</tr>
<tr>
<td align="center" width="25%"><img src="styles/guochao/sample.png" width="210"><br><sub><b>guochao</b> · 红金国潮 · 喜庆华丽<br>中国红 + 鎏金 + 灯笼云纹</sub></td>
<td align="center" width="25%"><img src="styles/gallery/sample.png" width="210"><br><sub><b>gallery</b> · 明亮画廊 · 杂志浅底<br>暖瓷白 / 淡彩雾气 / 通透明亮</sub></td>
<td align="center" width="25%"><img src="styles/vangogh/sample.png" width="210"><br><sub><b>vangogh</b> · 梵高 · 厚涂油画<br>漩涡笔触 / 浓烈饱和 / 星夜感</sub></td>
<td align="center" width="25%"><img src="styles/vaporwave/sample.png" width="210"><br><sub><b>vaporwave</b> · 蒸汽波 · 复古霓虹<br>粉紫渐变 / 霓虹网格 / 复古雕塑</sub></td>
</tr>
<tr>
<td align="center" width="25%"><img src="styles/porcelain/sample.png" width="210"><br><sub><b>porcelain</b> · 青花瓷绘 · 钴蓝白瓷<br>钴蓝线描 / 白瓷底 / 连续边饰</sub></td>
<td align="center" width="25%"><img src="styles/pixel/sample.png" width="210"><br><sub><b>pixel</b> · 像素艺术 · 16bit<br>方块像素 / 有限色盘 / 抖动明暗</sub></td>
<td align="center" width="25%"><img src="styles/lowpoly/sample.png" width="210"><br><sub><b>lowpoly</b> · 低多边形 · 几何雕塑<br>三角切面 / 平面着色 / 硬边折线</sub></td>
<td align="center" width="25%"><img src="styles/chibi/sample.png" width="210"><br><sub><b>chibi</b> · Q版 · 大头小身<br>圆润比例 / 夸张表情 / 强 IP 感</sub></td>
</tr>
</table>

## 12 款风格 × 18 种背景选择

每款可以保留原配背景，也可以搭配海岛、花田、雨町、雪丘等 17 套风景。下图左上角是宫崎骏风格的原配背景，其余 17 格是共享风景。每套都备有横版、竖版和宽屏版。

![原配背景示例与十七套共享风景的宽屏预览](references/cover-scenes-18.jpg)

本地实测覆盖 **216 组搭配、648 张封面**。同一组的三个画幅共用一个场景。这里按人像、主题与背景的搭配计数，白板内容的变化另计。

## 风格选用参考

| 包 | 定位 | 一句话气质 | 适合 |
| --- | --- | --- | --- |
| `ghibli` | 宫崎骏 · 水彩田园 | 暖斜阳 / 大片天空 / 草坡团树 | 最稳、最不容易出错 |
| `anime` | 日系动画 · 都市黄昏 | 清晰线条 / 暮色天空 / 暖窗灯光 | 成长 / 生活 / 叙事 |
| `claymation` | 黏土定格 · plasticine | 橡皮泥质感 / 指纹捏痕 / 柔棚光 | 手作 / 故事 / 亲子 |
| `futurism` | 未来主义 · 科技发光 | 冷蓝金属 / 发光界面 / 暗底浅字 | AI / 工具 / 前沿 |
| `guochao` | 红金国潮 · 喜庆华丽 | 中国红 + 鎏金 + 灯笼云纹 | 节日 / 品牌 / 国潮 |
| `gallery` | 明亮画廊 · 杂志浅底 | 暖瓷白 / 淡彩雾气 / 通透明亮 | 评测 / 方法 / 产品 |
| `vangogh` | 梵高 · 厚涂油画 | 漩涡笔触 / 浓烈饱和 / 星夜感 | 情绪 / 观念 / 故事 |
| `vaporwave` | 蒸汽波 · 复古霓虹 | 粉紫渐变 / 霓虹网格 / 复古雕塑 | 怀旧 / 审美 / 音乐 |
| `porcelain` | 青花瓷绘 · 钴蓝白瓷 | 钴蓝线描 / 白瓷底 / 连续边饰 | 文化 / 品质 / 传统 |
| `pixel` | 像素艺术 · 16bit | 方块像素 / 有限色盘 / 抖动明暗 | 游戏 / 技术 / 趣味 |
| `lowpoly` | 低多边形 · 几何雕塑 | 三角切面 / 平面着色 / 硬边折线 | 科技 / 产品 / 设计 |
| `chibi` | Q版 · 大头小身 | 圆润比例 / 夸张表情 / 强 IP 感 | 轻松 / 日常 / IP |

想看全部并排对比：

```bash
python3 tools/style_board.py --out /tmp/style-board.png --cols 4 --cell 620
```

### 风格怎么出（轮转，不随机）

默认 `"style": "auto"`：按固定顺序轮转，每出一次往前走一格，走完一圈回到起点，从**最后一款**开始倒着走：

```
chibi → lowpoly → pixel → porcelain → vaporwave → vangogh
→ gallery → guochao → futurism → claymation → anime → ghibli → chibi …
```

节日/品牌等特殊需求直接写包名特批（`"style": "guochao"`），**不推进指针**，后面照旧轮。

```bash
python3 tools/pick_style.py --peek                     # 下一次轮哪款
python3 tools/pick_style.py --reset --start chibi     # 重置起点
python3 tools/pick_style.py --explicit guochao        # 记一次特批
```

## 安装

```bash
npx skills add b-bzy/jacob-cover
```

或手动放进宿主技能目录（Claude Code: `~/.claude/skills/`，Codex: `~/.codex/skills/`）。

## 两种执行模式

| | 脚本模式（默认） | Agent 自主模式 |
| --- | --- | --- |
| 怎么跑 | `tools/script_mode.py` | 代理按 `references/agent-native-flow.md` 自己跑 |
| 分析 | DeepSeek V4.1 Flash（SenseNova chat） | 代理自身多模态 |
| 背景 | SenseNova U1-Pro 缺哪张补哪张 | 宿主生图工具按 `references/背景场景.md` 出图 |
| 依赖 | Python + Pillow + SenseNova key | 仅代理自身能力 |
| 适合 | 批量、可复现 | 零 key、临时一条 |

模式记在 `state.json`，设一次以后不问；随时可改。两种模式的标题定稿、硬规则、四形态、体检标准完全一致。

```bash
# 脚本模式（推荐）
python3 tools/script_mode.py --video "…/02_视频文件/x.mp4" \
    --subtitle "…/01_稿件/V1.md" --title "第一行|第二行"

# 换默认模式
python3 tools/preflight.py record --mode agent-native
```

不给 `--title` 时只打印 3 个候选并退出（码 3），等作者定稿。

## 依赖

- Python 3.9+、Pillow、numpy；`ffmpeg`（抽帧）
- 多模态选块/起草标题：`deepseek-v4.1-flash`（SenseNova chat）
- 生图（背景/人像/场景）：`sensenova-u1-pro`（SenseNova images）
- Key 走 `SENSITIME_API_KEY`（或 `~/.dsh/.credentials.yaml`）
- 抠像走 `rembg`（可选，仅换人像时需要）

> **别把生图模型当聊天模型用**：`sensenova-u1-pro` / `u1.5-lite` / `u1.6-lite` 是 `mode=image` 的图像模型，只能走 `/images/generations`、`/images/edits`；在模型选择器或 `--analysis-model` 里选它们，`chat/completions` 会直接 400「模型未找到」。对话/多模态用 `deepseek-v4.1-flash`（或 `sensenova-6.8-flash`）。`tools/sn_api.py` 已内置 `ensure_chat_model()` / `ensure_image_model()` 守卫，选错立即报错。

**日常出封面不需要生图 API**——引擎只做本地拼装；只有新增风格包、换场景、换人像、跑证据白板时才调模型。

## 快速开始

```bash
cp config.example.json config.json
# 编辑 config.json：title 两行、board 内容、style、scene、icons、output_dir
python3 tools/guard.py config.json     # 只补缺、幂等，记 guard_notes.json
python3 layout.py config.json
```

产物：`output_dir/正式封面_4x3.png`、`正式封面_3x4.png`、`正式封面_16x9.png`。

三个可直接跑的辅助命令：

```bash
python3 tools/title_draft.py --text 01_稿件/口播稿.md          # 3 个 A/B 标题候选
python3 tools/match_logos.py --title "Codex 能干什么"           # 品牌 Logo 匹配
# 证据白板：python3 tools/board_evidence.py --video <视频> --aspect 4x3
```

完整流程（Ask-gate、标题定稿、白板判形态、关系图新造、证据选块、视觉抽检）见 [SKILL.md](SKILL.md)。

## 目录

| 路径 | 作用 |
| --- | --- |
| `SKILL.md` | 技能主说明：Ask-gate、流程、硬规则、换件指南 |
| `layout.py` | 版式引擎：读 config 出三画幅 + 几何自检；`layout: "editorial"` 走 oil 式布局 |
| `layout_editorial.py` | editorial 版式：眉标 + 大标题 + 倾斜白卡 + 人像，流程自动避让人像 |
| `tools/build_new_style.py` | 一键建新风格包（bg×3 + 人像 + 字体 + style.json + sample） |
| `tools/ref_style_scenes.py` | 用真实风景照做图生图，渲染成风格包画风的三画幅场景底图 |
| `tools/auto_icons.py` | 按标题/主题自动挑 1–2 个图标，白板必须有图标 |
| `tools/portrait_cutout.py` | 人像纯轮廓抠像：自适应容差泛洪 + 去碎块 + 边缘去白（去白底/米底色块） |
| `tools/portrait_polish.py` | 人像打磨：锐化 + 提对比（抠像之后再跑） |
| `diagram.py` | 关系图绘制（funnel / split） |
| `brand-logos/` | 品牌 Logo（迁移自 oil-cover，商标归各自公司） |
| `styles/<包>/` | 风格包：三画幅背景、人像、字体、`style.json` 主题色 |
| `styles/<包>/scenes/<场景>/` | 每片一景的背景（三画幅） |
| `icons/` | 工具图标（透明 PNG，3D 挤出让白板尾部）；也可直接引用 `brand-logos/` 里的产品 Logo |
| `references/` | 白板形态、证据白板、提示词骨架（抽帧/背景/配图）、品牌资产、背景场景 prompt、十类场景参考图、新形状设计方法 |
| `tools/` | 脚本模式（`script_mode.py`）、启动体检、config 体检、标题候选、Logo 匹配、证据抽帧选块 + 风格统一（`evidence_style.py`）、白板几何体检、风格板、多风格预览、风格包与场景构建 |

## 硬规则（引擎内置）

- 标题左上两行，占画宽 86–90%；标题高度按剩余空间收缩，短标题也不把白板挤出画布
- 白板紧跟标题下方（间距 0.022H），标题过长按剩余高度收缩，底边不超过 H-0.035H；宽 80–88%，右缘留 ≥15%；证据块高度按画面比例自适应（34%–46% 画高）
- 人像默认画高 37.5%、右下；`config.portrait` 可调大小（scale）、位置（pos: br/bl/rm/bc）、朝向（flip）与右侧偏移（x_off）
- 白板分隔线只画到文字尾部；图标贴内容块尾部、垂直居中
- 层序：白板 → 人像 → 标题

## 与 oil-cover 的关系

版式引擎、风格包、人像合成是本项目自己的；`brand-logos/` 的图标资产与「抽帧预筛 + 多模态选块」的思路迁移自
[oil-cover](https://github.com/oil-oil/oil-cover)（MIT）。两套 skill 的产物哲学相反：oil-cover 让模型一次性生成整图，
jacob-cover 用代码拼版、只把 AI 用在背景/人像/选块上——标题和文字永远逐字可控。

## 许可

- 代码：MIT（见 [LICENSE](LICENSE)）
- 字体：霞鹜文楷 LXGW WenKai，SIL Open Font License 1.1（见 [LICENSES/LXGW-Wenkai-OFL.txt](LICENSES/LXGW-Wenkai-OFL.txt)）
- 图标与商标归属见 [NOTICE](NOTICE)；`brand-logos/` 的商标不在 MIT 范围内
- 风格包的 prompt 只描述画风，不含任何电影画面素材
