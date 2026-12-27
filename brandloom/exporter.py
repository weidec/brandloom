"""Build the downloadable, self-contained BrandLoom ZIP archive."""

from __future__ import annotations

import base64
import html
import io
import json
import re
import zipfile
from typing import Any

from .palette import tokens_css
from .presets import FAMILIES, STYLES, VERSION

# A fixed timestamp keeps archives byte-for-byte reproducible for a given brief.
_ZIP_DATE = (2026, 1, 1, 0, 0, 0)

_CSS_VAR_LABELS: list[tuple[str, str]] = [
    ("primary", "主色"),
    ("accent", "强调色"),
    ("support", "支撑色"),
    ("ink", "墨色"),
    ("paper", "纸色"),
    ("surface", "表面"),
    ("surfaceAlt", "次级表面"),
    ("text", "正文"),
    ("muted", "弱化正文"),
    ("onPrimary", "主色底文字"),
    ("onAccent", "强调色底文字"),
    ("onInk", "深色底文字"),
    ("line", "分隔线"),
    ("lineSoft", "弱分隔线"),
]


def _h(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _md(value: Any) -> str:
    """Escape user text for inline Markdown (headings, tables, labels)."""

    escaped = html.escape(str(value), quote=False)
    return re.sub(r"([\\`*_{}\[\]()#+!|~])", r"\\\1", escaped)


def _data_uri(svg: str) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def _img(svg: str, alt: str, class_name: str = "") -> str:
    cls = f' class="{_h(class_name)}"' if class_name else ""
    return f'<img{cls} src="{_data_uri(svg)}" alt="{_h(alt)}" loading="lazy">'


def tokens_json(brand: dict[str, Any]) -> dict[str, Any]:
    """A machine-readable token document for design tools and build scripts."""

    palette = brand["palette"]
    typography = brand["typography"]
    files = [f"logos/{item['filename']}" for item in brand["logos"]]
    files += [f"mockups/{item['filename']}" for item in brand["mockups"]]
    files += [
        "tokens/brand-tokens.css",
        "tokens/brand-tokens.json",
        "brand-guide.html",
        "brand-guide.md",
        "README.txt",
    ]
    return {
        "generator": {"name": "BrandLoom", "version": VERSION, "local": True},
        "brand": {
            "name": brand["brand"]["name"],
            "tagline": brand["brand"]["tagline"],
            "taglineDisplay": brand["brand"]["taglineDisplay"],
            "seed": brand["config"]["seed"],
            "family": brand["config"]["family"],
            "familyLabel": brand["family"]["label"],
            "style": brand["config"]["style"],
            "styleLabel": brand["style"]["label"],
            "mood": brand["config"]["mood"],
            "moodVariation": palette["moodName"],
        },
        "colors": palette["colors"],
        "semantic": palette["semantic"],
        "contrastChecks": palette["checks"],
        "paletteAdvisory": palette["advisory"],
        "typography": {
            "display": typography["display"],
            "body": typography["body"],
            "pairingNote": typography["pairingNote"],
        },
        "files": files,
    }


def _readme_txt(brand: dict[str, Any]) -> str:
    config = brand["config"]
    palette = brand["palette"]
    lines = [
        "BrandLoom — 品牌视觉套件",
        "=" * 34,
        "",
        f"品牌：{brand['brand']['name']}",
        f"标语：{brand['brand']['taglineDisplay']}",
        f"标志方向：{brand['family']['label']} / {brand['family']['en']}",
        f"风格预设：{brand['style']['label']} / {brand['style']['en']}",
        f"色彩情绪：{palette['mood']} / {palette['moodName']}（变体 {palette['variation']}）",
        f"形态种子：{config['seed']}",
        f"生成工具：BrandLoom {VERSION}（本地生成，无网络请求）",
        "",
        "文件清单",
        "--------",
        "logos/logo-primary.svg       主标志，带纸色背景",
        "logos/logo-reverse.svg       深色背景用的反白组合",
        "logos/logo-icon.svg          1:1 应用图标",
        "logos/logo-transparent.svg   透明底组合（浅色背景用）",
        "mockups/social-avatar.svg    社交头像样机",
        "mockups/social-card.svg      1200×630 分享卡片",
        "mockups/business-card.svg    正反双面名片样机",
        "mockups/poster.svg           900×1200 品牌海报",
        "tokens/brand-tokens.css      CSS 自定义属性",
        "tokens/brand-tokens.json     语义色板、对比度与字体数据",
        "brand-guide.html             可离线打开、可打印的完整品牌手册",
        "brand-guide.md               Markdown 版本品牌手册",
        "",
        "使用建议",
        "--------",
        "1. 先打开 brand-guide.html 浏览整套视觉系统。",
        "2. 网页与产品界面可直接引入 tokens/brand-tokens.css。",
        "3. 导出 SVG 中的文字使用本机系统字体；若用于印刷、商标注册或跨设备",
        "   交付，请在矢量软件中把文字转为轮廓，并核对字体授权。",
        "4. logo-transparent.svg 保留了图形内部的纸色镂空，适合浅色底；",
        "   深色底请使用 logo-reverse.svg。",
        "5. 本压缩包不包含 PNG/JPG 位图，也不包含头像/名片上的真实联系方式；",
        "   所有输出均由 BrandLoom 按你的输入实时生成，而非占位图。",
        "",
    ]
    return "\n".join(lines)


def _guide_md(brand: dict[str, Any]) -> str:
    config = brand["config"]
    palette = brand["palette"]
    typography = brand["typography"]
    brand_name = brand["brand"]["name"]
    tagline = brand["brand"]["taglineDisplay"]
    lines: list[str] = [
        f"# {_md(brand_name)} · 品牌手册",
        "",
        f"> {_md(tagline)}",
        "",
        "| 项目 | 内容 |",
        "| --- | --- |",
        f"| 标志方向 | {_md(brand['family']['label'])} / {_md(brand['family']['en'])} |",
        f"| 风格预设 | {_md(brand['style']['label'])} / {_md(brand['style']['en'])} |",
        f"| 色彩情绪 | {_md(palette['mood'])} / {_md(palette['moodName'])}（变体 {palette['variation']}） |",
        f"| 形态种子 | `{_md(config['seed'])}` |",
        f"| 生成工具 | BrandLoom {VERSION} · 本地确定性生成 |",
        "",
        f"{_md(brand['family']['longDescription'])}",
        "",
        "## 01 · 标志系统",
        "",
    ]
    for logo in brand["logos"]:
        lines.extend(
            [
                f"### {_md(logo['label'])} · `{logo['filename']}`",
                "",
                f"![{_md(brand_name)} {_md(logo['label'])}](logos/{logo['filename']})",
                "",
                f"{_md(logo['description'])} 画布 {logo['width']}×{logo['height']} px。",
                "",
            ]
        )
    lines.extend(
        [
            "## 02 · 色彩系统",
            "",
            f"色彩情绪 **{_md(palette['mood'])} / {_md(palette['moodName'])}**，"
            f"从该情绪的 {palette['variationCount']} 组人工校色变体中按种子选中第 {palette['variation']} 组。",
            "",
            "| 角色 | 色值 | 用途 |",
            "| --- | --- | --- |",
        ]
    )
    for color in palette["colors"]:
        lines.append(
            f"| {_md(color['label'])} / {color['en']} | `{color['hex']}` | {_md(color['usage'])} |"
        )
    lines.extend(
        [
            "",
            "### WCAG 对比度检查",
            "",
            "| 场景 | 前景 / 背景 | 对比度 | 等级 | 常规文字 AA |",
            "| --- | --- | ---: | --- | --- |",
        ]
    )
    for check in palette["checks"]:
        lines.append(
            f"| {_md(check['label'])} | `{check['foreground']}` / `{check['background']}` | "
            f"{check['ratio']:.2f}:1 | {check['grade']} | {'通过' if check['normalAA'] else '未通过'} |"
        )
    lines.extend(
        [
            "",
            f"> 使用提醒：{_md(palette['advisory']['note'])}",
            "",
            "### 语义令牌",
            "",
            "| CSS 变量 | 值 | 含义 |",
            "| --- | --- | --- |",
        ]
    )
    semantic = palette["semantic"]
    for key, label in _CSS_VAR_LABELS:
        css_name = re.sub(r"([A-Z])", lambda m: "-" + m.group(1).lower(), key)
        lines.append(f"| `--brand-{css_name}` | `{semantic[key]}` | {label} |")
    lines.extend(
        [
            "",
            "完整的 CSS 见 `tokens/brand-tokens.css`；数据版见 `tokens/brand-tokens.json`。",
            "",
            "## 03 · 字体气质",
            "",
            "| 角色 | 建议字体 | 字重 | 用在哪里 |",
            "| --- | --- | --- | --- |",
            f"| 展示字 Display | {_md(typography['display']['name'])} | {_md(typography['display']['weights'])} | {_md(typography['display']['usage'])} |",
            f"| 正文字 Body | {_md(typography['body']['name'])} | {_md(typography['body']['weights'])} | {_md(typography['body']['usage'])} |",
            "",
            f"- 展示字体说明：{_md(typography['display']['note'])}",
            f"- 正文字体说明：{_md(typography['body']['note'])}",
            "",
            "字体栈：",
            "",
            "```css",
            f"--brand-font-display: {typography['display']['stack']};",
            f"--brand-font-body: {typography['body']['stack']};",
            "```",
            "",
            "## 04 · 应用样机",
            "",
        ]
    )
    for mockup in brand["mockups"]:
        lines.extend(
            [
                f"### {_md(mockup['label'])} · `{mockup['filename']}`",
                "",
                f"![{_md(brand_name)} {_md(mockup['label'])}](mockups/{mockup['filename']})",
                "",
                f"{_md(mockup['description'])} 画布 {mockup['width']}×{mockup['height']} px。",
                "",
            ]
        )
    lines.extend(
        [
            "## 05 · 文件清单",
            "",
            "| 路径 | 说明 |",
            "| --- | --- |",
        ]
    )
    for file_path in tokens_json(brand)["files"]:
        lines.append(f"| `{file_path}` | 由 BrandLoom 生成 |")
    lines.extend(
        [
            "",
            "## 交接说明与边界",
            "",
            "- 标志、样机、色板与字体建议都由同一组输入确定生成；修改品牌名、方向、风格、色彩情绪或种子会得到新版本。",
            "- 所有 SVG 中的文字都是可编辑文本，使用本机系统字体栈。用于印刷、商标申报或跨设备交付前，请在矢量软件中转为轮廓并核对字体授权。",
            "- 这是一个视觉识别起点，不是商标近似检索、注册意见或无障碍合规认证。WCAG 数值只针对表中列出的前景/背景组合。",
            "- 名片样机没有编造个人联系方式；社交卡片、头像与海报均为可直接使用的 SVG 图形文件。",
            "",
            "— 由 BrandLoom 在本地生成 · 2026 · MIT License —",
            "",
        ]
    )
    return "\n".join(lines)


_GUIDE_CSS = """
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:#e7e2d7;color:var(--ink);font-family:var(--font-body);line-height:1.65;-webkit-font-smoothing:antialiased}
.guide{max-width:1120px;margin:0 auto;background:var(--paper);box-shadow:0 24px 80px rgba(0,0,0,.16);overflow:hidden}
.cover{background:var(--ink);color:var(--paper);padding:clamp(30px,6vw,72px);position:relative;overflow:hidden}
.cover:after{content:"";position:absolute;right:-130px;top:-180px;width:520px;height:520px;border-radius:50%;border:2px solid rgba(255,255,255,.11);box-shadow:0 0 0 42px rgba(255,255,255,.035)}
.cover-top{display:flex;justify-content:space-between;gap:20px;font-size:12px;letter-spacing:.14em;color:var(--cover-muted);text-transform:uppercase;position:relative;z-index:1}
.cover .eyebrow{margin:60px 0 14px;color:var(--cover-accent);font-size:12px;letter-spacing:.2em;font-weight:700}
.cover h1{font-family:var(--font-display);font-size:clamp(54px,10vw,118px);line-height:1.02;letter-spacing:-.025em;margin:0;font-weight:600;max-width:900px;overflow-wrap:anywhere;position:relative;z-index:1}
.cover .tagline{font-family:var(--font-display);font-size:clamp(20px,2.5vw,30px);line-height:1.45;color:var(--cover-muted);margin:28px 0 34px;max-width:720px;position:relative;z-index:1}
.cover .meta-line{display:flex;flex-wrap:wrap;gap:10px;position:relative;z-index:1}
.cover .meta-line span{border:1px solid rgba(255,255,255,.24);border-radius:999px;padding:7px 15px;font-size:12px;letter-spacing:.06em;color:var(--paper)}
main{padding:clamp(28px,5vw,64px)}
section{margin:0 0 68px}
.section-head{display:grid;grid-template-columns:56px 1fr;column-gap:18px;align-items:start;border-top:2px solid var(--ink);padding-top:20px;margin-bottom:26px}
.section-head .num{font-size:12px;letter-spacing:.12em;font-weight:700;color:var(--primary);padding-top:9px}
.section-head h2{font-family:var(--font-display);font-size:clamp(30px,4vw,46px);line-height:1.15;margin:0 0 8px;font-weight:600;letter-spacing:-.015em}
.section-head p{margin:0;color:var(--muted);font-size:14px;grid-column:2;max-width:680px}
.kicker{font-size:11px;letter-spacing:.16em;font-weight:700;color:var(--primary);margin:0 0 8px}
.subhead{font-family:var(--font-display);font-size:23px;margin:34px 0 14px;font-weight:600}
.logo-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px}
.logo-card{margin:0;border:1px solid var(--line);border-radius:12px;background:var(--surface-alt);padding:10px}
.logo-card img{display:block;width:100%;height:auto;border-radius:7px}
.logo-card figcaption{padding:14px 8px 8px}
.logo-card .cap-top{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin-bottom:5px}
.logo-card figcaption b{font-size:15px}
.logo-card figcaption span{font-size:11px;color:var(--muted);font-family:ui-monospace,Consolas,monospace;overflow-wrap:anywhere}
.logo-card figcaption p{margin:0;color:var(--muted);font-size:13px;line-height:1.6}
.swatches{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px}
.swatch{border-radius:12px;overflow:hidden;border:1px solid var(--line);background:var(--surface-alt)}
.swatch .block{height:92px}
.swatch .meta{padding:11px 12px 13px}
.swatch .role{font-weight:700;font-size:13px;display:flex;justify-content:space-between;align-items:baseline;gap:6px}
.swatch .role em{font-style:normal;color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.08em}
.swatch code{display:block;margin:4px 0 6px;font-size:12px;font-weight:700;color:var(--ink)}
.swatch small{display:block;color:var(--muted);font-size:11px;line-height:1.45}
.two-col{display:grid;grid-template-columns:1.2fr .8fr;gap:30px;align-items:start;margin-top:28px}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{font-size:10.5px;letter-spacing:.1em;text-transform:uppercase;text-align:left;color:var(--muted);padding:0 10px 9px 0;border-bottom:1px solid var(--ink);font-weight:700}
td{padding:9px 10px 9px 0;border-bottom:1px solid var(--line);vertical-align:top}
td code{font-family:ui-monospace,Consolas,monospace;font-size:11.5px;white-space:nowrap}
.chip{display:inline-block;width:11px;height:11px;border-radius:50%;vertical-align:-1px;margin-right:6px;border:1px solid rgba(0,0,0,.12)}
.badge{display:inline-block;font-size:10px;letter-spacing:.06em;font-weight:700;border:1px solid var(--line);border-radius:999px;padding:2px 8px;white-space:nowrap}
.badge.pass{border-color:var(--primary);color:var(--primary)}
.badge.fail{border-color:#9b1c1c;color:#9b1c1c}
.note{border-left:3px solid var(--accent);background:var(--surface-alt);padding:14px 18px;border-radius:0 8px 8px 0;font-size:12.5px;color:var(--muted);margin:20px 0 0}
.note strong{color:var(--ink)}
.typecard{border:1px solid var(--line);border-radius:14px;padding:24px;background:var(--surface-alt)}
.typecard .label{display:flex;justify-content:space-between;gap:18px;font-size:10.5px;letter-spacing:.13em;text-transform:uppercase;color:var(--muted);font-weight:700;margin-bottom:18px}
.specimen{font-size:clamp(30px,4.2vw,52px);line-height:1.2;margin:0 0 16px;overflow-wrap:anywhere;font-weight:600}
.specimen.body{font-size:23px;line-height:1.65;font-weight:400}
.typecard .name{font-size:15px;font-weight:700;margin:0 0 4px}
.typecard .desc{font-size:12.5px;color:var(--muted);margin:0 0 14px}
.typecard code{display:block;font-family:ui-monospace,Consolas,monospace;font-size:11px;line-height:1.65;color:var(--muted);overflow-wrap:anywhere}
.font-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}
.mockup-grid{columns:2;column-gap:18px;display:block}
.mockup-card{margin:0 0 18px;break-inside:avoid;border:1px solid var(--line);border-radius:12px;overflow:hidden;background:var(--surface-alt)}
.mockup-card img{display:block;width:100%;height:auto}
.mockup-card figcaption{padding:14px 16px 16px;border-top:1px solid var(--line)}
.mockup-card figcaption b{font-size:14px}
.mockup-card figcaption span{display:block;color:var(--muted);font-size:11.5px;margin-top:3px}
.filelist{font-family:ui-monospace,Consolas,monospace;font-size:11.5px;color:var(--muted);line-height:2}
.handoff{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px}
.handoff article{border-top:1px solid var(--line);padding-top:14px}
.handoff h3{font-size:14px;margin:0 0 6px}
.handoff p{margin:0;color:var(--muted);font-size:12.5px}
footer{border-top:1px solid var(--line);padding:24px clamp(28px,5vw,64px) 34px;display:flex;justify-content:space-between;gap:20px;color:var(--muted);font-size:11px;letter-spacing:.04em}
@media(max-width:760px){
  .logo-grid,.two-col,.font-pair,.handoff{grid-template-columns:1fr}
  .mockup-grid{columns:1}
  .swatches{grid-template-columns:repeat(2,minmax(0,1fr))}
  .section-head{grid-template-columns:42px 1fr}
  .cover-top{flex-direction:column;gap:5px}
  footer{flex-direction:column;gap:5px}
}
@media print{
  body{background:#fff}
  .guide{max-width:none;box-shadow:none}
  section{break-inside:avoid}
  .cover{print-color-adjust:exact;-webkit-print-color-adjust:exact}
}
"""


def _guide_html(brand: dict[str, Any]) -> str:
    config = brand["config"]
    palette = brand["palette"]
    typography = brand["typography"]
    brand_name = brand["brand"]["name"]
    tagline = brand["brand"]["taglineDisplay"]
    sem = palette["semantic"]
    cover_muted = _ensure_light(sem, "paper")
    cover_accent = _ensure_light_hex(sem["accent"], sem["ink"], 3.0)

    style_vars = "".join(
        [
            ":root{",
            f"--primary:{sem['primary']};--accent:{sem['accent']};--support:{sem['support']};",
            f"--ink:{sem['ink']};--paper:{sem['paper']};--surface-alt:{sem['surfaceAlt']};",
            f"--muted:{sem['muted']};--line:{sem['line']};",
            f"--cover-muted:{cover_muted};--cover-accent:{cover_accent};",
            f"--font-display:{typography['display']['stack']};",
            f"--font-body:{typography['body']['stack']};",
            "}",
        ]
    )

    logo_cards = "\n".join(
        f'<figure class="logo-card">{_img(logo["svg"], brand_name + " " + logo["label"])}'
        f'<figcaption><div class="cap-top"><b>{_h(logo["label"])}</b>'
        f'<span>{_h(logo["filename"])} · {logo["width"]}×{logo["height"]}</span></div>'
        f'<p>{_h(logo["description"])}</p></figcaption></figure>'
        for logo in brand["logos"]
    )

    swatches = "\n".join(
        f'<div class="swatch"><div class="block" style="background:{color["hex"]}"></div>'
        f'<div class="meta"><div class="role"><span>{_h(color["label"])}</span><em>{_h(color["en"])}</em></div>'
        f'<code>{color["hex"]}</code><small>{_h(color["usage"])}</small></div></div>'
        for color in palette["colors"]
    )

    check_rows = "\n".join(
        f'<tr><td>{_h(check["label"])}</td>'
        f'<td><span class="chip" style="background:{check["background"]}"></span>'
        f'<span class="chip" style="background:{check["foreground"]}"></span> '
        f'<code>{check["foreground"]} / {check["background"]}</code></td>'
        f'<td><b>{check["ratio"]:.2f}:1</b></td>'
        f'<td><span class="badge {"pass" if check["normalAA"] else "fail"}">{_h(check["grade"])}</span></td></tr>'
        for check in palette["checks"]
    )

    token_rows = "\n".join(
        f'<tr><td><code>--brand-{re.sub(r"([A-Z])", lambda m: "-" + m.group(1).lower(), key)}</code></td>'
        f'<td><code>{sem[key]}</code></td><td>{label}</td></tr>'
        for key, label in _CSS_VAR_LABELS
    )

    display = typography["display"]
    body = typography["body"]
    tag_kicker = f"{brand['family']['en']} / {brand['style']['en']} / {palette['mood'].upper()}"

    mockup_html = ""
    for mockup in brand["mockups"]:
        mockup_html += (
            f'<figure class="mockup-card">{_img(mockup["svg"], brand_name + " " + mockup["label"])}'
            f'<figcaption><b>{_h(mockup["label"])} · {_h(mockup["en"])}</b>'
            f'<span>{_h(mockup["filename"])} · {mockup["width"]}×{mockup["height"]} · {_h(mockup["description"])}</span>'
            f"</figcaption></figure>"
        )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_h(brand_name)} · 品牌手册 · BrandLoom</title>
