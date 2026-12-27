# BrandLoom

**本地品牌视觉生成工作台** · *Brand identity, woven locally.*

输入一个品牌名，BrandLoom 在你的电脑上实时织出一整套可用的品牌视觉：真正可下载的矢量标志、带 WCAG 对比度检查的语义色板、字体建议、应用样机，以及一份能直接交付的 ZIP 品牌手册。

它不是提示词生成器，也不是模板截图工具。标志由确定性种子算法绘制成真实 SVG，全程 **零第三方依赖、零构建步骤、零上传**。

![BrandLoom 工作台首屏](docs/screenshots/studio.png)

> 上图由仓库内的 `tools/capture_screenshot.py` 驱动真实无头 Chrome 从正在运行的 SPA 截取（1440 × 1040）。

---

## 快速开始

**环境要求：** Python 3.10+ 和一个现代浏览器。无需 `pip install`，无需 Node，无需联网。

### Windows

双击 `start.cmd`。脚本会优先使用 `py -3`，否则使用 `python`，在 `127.0.0.1:8765` 启动并自动打开浏览器。

```bat
start.cmd
start.cmd --port 8766
```

### macOS / Linux

```sh
sh start.sh
# 可选：指定端口
sh start.sh --port 8766
```

如果提示权限不足：`chmod +x start.sh && ./start.sh`。

### 直接运行

```sh
python -m brandloom --open
# 或指定端口；不加 --open 时不会自动打开浏览器
python -m brandloom --port 8765
```

然后访问 <http://127.0.0.1:8765/>。终端里按 `Ctrl+C` 停止。默认端口被占用时，指定 `--port 8766` 即可。

服务**只绑定 `127.0.0.1`**，不会监听局域网或公网地址。

---

## 10 秒上手

1. 打开页面会自动载入示例「山岚茶室」，左侧是**品牌简报**，右侧是实时预览，上方已经放好提示。
2. 改品牌名、标语、标志方向、风格预设、色彩情绪或形态种子——每次修改都会自动重新生成。
3. 在预览上方切换 **主标志 / 深色底 / 纯图标 / 透明底**，点「当前 SVG」下载单张；点应用样机右下角的下载按钮可保存对应样机。
4. 点「导出整套 ZIP」一次带走：4 个标志变体、4 张应用样机、CSS/JSON 令牌、Markdown/HTML 品牌手册与 README。
5. 点「换个示例」在 4 个示例品牌间循环；点「重新织一套」或骰子按钮会随机换一个种子，得到真正不同的图形。

鼠标悬停色块后点击可复制 HEX；对比度数字、色值和文件都由同一套数据实时计算，不是写死的示例文案。

---

## 能生成什么

### 1. 四个视觉上不同的标志家族

| 方向 | 生成方式 | 示例 |
| --- | --- | --- |
| **字母 / 印章** `monogram` | 中文名取**第一个汉字**，做成带外框、内描边与记号的印章；英文/拉丁名取单词首字母（单词品牌取首尾字母），放进圆形、圆角方形、六边形、拱形或切角框 | 「山岚茶室」→「山」印；「Morrow Studio」→ MS 字章 |
| **抽象符号** `abstract` | 由种子和风格选择 5 种母题之一：轨道 `orbit`、花瓣 `bloom`、切面宝石 `prism`、流动波纹 `current`、层叠拱形 `strata`，再随机化参数 | 同一品牌换种子会换母题或几何细节 |
| **徽章 / 纹章** `emblem` | 圆章、盾徽或拱形徽记；把品牌名沿圆弧或横排放入徽章，搭配 7 种小符号之一、星形装饰、`EST. 2026` 与自动适配的标语 | 适合咖啡、精酿、户外、工作室 |
| **字标组合** `wordmark` | 纯字形构成：大小写模式、单行/双行、对齐方式、字重、字距、强调色，以及下划线、圆弧、括号、色块、线框等 9 种配件；不依赖独立图形 | 极简、编辑、几何品牌皆可 |

所有方向都支持 4 种风格预设（克制 / 几何 / 编辑 / 有机），并随种子改变具体形态、字号与配饰。拉丁名字与中文名字都使用同一套安全文本管线。

### 2. 完整的品牌套件

