"""Presets, copy and public metadata for BrandLoom.

Everything in this module is deterministic data. No network access, no
third-party packages. Keeping the labels here means the API metadata and the
SVG engine can never drift apart.
"""

from __future__ import annotations

from typing import Any

VERSION = "1.0.0"
APP_NAME = "BrandLoom"
APP_TITLE = "BrandLoom — 本地品牌视觉生成工作台"

LIMITS = {"name": 40, "tagline": 80, "seed": 32}

FAMILIES: dict[str, dict[str, str]] = {
    "monogram": {
        "id": "monogram",
        "label": "字母 / 印章",
        "en": "MONOGRAM",
        "kicker": "MONOGRAM SEAL",
        "description": "中文取首字作印，英文取首字母成章。",
        "longDescription": "把品牌首字或首字母压进几何外框，做成可以独立使用的印记。",
    },
    "abstract": {
        "id": "abstract",
        "label": "抽象符号",
        "en": "ABSTRACT MARK",
        "kicker": "GENERATIVE MARK",
        "description": "由种子生长出的几何图腾。",
        "longDescription": "轨道、花瓣、切面、波纹或层叠拱形——由种子决定形态，再由风格决定线条。",
    },
    "emblem": {
        "id": "emblem",
        "label": "徽章 / 纹章",
        "en": "EMBLEM",
        "kicker": "EMBLEM & CREST",
        "description": "自带名字与标语的圆章或盾徽。",
        "longDescription": "把品牌名、图形符号与标语收进圆章、盾徽或拱形徽记里。",
    },
    "wordmark": {
        "id": "wordmark",
        "label": "字标组合",
        "en": "WORDMARK",
        "kicker": "TYPOGRAPHIC WORDMARK",
        "description": "只靠字体、字距与装饰构成。",
        "longDescription": "不依赖图形符号，用字形、大小写、行数与几何配件撑起品牌气质。",
    },
}

STYLES: dict[str, dict[str, str]] = {
    "minimal": {
        "id": "minimal",
        "label": "克制",
        "en": "MINIMAL",
        "description": "留白、细线、少饰。",
        "longDescription": "更细的线条、更安静的字重与更克制的装饰。",
    },
    "geometric": {
        "id": "geometric",
        "label": "几何",
        "en": "GEOMETRIC",
        "description": "硬边、重线、构成感。",
        "longDescription": "硬朗切面、粗线与大写字母，适合有力量感的品牌。",
    },
    "editorial": {
        "id": "editorial",
        "label": "编辑",
        "en": "EDITORIAL",
        "description": "衬线、细规、刊物气质。",
        "longDescription": "衬线标题、细线与更多留白，像一本独立刊物。",
    },
    "organic": {
        "id": "organic",
        "label": "有机",
        "en": "ORGANIC",
        "description": "圆角、曲线、松弛感。",
        "longDescription": "圆头线条、宽花瓣与松弛的字形，适合生活方式品牌。",
    },
}

# The swatches are the first (signature) variation of each mood. The engine
# picks one of three authored variations for every mood using the seed.
MOODS: dict[str, dict[str, Any]] = {
    "ember": {
        "id": "ember",
        "label": "余烬",
        "en": "EMBER",
        "description": "暖调 · 印刷感",
        "swatches": ["#B13B1E", "#E8A33D", "#77382B"],
    },
    "tide": {
        "id": "tide",
        "label": "潮汐",
        "en": "TIDE",
        "description": "冷调 · 海岸感",
        "swatches": ["#0C5B74", "#5DA8A0", "#264F78"],
    },
    "moss": {
        "id": "moss",
        "label": "苔原",
        "en": "MOSS",
        "description": "自然 · 植物感",
        "swatches": ["#315D43", "#C59848", "#765A46"],
    },
    "iris": {
        "id": "iris",
        "label": "鸢尾",
        "en": "IRIS",
        "description": "明快 · 实验感",
        "swatches": ["#5538B8", "#E3698C", "#1A7F79"],
    },
}

# Backgrounds, ratios and filenames. The order is the order shown in the UI.
VARIANTS: list[dict[str, Any]] = [
    {
        "id": "primary",
        "label": "主标志",
        "en": "PRIMARY",
        "description": "浅色纸张底上的完整标志，适合封面、提案与浅色界面。",
        "filename": "logo-primary.svg",
        "width": 1200,
        "height": 720,
        "hasBackground": True,
    },
    {
        "id": "reverse",
        "label": "深色底",
        "en": "REVERSE",
        "description": "为深色背景重绘的反白组合，适合夜间界面与深底海报。",
        "filename": "logo-reverse.svg",
        "width": 1200,
        "height": 720,
        "hasBackground": True,
    },
    {
        "id": "icon",
        "label": "纯图标",
        "en": "ICON",
        "description": "1:1 应用图标，可直接用于头像、App 图标与社交账号。",
        "filename": "logo-icon.svg",
        "width": 720,
        "height": 720,
        "hasBackground": True,
    },
    {
        "id": "transparent",
        "label": "透明底",
        "en": "TRANSPARENT",
        "description": "去掉底色的完整组合，适合叠放到图片或既有排版上。",
        "filename": "logo-transparent.svg",
        "width": 1200,
        "height": 720,
        "hasBackground": False,
    },
]