<style>{style_vars}{_GUIDE_CSS}</style>
</head>
<body>
<article class="guide">
<header class="cover">
  <div class="cover-top"><span>BrandLoom / 品牌手册</span><span>种子 {_h(config['seed'])} · {_h(tag_kicker)}</span></div>
  <p class="eyebrow">{_h(tag_kicker)}</p>
  <h1>{_h(brand_name)}</h1>
  <p class="tagline">{_h(tagline)}</p>
  <div class="meta-line"><span>{_h(brand['family']['label'])}</span><span>{_h(brand['style']['label'])}</span><span>{_h(palette['moodName'])} · 色板变体 {palette['variation']}/{palette['variationCount']}</span><span>BrandLoom {VERSION}</span></div>
</header>
<main>
<section>
  <div class="section-head"><span class="num">01</span><h2>标志系统</h2><p>{_h(FAMILIES[config['family']]['longDescription'])} 同一枚种子在所有变体里保持一致，背景与反白按使用场景重绘。</p></div>
  <div class="logo-grid">{logo_cards}</div>
</section>
<section>
  <div class="section-head"><span class="num">02</span><h2>色彩系统</h2><p>{_h(palette['advisory']['note'])}</p></div>
  <div class="swatches">{swatches}</div>
  <div class="two-col">
    <div><h3 class="subhead">WCAG 对比度检查</h3>
      <table><thead><tr><th>使用场景</th><th>前景 / 背景</th><th>对比度</th><th>等级</th></tr></thead><tbody>{check_rows}</tbody></table>
      <div class="note"><strong>读表提示</strong>　AA 为常规文字 4.5:1，AAA 为 7:1。强调色主要作为色块与图形使用；若要把强调色放到纸色上作正文，请先自行核对对比度。</div>
    </div>
    <div><h3 class="subhead">语义令牌</h3>
      <table><thead><tr><th>变量</th><th>色值</th><th>含义</th></tr></thead><tbody>{token_rows}</tbody></table>
    </div>
  </div>
