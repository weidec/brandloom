"""Colour science and authored palette families for BrandLoom.

Only pure functions live here, so every contrast number shown in the UI, the
brand guide and the ZIP can be recomputed by tests or by hand using the WCAG
2.x relative-luminance formula.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

# Three authored variations per colour mood. Foreground pairs are checked in
# tests; the accent is a field/decor colour and is deliberately more chromatic.
MOOD_PALETTES: dict[str, list[dict[str, str]]] = {
    "ember": [
        {"name": "赤陶", "primary": "#B13B1E", "accent": "#E8A33D", "support": "#77382B", "ink": "#1C1916", "paper": "#F5EFE3"},
        {"name": "陶土", "primary": "#B33A2A", "accent": "#DE9B46", "support": "#5E4B3C", "ink": "#211A17", "paper": "#F6EFE6"},
        {"name": "烟熏", "primary": "#9F3E2A", "accent": "#E5B354", "support": "#465C53", "ink": "#1E1C19", "paper": "#F3EDE1"},
    ],
    "tide": [
        {"name": "海松", "primary": "#0C5B74", "accent": "#5DA8A0", "support": "#264F78", "ink": "#10252C", "paper": "#EDF3EF"},
        {"name": "港湾", "primary": "#23517B", "accent": "#C08A45", "support": "#2F7476", "ink": "#14202B", "paper": "#EEF1F2"},
        {"name": "潮线", "primary": "#0D5860", "accent": "#DBAD67", "support": "#294B73", "ink": "#122126", "paper": "#EDF2EC"},
    ],
    "moss": [
        {"name": "苔纸", "primary": "#315D43", "accent": "#C59848", "support": "#765A46", "ink": "#17241B", "paper": "#F2F0E3"},
        {"name": "橄榄", "primary": "#4B5E2C", "accent": "#D07A4A", "support": "#2B6C68", "ink": "#1D2319", "paper": "#F3EFE1"},
        {"name": "松烟", "primary": "#2F594A", "accent": "#CF9C4D", "support": "#7A5145", "ink": "#17231D", "paper": "#F1EFE4"},
    ],
    "iris": [
        {"name": "鸢尾糖", "primary": "#5538B8", "accent": "#E3698C", "support": "#19766F", "ink": "#1C1730", "paper": "#F4F0FA"},
        {"name": "暮紫", "primary": "#6A3B96", "accent": "#DA9044", "support": "#226B9A", "ink": "#20172D", "paper": "#F5F0F2"},
        {"name": "夜航", "primary": "#4B3EAE", "accent": "#D37857", "support": "#19756E", "ink": "#1A1B33", "paper": "#F2F1EC"},
    ],
}

COLOR_COPY: dict[str, dict[str, str]] = {
    "primary": {"label": "主色", "en": "Primary", "usage": "标题、主标志与关键按钮"},
    "accent": {"label": "强调色", "en": "Accent", "usage": "图形高光、色块与标签底"},
    "support": {"label": "支撑色", "en": "Support", "usage": "次级文字与辅助图形"},
    "ink": {"label": "墨色", "en": "Ink", "usage": "正文与浅底图形"},
    "paper": {"label": "纸色", "en": "Paper", "usage": "浅底、留白与反白文字"},
}


def normalize_hex(value: str) -> str:
    """Validate and upper-case a six-digit hex colour."""

    if not isinstance(value, str) or not HEX_RE.match(value):
        raise ValueError(f"invalid hex colour: {value!r}")
    return value.upper()


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = normalize_hex(value).lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def rgb_to_hex(rgb: Iterable[float]) -> str:
    channels = []
    for channel in rgb:
        channels.append(max(0, min(255, int(round(channel)))))
    return "#{:02X}{:02X}{:02X}".format(*channels)


def mix_hex(color_a: str, color_b: str, amount: float) -> str:
    """Blend ``color_a`` toward ``color_b``. ``amount=0`` is all A, 1 is all B."""

    amount = max(0.0, min(1.0, float(amount)))
    a = hex_to_rgb(color_a)
    b = hex_to_rgb(color_b)
    return rgb_to_hex(a[i] * (1.0 - amount) + b[i] * amount for i in range(3))


def rgb_triplet(value: str) -> str:
    return ", ".join(str(channel) for channel in hex_to_rgb(value))


def relative_luminance(value: str) -> float:
    """WCAG 2.x relative luminance for an sRGB hex colour."""

    channels = []
    for srgb in (channel / 255.0 for channel in hex_to_rgb(value)):
        if srgb <= 0.04045:
            channels.append(srgb / 12.92)
        else:
            channels.append(((srgb + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG contrast ratio, always 1..21, independent of argument order."""

    lighter, darker = sorted(
        (relative_luminance(foreground), relative_luminance(background)),
        reverse=True,
    )
    return (lighter + 0.05) / (darker + 0.05)


