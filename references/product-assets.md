# 品牌 Logo 资产

`brand-logos/` 里是 28 个 AI 产品的透明 PNG，迁移自 oil-cover，用来给封面做**品牌识别锚点**。
这些图是各自公司的商标，只作封面参考资产，不在本仓库 MIT 授权范围内（见 `NOTICE`）。

## 使用顺序

1. 跑匹配：

   ```bash
   python3 tools/match_logos.py --title "<两行标题连读>" --json
   ```

2. 命中 → 写进 config：

   ```json
   "brand": {"path": "brand-logos/codex-openai.png", "name": "Codex", "text": ""}
   ```

   - 标题里已经有品牌名 → `text` 留空，**只放纯图形 Logo**，旁边不重复写品牌字
   - 标题里没有品牌名 → 可给 `text: "Codex"`，Logo 右侧补小字标
3. 没命中 → 不加 `brand`，外层用纯文字品牌词标，**不要编图标、不要画近似标识**。

## 边界

- Logo 只从 `brand-logos/` 取真实文件；生图模型不参与画 Logo（这个 skill 的 Logo 是本地合成的）。
- 字幕/口播里顺带提到的次要产品，不能顶替主产品。
- 不把平台（B站/抖音/小红书）画成外层图标胶囊。
- 不跨视频借用上次的品牌；每条片子重新匹配。
- 主产品有 Logo 但清单里没有：先找官方透明 PNG，归档到 `brand-logos/`，再把规则补进 `match_logos.py` 与本文。

## 清单

| 产品 | 文件 | 典型题材 |
| --- | --- | --- |
| OpenAI / ChatGPT | `openai.png` | OpenAI 生态 |
| Codex | `codex-openai.png` | Codex、代码工作流 |
| Claude Code | `claude-code.png` | CLI、Agent 编程 |
| Claude | `claude.png` | Claude 模型 |
| Anthropic | `anthropic.png` | Anthropic 生态 |
| Cursor | `cursor.png` | AI IDE |
| Gemini | `gemini.png` | Gemini、模型对比 |
| Nano Banana | `nano-banana.png` | 多模态生图、拆层 |
| Grok | `grok.png` | Grok、模型对比 |
| DeepSeek | `deepseek.png` | DeepSeek 模型 |
| Kimi | `kimi.png` | Kimi、Moonshot |
| LongCat | `longcat.png` | 美团模型 |
| MiniMax | `minimax.png` | MiniMax 实测 |
| Qwen | `qwen.png` | 通义千问 |
| Qoder | `qoder.png` | Qoder |
| GitHub Copilot | `github-copilot.png` | Copilot |
| GitHub | `github.png` | 仓库、PR、Actions |
| Vercel | `vercel.png` | 部署 |
| Z.ai GLM | `z-ai-glm.png` | GLM、智谱 |
| Zion | `zion.png` | 函子 Zion |
| Hypit | `hypit.png` | Hypit 视频 |
| NotchNotes | `notchnotes.png` | 产品演示 |
| 飞书 | `feishu.png` | 飞书 CLI / 多维表格 |
| X | `x.png` | X 平台 |
| Oil UI | `oil-ui.png` | Oil UI、前端设计 |
| Oil Studio | `oil-studio.png` | Oil Studio 录屏剪辑 |
| Ego Lite | `ego-lite.png` | Ego Lite 浏览器 |
| Selector | `selector.png` | 元素选择器 |

来源：Lobe Icons（MIT 图标集）、Simple Icons CDN、官方品牌页；商标归属见 `NOTICE`。