# Typography pairings. `stack` is also used verbatim in the SVG `font-family`
# attribute and in the generated CSS tokens. Only local/system fonts are used.
TYPOGRAPHY: dict[str, dict[str, dict[str, str]]] = {
    "minimal": {
        "display": {
            "name": "Helvetica Neue / 苹方",
            "stack": "'Helvetica Neue', 'Avenir Next', 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', Arial, sans-serif",
            "weights": "600–700",
            "usage": "标志字标、标题与数字",
            "note": "中性无衬线，收紧字距，靠比例而不是装饰发声。",
        },
        "body": {
            "name": "Segoe UI / 微软雅黑",
            "stack": "'Segoe UI', 'Helvetica Neue', 'PingFang SC', 'Microsoft YaHei', Arial, sans-serif",
            "weights": "400–600",
            "usage": "正文、界面与说明",
            "note": "系统默认无衬线，长文阅读轻松，加载成本为零。",
        },
    },
    "geometric": {
        "display": {
            "name": "Futura / 几何无衬线",
            "stack": "'Futura', 'Century Gothic', 'Avenir Next', 'Trebuchet MS', 'Microsoft YaHei', 'PingFang SC', sans-serif",
            "weights": "700–800",
            "usage": "大写标题、字标与数字",
            "note": "圆形字碗与尖角并置，大写字母更有建筑感。",
        },
        "body": {
            "name": "Avenir Next / Segoe UI",
            "stack": "'Avenir Next', 'Segoe UI', 'Helvetica Neue', 'PingFang SC', 'Microsoft YaHei', sans-serif",
            "weights": "400–600",
            "usage": "说明文字、界面与图表",
            "note": "与展示字体同属几何无衬线，但字重更轻、更易读。",
        },
    },
    "editorial": {
        "display": {
            "name": "Georgia / 宋体",
            "stack": "'Bodoni 72', 'Didot', Georgia, 'Noto Serif SC', 'Songti SC', 'STSong', 'SimSun', serif",
            "weights": "500–700",
            "usage": "封面标题、引文与字标",
            "note": "高对比衬线轴，中文回退到宋体，自带刊物气质。",
        },
        "body": {
            "name": "Palatino / 宋体",
            "stack": "'Iowan Old Style', 'Palatino Linotype', 'Noto Serif SC', 'Songti SC', 'STSong', 'SimSun', serif",
            "weights": "400–600",
            "usage": "长文、图注与品牌故事",
            "note": "比标题更温和的衬线，可承载长段文字。",
        },
    },
    "organic": {
        "display": {
            "name": "Palatino / 楷体",
            "stack": "'Palatino Linotype', 'Book Antiqua', 'Kaiti SC', 'STKaiti', 'KaiTi', 'Noto Serif SC', 'Songti SC', serif",
            "weights": "500–600",
            "usage": "标题、品牌名与短句",
            "note": "西文衬线搭配中文楷体，松弛、有人情味。",
        },
        "body": {
            "name": "Avenir Next / 苹方",
            "stack": "'Avenir Next', 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif",
            "weights": "400–600",
            "usage": "正文、包装说明与界面",
            "note": "用干净的无衬线正文平衡展示字体的手写感。",
        },
    },
}

# A small curated set so the first click already produces a complete kit.
EXAMPLES: list[dict[str, str]] = [
    {
        "name": "山岚茶室",
        "tagline": "把山野，泡进日常。",
        "family": "monogram",
        "style": "editorial",
        "mood": "moss",
        "seed": "28417",
    },
    {
        "name": "Morrow Studio",
        "tagline": "Ideas with a point of view.",
        "family": "abstract",
        "style": "geometric",
        "mood": "ember",
        "seed": "73192",
    },
    {
        "name": "Northbound Coffee",
        "tagline": "Roasted for the long way home.",
        "family": "emblem",
        "style": "organic",
        "mood": "tide",
        "seed": "40518",
    },
    {
        "name": "Lumen Labs",
        "tagline": "Light, measured differently.",
        "family": "wordmark",
        "style": "minimal",
        "mood": "iris",
        "seed": "96024",
    },
]

DEFAULT_CONFIG: dict[str, str] = {
    "name": "",
    "tagline": "",
    "family": "monogram",
    "style": "minimal",
    "mood": "ember",
    "seed": "",
}

CONFIG_KEYS = ("name", "tagline", "family", "style", "mood", "seed")


def public_meta() -> dict[str, Any]:
    """Return the metadata consumed by the SPA and useful to API clients."""

    return {
        "name": APP_NAME,
        "version": VERSION,
        "limits": dict(LIMITS),
        "families": [dict(FAMILIES[key]) for key in FAMILIES],
        "styles": [dict(STYLES[key]) for key in STYLES],
        "moods": [dict(MOODS[key]) for key in MOODS],
        "variants": [dict(item) for item in VARIANTS],
        "examples": [dict(item) for item in EXAMPLES],
    }