</section>
<section>
  <div class="section-head"><span class="num">03</span><h2>字体气质</h2><p>{_h(typography['pairingNote'])} 只使用本机系统字体栈，不加载外部字体，也不依赖网络。</p></div>
  <div class="font-pair">
    <div class="typecard"><div class="label"><span>Display / 展示字</span><span>{_h(display['weights'])}</span></div>
      <p class="specimen" style="font-family:{_h(display['stack'])}">{_h(brand_name)} Aa</p>
      <p class="name">{_h(display['name'])}</p><p class="desc">{_h(display['usage'])} · {_h(display['note'])}</p>
      <code>{_h(display['stack'])}</code></div>
    <div class="typecard"><div class="label"><span>Body / 正文字</span><span>{_h(body['weights'])}</span></div>
      <p class="specimen body" style="font-family:{_h(body['stack'])}">{_h(tagline)}<br>品牌不是一句话，而是一套被反复使用的选择。</p>
      <p class="name">{_h(body['name'])}</p><p class="desc">{_h(body['usage'])} · {_h(body['note'])}</p>
      <code>{_h(body['stack'])}</code></div>
  </div>
</section>
<section>
  <div class="section-head"><span class="num">04</span><h2>应用样机</h2><p>四张样机都从同一套图形与颜色重绘而来，均可作为独立 SVG 文件直接使用或继续编辑。</p></div>
  <div class="mockup-grid">{mockup_html}</div>