def best_on(background: str, light: str = "#FFFDF8", dark: str = "#14130F") -> str:
    """Pick the higher-contrast of a light and a dark ink."""

    return light if contrast_ratio(light, background) >= contrast_ratio(dark, background) else dark


def ensure_contrast(color: str, background: str, minimum: float = 4.5) -> str:
    """Nudge ``color`` toward the most promising pole until ``minimum`` is met.

    Palette swatches keep their authored hex values. This helper is for artwork
    on a known surface (dark marks, lines, reversed lockups) where a chromatic
    accent may need to be lifted or deepened to stay visible.
    """

    if contrast_ratio(color, background) >= minimum:
        return normalize_hex(color)
    light = "#FFFDF8"
    dark = "#14130F"
    target = light if contrast_ratio(light, background) >= contrast_ratio(dark, background) else dark
    for step in range(1, 101):
        candidate = mix_hex(color, target, step / 100.0)
        if contrast_ratio(candidate, background) >= minimum:
            return candidate
    return target


def grade_for(ratio: float) -> str:
    """Return the highest WCAG text grade reached by a contrast ratio."""

    if ratio >= 7.0:
        return "AAA"
    if ratio >= 4.5:
        return "AA"
    if ratio >= 3.0:
        return "AA Large"
    return "Fail"


def _check(
    check_id: str,
    label: str,
    foreground_role: str,
    background_role: str,
    foreground: str,
    background: str,
    usage: str,
) -> dict[str, Any]:
    ratio = contrast_ratio(foreground, background)
    grade = grade_for(ratio)
    return {
        "id": check_id,
        "label": label,
        "usage": usage,
        "foregroundRole": foreground_role,
        "backgroundRole": background_role,
        "foreground": foreground,
        "background": background,
        "ratio": round(ratio, 2),
        "normalAA": ratio >= 4.5,
        "normalAAA": ratio >= 7.0,
        "largeAA": ratio >= 3.0,
        "largeAAA": ratio >= 4.5,
        "grade": grade,
        "passesAA": ratio >= 4.5,
    }