- **3 个构图变体 + 1 个透明底变体**：主标志（1200×720，纸色底）、深色底（1200×720，反白重绘）、纯图标（720×720）、透明底（1200×720，适合浅色背景；内部镂空保留纸色）。
- **语义色板**：4 种色彩情绪（余烬 / 潮汐 / 苔原 / 鸢尾）× 3 组人工校色变体，由种子选中一组。5 个色值角色：主色、强调色、支撑色、墨色、纸色；输出 14 个语义令牌（`onPrimary`、`muted`、`line` 等）。
- **真实 WCAG 检查**：对 6 组实际使用的前景/背景组合重新计算对比度、四舍五入到两位、给出 AAA / AA / AA Large / Fail，并随 ZIP 导出完整数据。12 组色板在 6 组使用场景下均达到常规文字 AA。强调色定位为色块/图形用色，采用建议中会如实给出它在纸色上的实际比值。
- **字体建议**：每种风格有 Display / Body 两套系统字体栈、字重区间、用途与配对说明，并写入 CSS 变量。
- **4 张真实应用样机**（全部为可继续编辑的 SVG）：
  - 社交头像（720×720）
  - 社交媒体分享卡片（1200×630）
  - 正反双面名片展示样机（1400×860；不编造头像、联系方式）
  - 品牌海报（900×1200）
- **可交付 ZIP**：见下方文件清单。

### 3. 一键示例

内置 4 个示例品牌，覆盖四种标志方向：

| 示例 | 方向 | 风格 / 情绪 |
| --- | --- | --- |
| 山岚茶室 | 字母 / 印章 | 编辑 / 苔原 |
| Morrow Studio | 抽象符号 | 几何 / 余烬 |
| Northbound Coffee | 徽章 / 纹章 | 有机 / 潮汐 |
| Lumen Labs | 字标组合 | 克制 / 鸢尾 |

**「重新织一套」会更换种子；换示例会重置整套简报。** 同一组 `(name, family, style, mood, seed)` 在任何机器上都会得到同一套标记结构（字体渲染取决于本机已安装字体）。

---

## 导出 ZIP 内容

每次「导出整套 ZIP」都会返回 13 个真实文件：

```text
logos/logo-primary.svg            主标志，纸色背景
logos/logo-reverse.svg            深色底反白变体
logos/logo-icon.svg               1:1 应用图标
logos/logo-transparent.svg       透明底组合（浅色背景用）
mockups/social-avatar.svg         社交头像样机
mockups/social-card.svg           1200×630 分享卡片
mockups/business-card.svg         正反双面名片样机
mockups/poster.svg                900×1200 品牌海报
tokens/brand-tokens.css           语义 CSS 自定义属性与字体栈
tokens/brand-tokens.json          色板、对比度、字体、文件清单数据
brand-guide.html                  自包含、可离线打开与打印的品牌手册（内嵌 SVG）
brand-guide.md                    Markdown 版品牌手册（相对路径引用图片）
README.txt                        压缩包说明与交接提醒
```

- ZIP 使用固定条目时间戳，**同一简报重复导出的字节一致**。
- HTML 品牌手册不引用任何外部脚本、样式或图片；SVG 通过 `data:` URI 内嵌。
- SVG 的 `<title>` / `<desc>` 包含无障碍描述，原始 SVG 可被浏览器、Figma、Illustrator、Inkscape 等继续编辑或转曲。
- 导出文件名来自 ASCII slug；纯中文/符号名会回退为 `brandloom-brand-<hash>.zip`。

---

## 确定性、输入与安全