</section>
<section>
  <div class="section-head"><span class="num">05</span><h2>交接说明</h2><p>把这个文件夹交给设计、开发或印刷伙伴之前，请先读这一页。</p></div>
  <div class="handoff">
    <article><h3>01 · 文件结构</h3><div class="filelist">{_h("logos/ · " + str(len(brand['logos'])) + " 个变体")}<br>{_h("mockups/ · " + str(len(brand['mockups'])) + " 张 SVG 样机")}<br>tokens/brand-tokens.css<br>tokens/brand-tokens.json<br>brand-guide.md<br>README.txt</div></article>
    <article><h3>02 · 字体与转曲</h3><p>SVG 字标使用本机字体栈，不同系统会呈现不同字形。用于印刷、商标申报或跨设备交付前，请在矢量软件中把文字转为轮廓，并核对字体授权。</p></article>
    <article><h3>03 · 背景与变体</h3><p>主标志与深色底都已烘焙背景；透明底变体面向浅色背景，内部保留了纸色镂空。需要其他底色时，请从纯图标与标记本身重新组合。</p></article>
    <article><h3>04 · 边界</h3><p>这不是商标近似检索、注册意见或法律/无障碍认证。WCAG 数值只对应表中的前景/背景组合；品牌名称与标语由你提供并自行确认使用权。</p></article>
  </div>