def build_palette(mood: str, variation_index: int = 0) -> dict[str, Any]:
    """Build the semantic palette, contrast checks and usage notes."""

    if mood not in MOOD_PALETTES:
        raise ValueError(f"unknown mood: {mood}")
    variations = MOOD_PALETTES[mood]
    index = int(variation_index) % len(variations)
    raw = dict(variations[index])
    primary = raw["primary"]
    accent = raw["accent"]
    support = raw["support"]
    ink = raw["ink"]
    paper = raw["paper"]

    on_primary = best_on(primary)
    on_accent = best_on(accent)
    on_ink = best_on(ink, "#FFFDF8", paper)
    muted = ensure_contrast(mix_hex(ink, paper, 0.32), paper, 4.5)
    line = mix_hex(paper, ink, 0.18)
    line_soft = mix_hex(paper, ink, 0.085)
    surface_alt = mix_hex(paper, ink, 0.035)

    colors = []
    for role in ("primary", "accent", "support", "ink", "paper"):
        copy = COLOR_COPY[role]
        colors.append(
            {
                "role": role,
                "label": copy["label"],
                "en": copy["en"],
                "hex": raw[role],
                "usage": copy["usage"],
            }
        )

    semantic = {
        "primary": primary,
        "accent": accent,
        "support": support,
        "ink": ink,
        "paper": paper,
        "surface": paper,
        "surfaceAlt": surface_alt,
        "text": ink,
        "muted": muted,
        "onPrimary": on_primary,
        "onAccent": on_accent,
        "onInk": on_ink,
        "line": line,
        "lineSoft": line_soft,
    }

    checks = [
        _check("body", "正文文字", "ink", "paper", ink, paper, "正文、图注与长文"),
        _check("headline", "主色标题", "primary", "paper", primary, paper, "大标题与主色文字"),
        _check("secondary", "辅助文字", "support", "paper", support, paper, "次级信息与说明"),
        _check("inverse", "深底反白", "paper", "ink", paper, ink, "深色块上的正文"),
        _check("button", "主按钮文字", "onPrimary", "primary", on_primary, primary, "主色底上的按钮/标签"),
        _check("accentChip", "强调底色", "onAccent", "accent", on_accent, accent, "强调色底上的深色文字"),
    ]

    accent_on_paper = contrast_ratio(accent, paper)
    light_accent_on_ink = contrast_ratio(accent, ink)
    advisory = {
        "accentOnPaper": round(accent_on_paper, 2),
        "accentOnInk": round(light_accent_on_ink, 2),
        "note": (
            "强调色是色块与图形用色，不承诺在纸色上作为正文的对比度；"
            "小字请使用墨色、主色或支撑色。深色底上的强调色会在图形中自动提亮。"
        ),
    }

    return {
        "mood": mood,
        "moodName": variations[index]["name"],
        "variation": index + 1,
        "variationCount": len(variations),
        "colors": colors,
        "semantic": semantic,
        "checks": checks,
        "advisory": advisory,
    }


def tokens_css(palette: dict[str, Any], typography: dict[str, Any]) -> str:
    """Generate a copy-paste CSS custom-property file."""

    s = palette["semantic"]
    d = typography["display"]
    b = typography["body"]
    lines = [
        "/* BrandLoom — 品牌色彩与字体令牌",
        f" * 色彩情绪：{palette['mood']} / {palette['moodName']}（变体 {palette['variation']}）",
        " * 将本文件引入项目后，可直接使用 var(--brand-primary) 等变量。",
        " * 对比度请参阅 brand-guide.html 与 brand-tokens.json 中的 checks。",
        " */",
        ":root {",
        f"  --brand-primary: {s['primary']};",
        f"  --brand-primary-rgb: {rgb_triplet(s['primary'])};",
        f"  --brand-accent: {s['accent']};",
        f"  --brand-accent-rgb: {rgb_triplet(s['accent'])};",
        f"  --brand-support: {s['support']};",
        f"  --brand-ink: {s['ink']};",
        f"  --brand-paper: {s['paper']};",
        f"  --brand-surface: {s['surface']};",
        f"  --brand-surface-alt: {s['surfaceAlt']};",
        f"  --brand-text: {s['text']};",
        f"  --brand-muted: {s['muted']};",
        f"  --brand-on-primary: {s['onPrimary']};",
        f"  --brand-on-accent: {s['onAccent']};",
        f"  --brand-on-ink: {s['onInk']};",
        f"  --brand-line: {s['line']};",
        f"  --brand-line-soft: {s['lineSoft']};",
        f"  --brand-font-display: {d['stack']};",
        f"  --brand-font-body: {b['stack']};",
        f"  --brand-weight-display: {d['weights'].split('–')[0]};",
        f"  --brand-weight-body: {b['weights'].split('–')[0]};",
        "}",
        "",
    ]
    return "\n".join(lines)