- **确定性种子**：SHA-256 从 `BrandLoom 版本 | 流标签 | name / family / style / mood / seed` 派生两个随机流（色板变体与图形设计）。标语不参与图形随机流，因此只改标语不会换掉标志结构。
- **空种子**：由名称、方向、风格、情绪确定性派生一个 5 位种子，并在响应中返回。
- **输入清洗**：NFC 规范化；移除控制字符与 bidi/零宽格式字符；折叠空白并去首尾空格。品牌名 40 字符、标语 80 字符、种子 32 字符；超长直接拒绝，不会静默截断。
- **XML / HTML 边界转义**：所有用户文本（名称、标语、种子）在进入 SVG、HTML 品牌手册和 Markdown 前分别做 XML/HTML 转义或 Markdown 转义。服务端不返回原始 HTML；SPA 全部使用 `textContent` / `createElement` 构建界面，不使用 `innerHTML`、`eval` 或内联脚本。
- **本地服务器**：`ThreadingHTTPServer` 仅绑定 `127.0.0.1`；POST 请求限制 64 KiB，要求 `Content-Type: application/json`；静态文件只能从 `web/` 目录读取，并拒绝 `..`、反斜杠与越界路径。
- **安全响应头**：严格 CSP（`default-src 'self'`；图片允许 `data:`/`blob:`；禁止对象、frame 嵌入与外部表单）、`X-Content-Type-Options: nosniff`、`Referrer-Policy: no-referrer`、`X-Frame-Options: DENY`、`Cache-Control: no-store`（API 与 ZIP）。
- **零遥测**：没有 CDN、外部字体、分析脚本或网络调用；页面由本地静态文件与本地 API 组成。

> 安全转义的回归用例覆盖 `<script>`、`<img onerror>`、`&`、引号、`]]>` 等名称与标语，以及在种子中注入标签的情况。所有 SVG 都由 `xml.etree.ElementTree` 实际解析验证。

---

## 项目结构

```text
brandloom/
├── brandloom/
│   ├── __init__.py          公开导出
│   ├── __main__.py          CLI：--port / --open / --quiet / --version
│   ├── presets.py           家族、风格、情绪、示例、元数据
│   ├── palette.py           WCAG 计算、12 组校色、语义令牌、CSS 生成
│   ├── engine.py            确定性 RNG、四个 SVG 家族、4 张样机、整体编排
│   ├── exporter.py          可复现 ZIP、CSS/JSON 令牌、Markdown/HTML 手册
│   └── server.py            本地 HTTP 服务、静态资源、4 个 API
├── web/
│   ├── index.html           中文 SPA 结构 + 内联 SVG 图标精灵
│   ├── styles.css          深色编辑风视觉系统、响应式、减少动效支持
│   ├── app.js              原生 JS：状态、实时生成、变体切换、下载、剪贴板
│   └── favicon.svg
├── tests/
│   ├── test_engine.py       真实 SVG / 确定性 / 变体 / 家族 / 输入安全
│   ├── test_palette.py      对比度公式、12 组色板、语义配对
│   ├── test_export.py       ZIP 文件清单、令牌、手册、注入回归
│   ├── test_server.py       真实本地 HTTP 服务与 API 边界
│   └── js_smoke.mjs         Node 静态检查 SPA 语法、ID、sink 与外部资源
├── tools/
│   └── capture_screenshot.py  可选：无头 Chrome 真实截图，自动清理临时 profile
├── docs/screenshots/studio.png
├── start.cmd / start.sh
├── LICENSE (MIT) · README.md · .gitignore
```

### 请求流

```text
浏览器 SPA (web/)
   │  POST /api/generate  {name, tagline, family, style, mood, seed}
   ▼
brandloom/server.py  ──►  engine.normalize_config
                              │
                              ├─ palette.build_palette（色板变体 + WCAG checks）
                              ├─ family maker（seed RNG → 设计参数）
                              ├─ 4 × logo SVG + 4 × mockup SVG
                              └─ JSON 响应（即时预览 + 下载数据）
   │  POST /api/export
   ▼
exporter.build_zip  ──►  logos/ + mockups/ + tokens/ + 两份 brand guide + README.txt
```

### API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/health` | `{ok, name, version, localOnly, limits}` |
| `GET` | `/api/meta` | 家族、风格、情绪、变体、示例、限制；SPA 的选项来源 |
| `POST` | `/api/generate` | 校验简报并生成完整 Brand Kit JSON（4 SVG 标志 + 4 SVG 样机 + 色板 + 字体） |
| `POST` | `/api/export` | 生成并返回 `application/zip` 附件，含 13 个文件 |
| `GET` | `/`、`/app.js`、`/styles.css`、`/favicon.svg` | 本地 SPA 静态资源 |

示例：