</section>
</main>
<footer><span>BrandLoom {VERSION} · 本地品牌视觉生成工作台</span><span>种子 {_h(config['seed'])} · MIT License · 2026</span></footer>
</article>
</body>
</html>
"""


def _ensure_light(sem: dict[str, str], role: str) -> str:
    from .palette import ensure_contrast, mix_hex

    return ensure_contrast(mix_hex(sem["ink"], sem[role], 0.70), sem["ink"], 4.5)


def _ensure_light_hex(color: str, background: str, minimum: float) -> str:
    from .palette import ensure_contrast

    return ensure_contrast(color, background, minimum)


def build_zip(brand: dict[str, Any]) -> bytes:
    """Return a deterministic ZIP containing every deliverable."""

    files: dict[str, bytes] = {}
    for logo in brand["logos"]:
        files[f"logos/{logo['filename']}"] = logo["svg"].encode("utf-8")
    for mockup in brand["mockups"]:
        files[f"mockups/{mockup['filename']}"] = mockup["svg"].encode("utf-8")
    files["tokens/brand-tokens.css"] = tokens_css(brand["palette"], brand["typography"]).encode("utf-8")
    files["tokens/brand-tokens.json"] = (
        json.dumps(tokens_json(brand), ensure_ascii=False, indent=2) + "\n"
    ).encode("utf-8")
    files["brand-guide.md"] = _guide_md(brand).encode("utf-8")
    files["brand-guide.html"] = _guide_html(brand).encode("utf-8")
    files["README.txt"] = _readme_txt(brand).encode("utf-8")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, date_time=_ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, files[name])
    return buffer.getvalue()