```sh
curl -s http://127.0.0.1:8765/api/health

curl -s -X POST http://127.0.0.1:8765/api/generate \
  -H "Content-Type: application/json" \
  -d '{"name":"山岚茶室","tagline":"把山野，泡进日常。","family":"monogram","style":"editorial","mood":"moss","seed":"28417"}'

curl -s -X POST http://127.0.0.1:8765/api/export \
  -H "Content-Type: application/json" \
  -d '{"name":"Morrow Studio","family":"abstract","style":"geometric","mood":"ember","seed":"73192"}' \
  -o brandloom-morrow-studio.zip
```

错误统一为 `{"error": {"code": "...", "message": "中文说明"}}`：校验失败 400、未知接口/资源 404、错误方法 405、缺少/错误 Content-Type 415、过大请求 413。

---

## 测试

在仓库根目录执行（无需安装任何测试依赖）：

```sh
python -m unittest discover -s tests -v
```

**本机实测（Python 3.12.14）：**

```text
Ran 44 tests in 1.104s
OK
```

覆盖点：

- `test_engine.py`（16 项）：四种家族 × 四种风格全部生成有效 SVG；示例与自定义简报的 SVG 均可被 XML 解析；同输入完全确定；改种子改变四个变体与样机；四个变体尺寸/唯一性/背景正确；中文取首字、拉丁首字母；5 个恶意名称 × 4 个家族的转义矩阵；控制字符与空白清洗；所有校验分支；空标语回退；JSON 可序列化；样机并非标志复制。
- `test_palette.py`（9 项）：已知 WCAG 数值、等级边界、12 组色板的每个检查重新计算、所有语义文字对达到 4.5:1、advisory 比值真实、变体回绕、`ensure_contrast` / `best_on`、颜色混合、CSS 令牌。
- `test_export.py`（8 项）：13 个文件与名称、ZIP 可复现、令牌 JSON/CSS 一致、HTML 手册自包含并内嵌 SVG、Markdown 相对链接存在、README 内容、恶意名称/种子不成为标记、ZIP 条目安全 ASCII。
- `test_server.py`（11 项）：真实 `ThreadingHTTPServer` 临时端口；健康与元数据、静态资源与 CSP/安全头、HEAD、路径穿越、生成与确定性、空种子派生、400 校验、畸形/不支持请求、413、ZIP 附件、导出校验、404/405。

可选的 SPA 静态烟雾测试（需要 Node.js；不需要浏览器）：

```sh
node tests/js_smoke.mjs
```

**本机实测（Node 24.22.3）：**

```text
JS smoke passed: syntax valid; 52 element ids referenced and present; 13 sprite symbols; no raw HTML sinks or external assets; 59 assertions.
```

它会检查 `app.js` 可解析、所有 `$("...")` 引用的元素 ID 在 HTML 中存在且不重复、静态图标引用可解析、页面没有 `innerHTML` / `eval` / 外部资源引用、CSS 括号配对、响应式与 `prefers-reduced-motion` 规则存在。

### 真实截图（可选，需要 Chrome/Chromium）

```sh
python tools/capture_screenshot.py
python tools/capture_screenshot.py --width 1440 --height 3400 --out docs/screenshots/studio-full.png
```

截图工具会在临时端口启动本服务，用独立临时 profile 启动无头 Chrome，等待渲染后保存 PNG，并在结束时删除临时 profile；它不参与应用运行或单元测试。已提交的截图是真实浏览器渲染结果。

---

## 设计取舍

- **产品名与方向**：BrandLoom 把「织」作为核心隐喻——种子是线，四种家族与风格是织法。视觉采用深色编辑工作室风格、暖橙主强调色和宋体标题，与常见 AI 工具的白底紫渐变区分开。
- **先给结果，再解释**：首屏直接呈现示例、主 CTA 与实时工作台入口；打开后默认载入完整示例，不需要先读文档或配置 API Key。
- **所有输出都是文件**：预览里的 `<img>` 就是导出 SVG 的 data URL 渲染结果；不存在「预览一张图、导出占位符」的双轨实现。单张 SVG、样机、ZIP 都来自同一个 `generate_brand` 结果。
- **可复现而非神秘**：种子、家族、风格、情绪与色板变体编号都写入响应和手册；同一份输入无论刷新多少次都一样，`重新织一套` 明确通过更换种子产生新形态。
- **安全默认值**：仅本机回环地址、默认无 CORS、静态目录最小权限、安全头、严格输入上限与 XML 转义。

---

## 诚实的限制

1. **标志里的文字不是轮廓路径**。SVG 中的品牌名、标语与中文印章字使用本机系统字体栈（例如宋体、楷体、Georgia、Helvetica Neue 等），因此不同操作系统上的具体字形和宽度会变化。用于印刷、商标申报或跨设备交付前，请在 Figma/Illustrator/Inkscape 里把文字转为轮廓，并核对字体授权。本工具不附带或分发字体文件。
2. **不是设计软件的替代品**。它是高完成度的生成起点：不能上传现有 Logo、不能上传图片/插图、不能自由输入任意色值、不能手动拖拽节点。色板来自 4 种情绪 × 3 组校色（种子决定哪组），而不是无级调色。要精修仍需矢量编辑器。
3. **输出是 SVG 与网页/文本，没有 PNG/JPG/PDF**。头像、名片与其他样机只输出 SVG；适合屏幕、印前转曲或继续编辑，但未做 CMYK、出血、裁切标记等印刷预处理。名片样机不包含真实头像或联系方式，避免生成误导信息。
4. **透明底变体的范围**。`logo-transparent.svg` 去掉了外部画布背景，但抽象图形内部的负形（如宝石孔洞、轨道圆心）仍以纸色填充；它面向浅色背景，深色/图片底请用反白变体或自行重排。主标志、深色底、图标的背景已烘焙在 SVG 内。
5. **WCAG 检查的边界**。对比度只针对手册/JSON 列出的 6 组前景/背景组合，按 WCAG 2.x 相对亮度公式计算。强调色被定位为色块/图形用色，不承诺作为纸色上的正文颜色（advisory 会给出真实比值）。这不构成完整无障碍认证；实际产品的字号、字重、位置与图片叠加仍需另行评估。
6. **不是商标或法律意见**。生成结果不进行商标近似检索、显著性评估或版权检查。品牌名、标语与最终标志的使用风险由使用者自行确认。
7. **本地单用户工具，无持久化**。没有账号、云端历史、协作或导出记录；刷新页面会回到第一个示例，多标签页之间也不共享状态。服务仅绑定 `127.0.0.1`，无法作为多人远程服务使用。
8. **渲染依赖浏览器与字体**。截图和样机视觉在 Chrome 中验证过；其他浏览器/系统可能因系统字体回退出现轻微字距或字形差异。确定性针对 SVG 文本与标记字节，而不是跨机器的像素级一致。
9. **JS 烟雾测试是静态检查，不是端到端自动化**。仓库没有 Playwright/Puppeteer 等浏览器自动化依赖（保持零第三方依赖）；交互通过真实无头 Chrome 截图人工核验，并用静态测试守护 ID 与安全边界。

---

## 协议

[MIT](LICENSE) © 2026 BrandLoom contributors.

本项目为零第三方依赖的原创实现；仅使用 Python 标准库、浏览器原生能力与本机字体。可自由用于个人与商业品牌项目。


---

<!-- series-index -->
## 同系列：7 个方向，7 个独立仓库

这是「AI 工具 · 7 个方向」系列之一。每个方向拆成独立项目，可以单独下载、运行、反馈：

- **创作 · BrandLoom**（本仓库）— 本地品牌视觉生成工作台
- [营销 · RankLens](https://github.com/weidec/ranklens) — 本地 SEO / GEO 内容审计
- [广告 · AdLoom](https://github.com/weidec/adloom) — 付费投放预算与实验作战室
- [短视频 · ClipWright](https://github.com/weidec/clipwright) — 本地 9:16 短视频剪辑台
- [Agent 智能体 · AgentLoom](https://github.com/weidec/agentloom) — 通用本地 Agent Harness
- [游戏 · LowPoly Lab](https://github.com/weidec/lowpoly-lab) — 游戏低模 3D 资产生成器
- [3D · MeshMint](https://github.com/weidec/meshmint) — 文本 / 图片 → 真实 3D 模型

每个仓库都有自己的 README、测试、许可证与可下载产物；没有把 21 个小工具揉进一个平台。
