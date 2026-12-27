"""The BrandLoom vector engine.

A deterministic, dependency-free brand generator. Every mark is computed from
the (name, family, style, mood, seed) tuple and emitted as plain SVG markup.
Nothing is sampled from an external service and no user string is ever placed
into markup without XML escaping.

The module is intentionally arranged from low-level helpers to the four logo
families, mockup renderers, and finally :func:`generate_brand`.
"""

from __future__ import annotations

import hashlib
import html
import math
import random
import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Sequence

from . import palette as pal
from .palette import (
    best_on,
    build_palette,
    contrast_ratio,
    ensure_contrast,
    mix_hex,
)
from .presets import (
    EXAMPLES,
    FAMILIES,
    LIMITS,
    MOODS,
    STYLES,
    TYPOGRAPHY,
    VARIANTS,
    VERSION,
)

# ---------------------------------------------------------------------------
# Input validation and safe text
# ---------------------------------------------------------------------------


class ValidationError(ValueError):
    """Raised when an API/UI value cannot be turned into a safe brand brief."""


_REMOVED_CATEGORIES = {"Cc", "Cf", "Cs", "Co", "Cn"}


def _clean_text(
    value: Any,
    max_length: int,
    field_label: str,
    *,
    required: bool = False,
) -> str:
    """Normalize a single-line user string and enforce a hard length limit.

    Control and bidi-format characters are removed, whitespace is collapsed and
    Unicode is normalized to NFC. Escaping happens later at the markup boundary.
    """

    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValidationError(f"{field_label}必须是文本。")
    normalized = unicodedata.normalize("NFC", value)
    kept = []
    for char in normalized:
        if char.isspace():
            kept.append(" ")
        elif unicodedata.category(char) not in _REMOVED_CATEGORIES:
            kept.append(char)
    cleaned = re.sub(r"\s+", " ", "".join(kept)).strip()
    if required and not cleaned:
        raise ValidationError(f"请先填写{field_label}。")
    if len(cleaned) > max_length:
        raise ValidationError(f"{field_label}最多 {max_length} 个字符。")
    return cleaned


def _derive_seed(name: str, family: str, style: str, mood: str) -> str:
    material = f"{VERSION}|seed|{name}|{family}|{style}|{mood}".encode("utf-8")
    return f"{int.from_bytes(hashlib.sha256(material).digest()[:4], 'big') % 100000:05d}"


def normalize_config(payload: Any) -> dict[str, str]:
    """Validate and normalize a brand brief from JSON or the SPA."""

    if not isinstance(payload, dict):
        raise ValidationError("请求体必须是一个 JSON 对象。")
    name = _clean_text(payload.get("name"), LIMITS["name"], "品牌名称", required=True)
    tagline = _clean_text(payload.get("tagline", ""), LIMITS["tagline"], "一句话标语")
    family = payload.get("family") or "monogram"
    style = payload.get("style") or "minimal"
    mood = payload.get("mood") or "ember"
    if family not in FAMILIES:
        raise ValidationError("未知的标志方向，请选择字母印章、抽象符号、徽章或字标。")
    if style not in STYLES:
        raise ValidationError("未知的风格预设。")
    if mood not in MOODS:
        raise ValidationError("未知的色彩情绪。")
    seed_value = payload.get("seed", "")
    if seed_value is None:
        seed_value = ""
    if isinstance(seed_value, bool):
        raise ValidationError("形态种子必须是文本或整数。")
    if isinstance(seed_value, int):
        seed_value = str(seed_value)
    if not isinstance(seed_value, str):
        raise ValidationError("形态种子必须是文本或整数。")
    seed = _clean_text(seed_value, LIMITS["seed"], "形态种子")
    if not seed:
        seed = _derive_seed(name, family, style, mood)
    return {
        "name": name,
        "tagline": tagline,
        "family": family,
        "style": style,
        "mood": mood,
        "seed": seed,
    }


def _esc(value: Any) -> str:
    """XML-escape any value, including quotes, before it enters markup."""

    return html.escape(str(value), quote=True)


def _slugify(name: str) -> str:
    folded = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")
    if not slug:
        slug = "brand-" + hashlib.sha256(name.encode("utf-8")).hexdigest()[:6]
    return slug[:32].strip("-") or "brand"


def _rng(label: str, material: str) -> random.Random:
    digest = hashlib.sha256(f"{VERSION}|{label}|{material}".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


# ---------------------------------------------------------------------------
# Script helpers and text metrics
# ---------------------------------------------------------------------------


def _is_cjk(char: str) -> bool:
    code = ord(char)
    return (
        0x3400 <= code <= 0x4DBF
        or 0x4E00 <= code <= 0x9FFF
        or 0xF900 <= code <= 0xFAFF
        or 0x20000 <= code <= 0x2FA1F
        or 0x30000 <= code <= 0x323AF
    )


def _has_cjk(text: str) -> bool:
    return any(_is_cjk(char) for char in text)


def _first_cjk(text: str) -> str | None:
    for char in text:
        if _is_cjk(char):
            return char
    return None


def _initials(text: str) -> str:
    """Latin/international initials: first letters, or first+last for one word."""

    tokens: list[str] = []
    buffer: list[str] = []
    for char in text:
        if char.isalnum() and not _is_cjk(char):
            buffer.append(char)
        elif buffer:
            tokens.append("".join(buffer))
            buffer = []
    if buffer:
        tokens.append("".join(buffer))
    if not tokens:
        return "B"
    if len(tokens) >= 2:
        return (tokens[0][0] + tokens[1][0]).upper()
    token = tokens[0]
    if len(token) == 1:
        return token.upper()
    return (token[0] + token[-1]).upper()


def _char_units(char: str) -> float:
    """Approximate advance width of a glyph in em for fitting text to a box."""

    if char.isspace():
        return 0.28
    if _is_cjk(char) or unicodedata.east_asian_width(char) in ("W", "F"):
        return 1.0
    if char in "ilI.,:;'|!`":
        return 0.29
    if char in "mwMW@":
        return 0.92
    if char.isupper():
        return 0.68
    if char.isdigit():
        return 0.59
    if char in "_-":
        return 0.4
    return 0.56


def _text_units(text: str, tracking: float = 0.0) -> float:
    return sum(_char_units(char) + tracking for char in text)


def _text_width(text: str, font_size: float, tracking: float = 0.0, safety: float = 1.06) -> float:
    return _text_units(text, tracking) * font_size * safety


def _fit_size(
    text: str,
    max_width: float,
    base_size: float,
    *,
    tracking: float = 0.0,
    safety: float = 1.06,
    minimum: float = 4.0,
) -> float:
    units = _text_units(text, tracking) * safety
    if units <= 0:
        return float(base_size)
    return max(minimum, min(float(base_size), float(max_width) / units))


def _wrap_text(text: str, max_width: float, font_size: float, tracking: float = 0.0) -> list[str]:
    """Greedy wrap for short display lines. CJK breaks by character, Latin by word."""

    text = text.strip()
    if not text:
        return [""]
    char_mode = _has_cjk(text) or " " not in text
    if char_mode:
        tokens = [char for char in text if not char.isspace()]
        joiner = ""
    else:
        tokens = text.split()
        joiner = " "
    lines: list[str] = []
    current = ""
    for token in tokens:
        trial = token if not current else current + joiner + token
        if not current or _text_width(trial, font_size, tracking) <= max_width:
            current = trial
        else:
            lines.append(current)
            current = token
    if current:
        lines.append(current)
    return lines or [text]


def _fit_wrapped(
    text: str,
    max_width: float,
    base_size: float,
    max_lines: int = 2,
    *,
    tracking: float = 0.0,
    min_size: float = 4.0,
) -> tuple[float, list[str]]:
    """Find a font size and greedy wrap that fits a block of ``max_lines``."""

    size = float(base_size)
    floor = max(4.0, float(min_size))
    while size >= floor:
        lines = _wrap_text(text, max_width, size, tracking)
        if len(lines) <= max_lines:
            return round(size, 2), lines
        size -= 1.5
    size = floor
    while size > 4.0:
        lines = _wrap_text(text, max_width, size, tracking)
        if len(lines) <= max_lines:
            return round(size, 2), lines
        size -= 0.5
    return round(size, 2), _wrap_text(text, max_width, size, tracking)


# ---------------------------------------------------------------------------
# Vector primitives
# ---------------------------------------------------------------------------


def _n(value: float) -> str:
    text = f"{float(value):.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def _points(points: Iterable[tuple[float, float]]) -> str:
    return " ".join(f"{_n(x)},{_n(y)}" for x, y in points)


def _regular_polygon(
    cx: float, cy: float, radius: float, sides: int, start_deg: float = -90.0
) -> list[tuple[float, float]]:
    return [
        (
            cx + radius * math.cos(math.radians(start_deg + index * 360.0 / sides)),
            cy + radius * math.sin(math.radians(start_deg + index * 360.0 / sides)),
        )
        for index in range(sides)
    ]


def _arc_path(
    cx: float,
    cy: float,
    radius: float,
    start_deg: float,
    end_deg: float,
    *,
    sweep: int | None = None,
) -> str:
    """Circular arc path. Angles use SVG's y-down convention; degrees."""

    if sweep is None:
        sweep = 1 if end_deg >= start_deg else 0
    start_rad = math.radians(start_deg)
    end_rad = math.radians(end_deg)
    x0, y0 = cx + radius * math.cos(start_rad), cy + radius * math.sin(start_rad)
    x1, y1 = cx + radius * math.cos(end_rad), cy + radius * math.sin(end_rad)
    large = 1 if abs(end_deg - start_deg) > 180.0 else 0
    return (
        f"M {_n(x0)} {_n(y0)} A {_n(radius)} {_n(radius)} 0 {large} {sweep} "
        f"{_n(x1)} {_n(y1)}"
    )


def _svg_document(
    width: int,
    height: int,
    title: str,
    description: str,
    content: str,
    viewbox: str | None = None,
) -> str:
    box = viewbox or f"0 0 {width} {height}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="{box}" role="img" aria-labelledby="bl-title bl-desc">'
        f'<title id="bl-title">{_esc(title)}</title>'
        f'<desc id="bl-desc">{_esc(description)}</desc>'
        f"{content}</svg>"
    )


def _text(
    x: float,
    y: float,
    text: str,
    font_size: float,
    fill: str,
    font_family: str,
    weight: int | str,
    *,
    anchor: str = "start",
    tracking: float = 0.0,
    extra: str = "",
) -> str:
    attrs = [
        f'x="{_n(x)}"',
        f'y="{_n(y)}"',
        f'font-family="{_esc(font_family)}"',
        f'font-size="{_n(font_size)}"',
        f'font-weight="{_esc(weight)}"',
        f'fill="{fill}"',
        f'text-anchor="{anchor}"',
    ]
    if abs(tracking) > 1e-9:
        attrs.append(f'letter-spacing="{_n(font_size * tracking)}"')
    if extra:
        attrs.append(extra)
    return f'<text {" ".join(attrs)}>{_esc(text)}</text>'


def _star4(cx: float, cy: float, radius: float, fill: str, opacity: float = 1.0) -> str:
    r = radius
    inner = radius * 0.28
    path = (
        f"M {_n(cx)} {_n(cy - r)} Q {_n(cx + inner)} {_n(cy - inner)} {_n(cx + r)} {_n(cy)} "
        f"Q {_n(cx + inner)} {_n(cy + inner)} {_n(cx)} {_n(cy + r)} "
        f"Q {_n(cx - inner)} {_n(cy + inner)} {_n(cx - r)} {_n(cy)} "
        f"Q {_n(cx - inner)} {_n(cy - inner)} {_n(cx)} {_n(cy - r)} Z"
    )
    return f'<path d="{path}" fill="{fill}" fill-opacity="{_n(opacity)}"/>'


def _line(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: str,
    width: float = 2.0,
    *,
    opacity: float = 1.0,
    cap: str = "round",
    dash: str | None = None,
) -> str:
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<line x1="{_n(x1)}" y1="{_n(y1)}" x2="{_n(x2)}" y2="{_n(y2)}" '
        f'stroke="{color}" stroke-width="{_n(width)}" stroke-linecap="{cap}" '
        f'stroke-opacity="{_n(opacity)}"{dash_attr}/>'
    )


# ---------------------------------------------------------------------------
# Brand context and colour schemes
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Scheme:
    """Concrete colours for artwork on one known surface."""

    variant: str
    bg: str
    fg: str
    c1: str
    c2: str
    c3: str
    line: str
    line_soft: str
    muted: str


@dataclass
class BrandContext:
    config: dict[str, str]
    name: str
    tagline: str
    tagline_display: str
    family: str
    style: str
    mood: str
    seed: str
    slug: str
    cjk_char: str | None
    initials: str
    monogram: str
    is_cjk: bool
    palette: dict[str, Any]
    typography: dict[str, Any]
    display_stack: str
    body_stack: str
    fonts: dict[str, dict[str, str]]
    rng: random.Random


def _make_context(config: dict[str, str]) -> BrandContext:
    material = "|".join(
        [config["name"], config["family"], config["style"], config["mood"], config["seed"]]
    )
    palette_index = _rng("palette", material).randrange(3)
    palette = build_palette(config["mood"], palette_index)
    style = config["style"]
    fonts = {
        "display": dict(TYPOGRAPHY[style]["display"]),
        "body": dict(TYPOGRAPHY[style]["body"]),
    }
    typography = {
        "style": style,
        "styleLabel": STYLES[style]["label"],
        "styleEn": STYLES[style]["en"],
        "display": fonts["display"],
        "body": fonts["body"],
        "pairingNote": STYLES[style]["longDescription"],
    }
    cjk_char = _first_cjk(config["name"])
    is_cjk = cjk_char is not None
    initials = _initials(config["name"])
    tagline_display = config["tagline"] or (
        "独立品牌 · 二〇二六" if is_cjk else "INDEPENDENT BRAND · EST. 2026"
    )
    return BrandContext(
        config=dict(config),
        name=config["name"],
        tagline=config["tagline"],
        tagline_display=tagline_display,
        family=config["family"],
        style=style,
        mood=config["mood"],
        seed=config["seed"],
        slug=_slugify(config["name"]),
        cjk_char=cjk_char,
        initials=initials,
        monogram=cjk_char or initials,
        is_cjk=is_cjk,
        palette=palette,
        typography=typography,
        display_stack=fonts["display"]["stack"],
        body_stack=fonts["body"]["stack"],
        fonts=fonts,
        rng=_rng("design", material),
    )


def _best_from(background: str, candidates: Iterable[str]) -> str:
    return max(candidates, key=lambda color: contrast_ratio(color, background))


def _scheme(ctx: BrandContext, variant: str) -> Scheme:
    if variant not in {"primary", "reverse", "icon", "transparent"}:
        raise ValueError(f"unknown variant: {variant}")
    sem = ctx.palette["semantic"]
    if variant == "icon":
        bg = sem["primary"]
        fg = sem["onPrimary"]
        c1 = fg
        c2 = ensure_contrast(sem["accent"], bg, 3.0)
        c3 = ensure_contrast(sem["support"], bg, 3.0)
        line = mix_hex(bg, fg, 0.3)
        line_soft = mix_hex(bg, fg, 0.14)
        muted = ensure_contrast(mix_hex(bg, fg, 0.75), bg, 4.5)
    else:
        if variant == "reverse":
            bg, fg = sem["ink"], sem["paper"]
        else:
            # "transparent" is authored for light surfaces and keeps paper-coloured
            # negative-space cutouts inside the artwork.
            bg, fg = sem["paper"], sem["ink"]
        c1 = ensure_contrast(sem["primary"], bg, 4.5)
        c2 = ensure_contrast(sem["accent"], bg, 3.0)
        c3 = ensure_contrast(sem["support"], bg, 3.0)
        line = mix_hex(bg, fg, 0.18)
        line_soft = mix_hex(bg, fg, 0.09)
        muted = ensure_contrast(mix_hex(bg, fg, 0.72), bg, 4.5)
    return Scheme(variant, bg, fg, c1, c2, c3, line, line_soft, muted)


def _backdrop(ctx: BrandContext, scheme: Scheme, variant: str) -> str:
    """Subtle presentation furniture on the full-bleed logo cards."""

    if variant == "transparent":
        return ""
    return "".join(
        [
            f'<rect width="1200" height="720" fill="{scheme.bg}"/>',
            '<g aria-hidden="true">',
            f'<circle cx="1120" cy="52" r="188" fill="none" stroke="{scheme.line}" stroke-width="2"/>',
            f'<circle cx="1120" cy="52" r="228" fill="none" stroke="{scheme.line_soft}" stroke-width="2"/>',
            f'<circle cx="67" cy="655" r="7" fill="{scheme.c2}"/>',
            _line(48, 680, 90, 680, scheme.line, 2),
            "</g>",
        ]
    )


def _style_weight(rng: random.Random, style: str) -> int:
    return int(
        rng.choice(
            {
                "minimal": [600, 700],
                "geometric": [700, 800],
                "editorial": [500, 600, 700],
                "organic": [500, 600],
            }[style]
        )
    )


def _style_tracking(rng: random.Random, style: str, *, cjk: bool) -> float:
    if cjk:
        return float(rng.choice([0.015, 0.03, 0.05]))
    return float(
        rng.choice(
            {
                "minimal": [0.0, 0.02, 0.04],
                "geometric": [0.01, 0.03, 0.06],
                "editorial": [0.0, 0.01, 0.03],
                "organic": [0.0, 0.015, 0.03],
            }[style]
        )
    )


# ---------------------------------------------------------------------------
# Shared mark + wordmark lockup
# ---------------------------------------------------------------------------


def _render_lockup(
    ctx: BrandContext,
    scheme: Scheme,
    design: dict[str, Any],
    draw_mark: Callable[[float, float, float, Scheme], str],
    *,
    base_size: float = 92.0,
    mark_size: float = 266.0,
    gap: float = 64.0,
) -> str:
    """Lay out a mark on the left (or centered above) the brand name and tagline."""

    width, height = 1200.0, 720.0
    name = ctx.name
    tagline = ctx.tagline_display
    tracking = float(design.get("tracking", 0.0))
    tag_tracking = 0.055
    weight = int(design.get("weight", 700))
    stacked = design.get("layout") == "stacked"
    tag_size = 25.0
    gap2 = 22.0

    if not stacked:
        available = width - 2 * 72.0 - mark_size - gap
        name_size = _fit_size(name, available, base_size, tracking=tracking)
        tag_size = _fit_size(tagline, available, tag_size, tracking=tag_tracking)
        name_width = _text_width(name, name_size, tracking)
        tag_width = _text_width(tagline, tag_size, tag_tracking)
        text_width = max(name_width, tag_width)
        block_width = mark_size + gap + text_width
        left = (width - block_width) / 2.0
        mark_x = left
        mark_y = height / 2.0 - mark_size / 2.0
        text_x = left + mark_size + gap
        anchor = "start"
        total_height = 0.72 * name_size + gap2 + 0.75 * tag_size + 0.08 * tag_size
        top = (height - total_height) / 2.0
        name_baseline = top + 0.72 * name_size
        tag_baseline = name_baseline + gap2 + 0.75 * tag_size
    else:
        available = width - 2 * 100.0
        name_size = _fit_size(name, available, base_size * 0.95, tracking=tracking)
        tag_size = _fit_size(tagline, width - 2 * 140.0, tag_size, tracking=tag_tracking)
        stack_gap = 38.0
        total_height = (
            mark_size
            + stack_gap
            + 0.72 * name_size
            + gap2
            + 0.75 * tag_size
            + 0.08 * tag_size
        )
        top = (height - total_height) / 2.0
        mark_x = (width - mark_size) / 2.0
        mark_y = top
        text_x = width / 2.0
        anchor = "middle"
        name_baseline = top + mark_size + stack_gap + 0.72 * name_size
        tag_baseline = name_baseline + gap2 + 0.75 * tag_size

    name_markup = _text(
        text_x,
        name_baseline,
        name,
        name_size,
        scheme.fg,
        ctx.display_stack,
        weight,
        anchor=anchor,
        tracking=tracking,
    )
    tag_markup = _text(
        text_x,
        tag_baseline,
        tagline,
        tag_size,
        scheme.muted,
        ctx.body_stack,
        500,
        anchor=anchor,
        tracking=tag_tracking,
    )
    return "".join([draw_mark(mark_x, mark_y, mark_size, scheme), name_markup, tag_markup])


def _abstract_layout(ctx: BrandContext, rng: random.Random) -> dict[str, Any]:
    stacked = len(ctx.name) > 15 or (len(ctx.name) > 9 and rng.random() < 0.3) or rng.random() < 0.22
    return {
        "layout": "stacked" if stacked else "horizontal",
        "tracking": _style_tracking(rng, ctx.style, cjk=ctx.is_cjk),
        "weight": _style_weight(rng, ctx.style),
        "name_base": float({"minimal": 88, "geometric": 90, "editorial": 92, "organic": 88}[ctx.style]),
        "mark_size": float(rng.choice([258, 266, 274])),
    }


# ---------------------------------------------------------------------------
# Family 2 — abstract symbolic mark (motifs are drawn in a 300×300 box)
# ---------------------------------------------------------------------------

ABSTRACT_MOTIF_POOLS: dict[str, list[str]] = {
    "minimal": ["orbit", "strata", "current", "prism"],
    "geometric": ["prism", "bloom", "orbit", "strata"],
    "editorial": ["strata", "orbit", "current", "prism", "bloom"],
    "organic": ["bloom", "current", "orbit", "strata", "prism"],
}


def _make_abstract(ctx: BrandContext, rng: random.Random) -> dict[str, Any]:
    design = _abstract_layout(ctx, rng)
    motif = rng.choice(ABSTRACT_MOTIF_POOLS[ctx.style])
    design["motif"] = motif
    style = ctx.style

    if motif == "orbit":
        design.update(
            {
                "start": rng.uniform(-80, 80),
                "gap_outer": rng.choice([54, 72, 90]),
                "gap_inner": rng.choice([110, 135, 160]),
                "offset": rng.choice([130, 155, 180, 205, 230]),
                "r_outer": rng.uniform(104, 112),
                "r_mid": rng.uniform(66, 78),
                "disc_r": rng.uniform(30, 42),
                "dot_r": rng.uniform(8, 13),
                "stroke": {
                    "minimal": rng.uniform(8, 12),
                    "geometric": rng.uniform(20, 27),
                    "editorial": rng.uniform(8, 12),
                    "organic": rng.uniform(23, 31),
                }[style],
                "cap": "butt" if style == "geometric" else "round",
            }
        )
    elif motif == "bloom":
        n = int(rng.choice([6, 8] if style in ("minimal", "editorial") else [6, 8, 10, 12]))
        design.update(
            {
                "petals": n,
                "petal_shape": {
                    "minimal": rng.choice(["arch", "leaf"]),
                    "geometric": rng.choice(["shard", "leaf"]),
                    "editorial": rng.choice(["leaf", "arch"]),
                    "organic": rng.choice(["leaf", "arch"]),
                }[style],
                "petal_rotation": rng.uniform(0, 360.0 / n),
                "accents": int(rng.choice([1, (n // 2) if n >= 8 else 1])),
                "accent_offset": rng.randrange(n),
                "center_r": rng.uniform(24, 33),
            }
        )
    elif motif == "prism":
        sides = int(rng.choice([4, 6]))
        design.update(
            {
                "sides": sides,
                "rotation": rng.choice([0.0, 30.0]) if sides == 6 else rng.choice([0.0, 45.0]),
                "radius": rng.uniform(114, 125),
                "center_dx": rng.uniform(-12, 12),
                "center_dy": rng.uniform(-12, 12),
                "hole_radius": rng.uniform(44, 58),
                "hole_rotation": rng.choice([0, 15, 30, 45]),
                "gem_radius": rng.uniform(15, 23),
                "color_offset": rng.randrange(6),
            }
        )
    elif motif == "current":
        design.update(
            {
                "flip": rng.choice([-1, 1]),
                "amp": rng.uniform(28, 42),
                "top_y": rng.uniform(104, 116),
                "band_gap": rng.uniform(40, 48),
                "widths": [
                    value * rng.uniform(0.92, 1.08)
                    for value in {
                        "minimal": [9, 6, 4],
                        "geometric": [24, 16, 10],
                        "editorial": [11, 8, 6],
                        "organic": [30, 22, 14],
                    }[style]
                ],
                "cap": "butt" if style == "geometric" else "round",
                "sun_x": rng.uniform(210, 236),
                "sun_y": rng.uniform(48, 68),
                "sun_r": rng.uniform(15, 24),
            }
        )
    else:  # strata
        outer = rng.uniform(118, 126)
        design.update(
            {
                "radius": outer,
                "r2": outer * rng.uniform(0.76, 0.80),
                "r3": outer * rng.uniform(0.55, 0.59),
                "cy": rng.uniform(224, 232),
                "widths": [
                    value * rng.uniform(0.92, 1.08)
                    for value in {
                        "minimal": [9, 7, 5],
                        "geometric": [25, 18, 12],
                        "editorial": [10, 8, 6],
                        "organic": [30, 22, 14],
                    }[style]
                ],
                "sun_r": rng.uniform(19, 25),
                "sun_dx": rng.uniform(-9, 9),
            }
        )
    return design


def _motif_orbit(design: dict[str, Any], scheme: Scheme) -> str:
    start = float(design["start"])
    gap_outer = float(design["gap_outer"])
    gap_inner = float(design["gap_inner"])
    r_outer = float(design["r_outer"])
    r_mid = float(design["r_mid"])
    disc_r = float(design["disc_r"])
    dot_r = float(design["dot_r"])
    stroke = float(design["stroke"])
    cap = design["cap"]
    outer_span = 360.0 - gap_outer
    inner_start = start + float(design["offset"])
    inner_span = 360.0 - gap_inner
    outer_d = _arc_path(150, 150, r_outer, start, start + outer_span)
    inner_d = _arc_path(150, 150, r_mid, inner_start, inner_start + inner_span)
    dot_angle = math.radians(start + outer_span + gap_outer / 2.0)
    dot_x = 150 + r_outer * math.cos(dot_angle)
    dot_y = 150 + r_outer * math.sin(dot_angle)
    return "".join(
        [
            f'<path d="{outer_d}" fill="none" stroke="{scheme.c1}" stroke-width="{_n(stroke)}" stroke-linecap="{cap}"/>',
            f'<path d="{inner_d}" fill="none" stroke="{scheme.c2}" stroke-width="{_n(stroke * 0.72)}" stroke-linecap="{cap}"/>',
            f'<circle cx="150" cy="150" r="{_n(disc_r)}" fill="{scheme.c3}"/>',
            f'<circle cx="150" cy="150" r="{_n(disc_r * 0.42)}" fill="{scheme.bg}"/>',
            f'<circle cx="150" cy="150" r="{_n(disc_r * 0.17)}" fill="{scheme.c1}"/>',
            f'<circle cx="{_n(dot_x)}" cy="{_n(dot_y)}" r="{_n(dot_r)}" fill="{scheme.c2}"/>',
        ]
    )


def _motif_bloom(design: dict[str, Any], scheme: Scheme) -> str:
    n = int(design["petals"])
    shape = design["petal_shape"]
    rotation = float(design["petal_rotation"])
    accents = int(design["accents"])
    offset = int(design["accent_offset"])
    center_r = float(design["center_r"])
    paths = {
        "leaf": "M150 150 C108 106 111 53 150 22 C189 53 192 106 150 150 Z",
        "shard": "M150 150 L150 20 L188 122 Z",
        "arch": "M150 150 L118 150 L118 64 Q118 24 150 24 Q182 24 182 64 L182 150 Z",
    }
    accent_indices = {(offset + i * n // accents) % n for i in range(accents)} if accents > 0 else set()
    parts: list[str] = []
    for index in range(n):
        angle = rotation + index * 360.0 / n
        fill = scheme.c2 if index in accent_indices else scheme.c1
        parts.append(
            f'<g transform="rotate({_n(angle)} 150 150)"><path d="{paths[shape]}" fill="{fill}"/></g>'
        )
    parts.append(f'<circle cx="150" cy="150" r="{_n(center_r)}" fill="{scheme.bg}"/>')
    parts.append(f'<circle cx="150" cy="150" r="{_n(center_r * 0.42)}" fill="{scheme.c3}"/>')
    return "".join(parts)


def _motif_prism(design: dict[str, Any], scheme: Scheme) -> str:
    sides = int(design["sides"])
    radius = float(design["radius"])
    rotation = float(design["rotation"])
    cx = 150.0 + float(design["center_dx"])
    cy = 150.0 + float(design["center_dy"])
    outer = _regular_polygon(150, 150, radius, sides, -90 + rotation)
    cycle = [scheme.c1, scheme.c2, scheme.c3, scheme.c2] if sides == 4 else [
        scheme.c1, scheme.c2, scheme.c3, scheme.c1, scheme.c2, scheme.c3
    ]
    offset = int(design["color_offset"])
    parts: list[str] = []
    for index in range(sides):
        p = outer[index]
        q = outer[(index + 1) % sides]
        fill = cycle[(index + offset) % len(cycle)]
        parts.append(
            f'<polygon points="{_points([p, q, (cx, cy)])}" fill="{fill}" '
            f'stroke="{scheme.bg}" stroke-width="3" stroke-linejoin="round"/>'
        )
    hole = _regular_polygon(150, 150, float(design["hole_radius"]), 4, 45 + float(design["hole_rotation"]))
    parts.append(
        f'<polygon points="{_points(hole)}" fill="{scheme.bg}" '
        f'stroke="{scheme.c2}" stroke-width="2.4" stroke-linejoin="round"/>'
    )
    gem = _regular_polygon(150, 150, float(design["gem_radius"]), 4, 45)
    parts.append(f'<polygon points="{_points(gem)}" fill="{scheme.c3}"/>')
    return "".join(parts)


def _wave_path(y: float, amplitude: float, direction: float) -> str:
    return (
        f"M 24 {_n(y)} C 72 {_n(y - amplitude * direction)}, 104 {_n(y + amplitude * direction)}, "
        f"150 {_n(y)} S 228 {_n(y - amplitude * direction)}, 276 {_n(y)}"
    )


def _motif_current(design: dict[str, Any], scheme: Scheme) -> str:
    flip = float(design["flip"])
    amp = float(design["amp"])
    top = float(design["top_y"])
    gap = float(design["band_gap"])
    widths = [float(value) for value in design["widths"]]
    cap = design["cap"]
    colors = [scheme.c1, scheme.c2, scheme.c3]
    parts = [
        f'<circle cx="{_n(design["sun_x"])}" cy="{_n(design["sun_y"])}" '
        f'r="{_n(design["sun_r"])}" fill="{scheme.c2}"/>'
    ]
    for index in range(3):
        y = top + index * gap
        parts.append(
            f'<path d="{_wave_path(y, amp, flip)}" fill="none" stroke="{colors[index]}" '
            f'stroke-width="{_n(widths[index])}" stroke-linecap="{cap}"/>'
        )
    return "".join(parts)


def _motif_strata(design: dict[str, Any], scheme: Scheme) -> str:
    radius = float(design["radius"])
    r2 = float(design["r2"])
    r3 = float(design["r3"])
    cy = float(design["cy"])
    widths = [float(value) for value in design["widths"]]
    sun_r = float(design["sun_r"])
    sun_x = 150.0 + float(design["sun_dx"])
    sun_y = cy - r3 + widths[2] / 2.0 + 8.0 + sun_r
    parts = [
        f'<path d="{_arc_path(150, cy, radius, 180, 360)}" fill="none" stroke="{scheme.c1}" '
        f'stroke-width="{_n(widths[0])}" stroke-linecap="round"/>',
        f'<path d="{_arc_path(150, cy, r2, 180, 360)}" fill="none" stroke="{scheme.c2}" '
        f'stroke-width="{_n(widths[1])}" stroke-linecap="round"/>',
        f'<path d="{_arc_path(150, cy, r3, 180, 360)}" fill="none" stroke="{scheme.c3}" '
        f'stroke-width="{_n(widths[2])}" stroke-linecap="round"/>',
        f'<circle cx="{_n(sun_x)}" cy="{_n(sun_y)}" r="{_n(sun_r)}" fill="{scheme.c2}"/>',
        _line(150 - radius - 12, cy + widths[0] * 0.65, 150 + radius + 12, cy + widths[0] * 0.65, scheme.c1, widths[0] * 0.55),
    ]
    return "".join(parts)


def _abstract_motif(ctx: BrandContext, design: dict[str, Any], scheme: Scheme) -> str:
    motif = design["motif"]
    if motif == "orbit":
        return _motif_orbit(design, scheme)
    if motif == "bloom":
        return _motif_bloom(design, scheme)
    if motif == "prism":
        return _motif_prism(design, scheme)
    if motif == "current":
        return _motif_current(design, scheme)
    if motif == "strata":
        return _motif_strata(design, scheme)
    raise ValueError(f"unknown abstract motif: {motif}")


def _placed_abstract(
    ctx: BrandContext,
    design: dict[str, Any],
    scheme: Scheme,
    x: float,
    y: float,
    size: float,
) -> str:
    return (
        f'<g transform="translate({_n(x)} {_n(y)}) scale({_n(size / 300.0)})">'
        f"{_abstract_motif(ctx, design, scheme)}</g>"
    )


def _render_abstract_art(
    ctx: BrandContext,
    design: dict[str, Any],
    variant: str,
    scheme: Scheme,
) -> str:
    def draw_mark(x: float, y: float, size: float, local_scheme: Scheme) -> str:
        return _placed_abstract(ctx, design, local_scheme, x, y, size)

    return _render_lockup(
        ctx,
        scheme,
        design,
        draw_mark,
        base_size=float(design["name_base"]),
        mark_size=float(design["mark_size"]),
        gap=62.0,
    )


def _render_abstract_icon(ctx: BrandContext, design: dict[str, Any]) -> str:
    scheme = _scheme(ctx, "icon")
    return "".join(
        [
            f'<rect width="720" height="720" fill="{scheme.bg}"/>',
            f'<rect x="30" y="30" width="660" height="660" rx="132" fill="none" '
            f'stroke="{scheme.fg}" stroke-opacity="0.28" stroke-width="3"/>',
            f'<g transform="translate(90 90) scale(1.8)">{_abstract_motif(ctx, design, scheme)}</g>',
        ]
    )


# The remaining families, mockups and orchestration are appended below.

# ---------------------------------------------------------------------------
# Family 1 — geometric monogram / lettermark / Chinese seal
# ---------------------------------------------------------------------------

MONOGRAM_FRAME_POOLS: dict[str, list[str]] = {
    "minimal": ["circle", "squircle", "hex"],
    "geometric": ["hex", "notch", "squircle"],
    "editorial": ["circle", "arch", "notch", "squircle"],
    "organic": ["arch", "circle", "squircle"],
}


def _frame_shape(
    frame: str,
    x: float,
    y: float,
    size: float,
    fill: str,
    *,
    stroke: str = "none",
    stroke_width: float = 0.0,
    stroke_opacity: float = 1.0,
) -> str:
    """One geometric frame, described once for tiles and their inner borders."""

    cx, cy = x + size / 2.0, y + size / 2.0
    common = (
        f'fill="{fill}" stroke="{stroke}" stroke-width="{_n(stroke_width)}" '
        f'stroke-opacity="{_n(stroke_opacity)}"'
    )
    if frame == "circle":
        return f'<circle cx="{_n(cx)}" cy="{_n(cy)}" r="{_n(size / 2.0)}" {common}/>'
    if frame == "squircle":
        return (
            f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(size)}" height="{_n(size)}" '
            f'rx="{_n(size * 0.215)}" {common}/>'
        )
    if frame == "hex":
        points = _regular_polygon(cx, cy, size * 0.5, 6, -90)
        return (
            f'<polygon points="{_points(points)}" {common} '
            f'stroke-linejoin="round"/>'
        )
    if frame == "arch":
        r = size / 2.0
        path = (
            f"M {_n(x)} {_n(y + size)} L {_n(x)} {_n(y + r)} "
            f"A {_n(r)} {_n(r)} 0 0 1 {_n(x + size)} {_n(y + r)} "
            f"L {_n(x + size)} {_n(y + size)} Z"
        )
        return f'<path d="{path}" {common} stroke-linejoin="round"/>'
    if frame == "notch":
        cut = size * 0.14
        path = (
            f"M {_n(x + cut)} {_n(y)} H {_n(x + size - cut)} "
            f"L {_n(x + size)} {_n(y + cut)} V {_n(y + size - cut)} "
            f"L {_n(x + size - cut)} {_n(y + size)} H {_n(x + cut)} "
            f"L {_n(x)} {_n(y + size - cut)} V {_n(y + cut)} Z"
        )
        return f'<path d="{path}" {common} stroke-linejoin="round"/>'
    raise ValueError(f"unknown frame: {frame}")


def _make_monogram(ctx: BrandContext, rng: random.Random) -> dict[str, Any]:
    style = ctx.style
    stacked = (
        len(ctx.name) > 14
        or (len(ctx.name) > 9 and rng.random() < 0.3)
        or rng.random() < 0.24
    )
    ornaments = {
        "minimal": ["none", "bar"],
        "geometric": ["bar", "dots"],
        "editorial": ["bar", "dots", "none"],
        "organic": ["dots", "bar", "none"],
    }[style]
    return {
        "glyph": ctx.monogram,
        "frame": rng.choice(MONOGRAM_FRAME_POOLS[style]),
        "ornament": rng.choice(ornaments),
        "glyph_scale": rng.uniform(0.95, 1.04),
        "glyph_weight": int({"minimal": 700, "geometric": 800, "editorial": 700, "organic": 600}[style]),
        "layout": "stacked" if stacked else "horizontal",
        "tracking": _style_tracking(rng, style, cjk=ctx.is_cjk),
        "weight": _style_weight(rng, style),
        "name_base": float({"minimal": 88, "geometric": 92, "editorial": 94, "organic": 90}[style]),
        "mark_size": float(rng.choice([256, 266, 276])),
    }


def _draw_monogram_mark(
    ctx: BrandContext,
    design: dict[str, Any],
    scheme: Scheme,
    x: float,
    y: float,
    size: float,
    *,
    icon: bool = False,
) -> str:
    glyph = str(design.get("glyph") or ctx.monogram)
    seal = _has_cjk(glyph)
    frame = design["frame"]
    ornament = design.get("ornament", "none")
    scale = float(design.get("glyph_scale", 1.0))
    if icon:
        tile = scheme.fg
        ink = scheme.bg
    else:
        tile = scheme.c1
        ink = _best_from(
            tile,
            [
                "#FFFDF8",
                scheme.fg,
                ctx.palette["semantic"]["ink"],
                ctx.palette["semantic"]["paper"],
            ],
        )
    border_width = {
        "minimal": 2.4,
        "geometric": 4.2,
        "editorial": 2.8,
        "organic": 3.6,
    }[ctx.style]
    inset = size * 0.055
    parts = [
        _frame_shape(frame, x, y, size, tile),
        _frame_shape(
            frame,
            x + inset,
            y + inset,
            size - inset * 2,
            "none",
            stroke=ink,
            stroke_width=border_width,
            stroke_opacity=0.5,
        ),
    ]
    # The glyph is XHTML text so that CJK names and unusual Latin names stay
    # legible without shipping a font. Everything user-controlled is escaped.
    if len(glyph) == 1:
        glyph_size = size * (0.66 if seal else 0.70) * scale
    else:
        glyph_size = size * 0.57 * scale
    has_ornament = ornament in ("bar", "dots")
    glyph_center_y = y + size * (0.44 if has_ornament else 0.50)
    glyph_tracking = 0.0 if seal else (-0.04 if len(glyph) > 1 else 0.0)
    parts.append(
        _text(
            x + size / 2.0,
            glyph_center_y,
            glyph,
            glyph_size,
            ink,
            ctx.display_stack,
            int(design.get("glyph_weight", 700)),
            anchor="middle",
            tracking=glyph_tracking,
            extra='dominant-baseline="central"',
        )
    )
    ornament_y = y + size * 0.835
    if ornament == "bar":
        bar_width = size * 0.17
        bar_height = max(3.0, size * 0.022)
        parts.append(
            f'<rect x="{_n(x + size / 2.0 - bar_width / 2.0)}" y="{_n(ornament_y - bar_height / 2.0)}" '
            f'width="{_n(bar_width)}" height="{_n(bar_height)}" rx="{_n(bar_height / 2.0)}" '
            f'fill="{ink}" fill-opacity="0.78"/>'
        )
    elif ornament == "dots":
        for dx in (-0.06, 0.0, 0.06):
            parts.append(
                f'<circle cx="{_n(x + size / 2.0 + size * dx)}" cy="{_n(ornament_y)}" '
                f'r="{_n(size * 0.016)}" fill="{ink}" fill-opacity="0.78"/>'
            )
    return "".join(parts)


def _render_monogram_art(
    ctx: BrandContext,
    design: dict[str, Any],
    variant: str,
    scheme: Scheme,
) -> str:
    def draw_mark(x: float, y: float, size: float, local_scheme: Scheme) -> str:
        return _draw_monogram_mark(ctx, design, local_scheme, x, y, size)

    return _render_lockup(
        ctx,
        scheme,
        design,
        draw_mark,
        base_size=float(design["name_base"]),
        mark_size=float(design["mark_size"]),
        gap=64.0,
    )


def _render_monogram_icon(ctx: BrandContext, design: dict[str, Any]) -> str:
    scheme = _scheme(ctx, "icon")
    return "".join(
        [
            f'<rect width="720" height="720" fill="{scheme.bg}"/>',
            f'<rect x="30" y="30" width="660" height="660" rx="132" fill="none" '
            f'stroke="{scheme.fg}" stroke-opacity="0.28" stroke-width="3"/>',
            _draw_monogram_mark(ctx, design, scheme, 120, 120, 480, icon=True),
        ]
    )


# ---------------------------------------------------------------------------
# Family 3 — emblem / crest / arched label
# ---------------------------------------------------------------------------

EMBLEM_SHAPE_POOLS: dict[str, list[str]] = {
    "minimal": ["stamp", "arch", "crest"],
    "geometric": ["crest", "arch", "stamp"],
    "editorial": ["stamp", "arch", "crest"],
    "organic": ["stamp", "arch", "crest"],
}

EMBLEM_SYMBOL_POOLS: dict[str, list[str]] = {
    "minimal": ["spark", "sun", "gem", "loom"],
    "geometric": ["gem", "peak", "spark", "loom"],
    "editorial": ["leaf", "sun", "peak", "spark"],
    "organic": ["leaf", "sun", "wave", "peak"],
}


def _make_emblem(ctx: BrandContext, rng: random.Random) -> dict[str, Any]:
    shape_pool = EMBLEM_SHAPE_POOLS[ctx.style]
    if len(ctx.name) > 16 or len(ctx.tagline_display) > 46:
        shape_pool = [shape for shape in shape_pool if shape != "stamp"]
        if not shape_pool:
            shape_pool = ["crest", "arch"]
    shape = rng.choice(shape_pool)
    symbol = rng.choice(EMBLEM_SYMBOL_POOLS[ctx.style])
    symbol_rot = 0.0 if symbol == "sun" else float(rng.choice([-8, 0, 0, 8]))
    return {
        "shape": shape,
        "symbol": symbol,
        "symbol_variant": rng.randrange(3),
        "symbol_rot": symbol_rot,
        "ring_style": rng.choice(["dots", "double", "solid"]),
    }


def _emblem_symbol(
    design: dict[str, Any],
    x: float,
    y: float,
    size: float,
    main: str,
    trim: str,
) -> str:
    """A small pictogram drawn in a 200×200 box, wrapped with placement/rotation."""

    kind = design["symbol"]
    variant = int(design.get("symbol_variant", 0)) % 3
    rotation = float(design.get("symbol_rot", 0.0))
    parts: list[str] = []

    if kind == "spark":
        waist = [22, 30, 38][variant]
        star = (
            f"M 100 8 Q {100 + waist} {100 - waist} 192 100 "
            f"Q {100 + waist} {100 + waist} 100 192 "
            f"Q {100 - waist} {100 + waist} 8 100 "
            f"Q {100 - waist} {100 - waist} 100 8 Z"
        )
        parts.append(
            f'<circle cx="100" cy="100" r="86" fill="none" stroke="{main}" '
            f'stroke-width="2.4" stroke-opacity="0.25"/>'
        )
        parts.append(f'<path d="{star}" fill="{main}"/>')
        parts.append(f'<circle cx="100" cy="100" r="{_n(12 + variant * 2)}" fill="{trim}"/>')
        if variant != 1:
            parts.append(f'<circle cx="166" cy="34" r="{_n(7 - variant)}" fill="{trim}"/>')
    elif kind == "leaf":
        parts.append(
            f'<path d="M100 178 C32 150 28 62 100 14 C172 62 168 150 100 178 Z" fill="{main}"/>'
        )
        parts.append(
            f'<path d="M100 24 C96 72 96 122 100 170" fill="none" stroke="{trim}" '
            f'stroke-width="4.4" stroke-linecap="round"/>'
        )
        parts.append(
            f'<path d="M99 74 L71 54 M100 106 L131 84" fill="none" stroke="{trim}" '
            f'stroke-width="4.2" stroke-linecap="round"/>'
        )
        if variant == 2:
            parts.append(f'<circle cx="158" cy="42" r="9" fill="{trim}"/>')
    elif kind == "sun":
        rays = [10, 12, 8][variant]
        for index in range(rays):
            angle = index * 360.0 / rays
            inner = 50.0
            outer = 86.0 if index % 2 == 0 else 73.0
            parts.append(
                f'<g transform="rotate({_n(angle)} 100 100)">'
                f'<line x1="100" y1="{_n(100 - inner)}" x2="100" y2="{_n(100 - outer)}" '
                f'stroke="{main if index % 2 == 0 else trim}" stroke-width="{6 if index % 2 == 0 else 5}" '
                f'stroke-linecap="round"/></g>'
            )
        parts.append(f'<circle cx="100" cy="100" r="34" fill="{main}"/>')
        parts.append(
            f'<circle cx="100" cy="100" r="24" fill="none" stroke="{trim}" stroke-width="3.4"/>'
        )
    elif kind == "peak":
        parts.append(f'<circle cx="160" cy="46" r="15" fill="{trim}"/>')
        parts.append(
            f'<path d="M10 160 L72 56 L104 104 L136 44 L192 160 Z" fill="{main}" '
            f'stroke-linejoin="round"/>'
        )
        parts.append(
            f'<path d="M72 56 L90 84 L79 80 L72 91 L64 79 L53 88 Z" fill="{trim}"/>'
        )
        parts.append(
            f'<path d="M136 44 L154 72 L144 68 L136 80 L128 68 L118 72 Z" fill="{trim}"/>'
        )
        parts.append(_line(12, 170, 188, 170, trim, 4, opacity=0.85))
    elif kind == "wave":
        amplitude = [20, 26, 32][variant]
        parts.append(f'<circle cx="158" cy="34" r="14" fill="{trim}"/>')
        parts.append(
            f'<path d="M14 84 C 46 {_n(84 - amplitude)} 72 {_n(84 + amplitude)} 100 84 '
            f'S 154 {_n(84 - amplitude)} 186 84" fill="none" '
            f'stroke="{main}" stroke-width="17" stroke-linecap="round"/>'
        )
        parts.append(
            f'<path d="M14 126 C 46 {_n(126 + amplitude)} 72 {_n(126 - amplitude)} 100 126 '
            f'S 154 {_n(126 + amplitude)} 186 126" fill="none" '
            f'stroke="{trim}" stroke-width="11" stroke-linecap="round"/>'
        )
        parts.append(
            f'<path d="M28 160 C 52 {_n(160 - amplitude * 0.6)} 74 {_n(160 + amplitude * 0.6)} 100 160 '
            f'S 148 {_n(160 - amplitude * 0.6)} 172 160" fill="none" stroke="{main}" '
            f'stroke-width="5" stroke-linecap="round" stroke-opacity="0.62"/>'
        )
    elif kind == "gem":
        parts.append(
            f'<polygon points="100,10 182,82 100,190 18,82" fill="{main}" '
            f'stroke-linejoin="round"/>'
        )
        if variant == 0:
            parts.append(f'<polygon points="100,10 140,82 60,82" fill="{trim}" fill-opacity="0.9"/>')
        elif variant == 1:
            parts.append(f'<polygon points="18,82 182,82 100,190" fill="{trim}" fill-opacity="0.35"/>')
        else:
            parts.append(f'<polygon points="100,10 182,82 100,190" fill="{trim}" fill-opacity="0.32"/>')
        parts.append(
            f'<path d="M18 82 H182 M100 10 L60 82 L100 190 L140 82" fill="none" '
            f'stroke="{trim}" stroke-width="3.8" stroke-linejoin="round"/>'
        )
    elif kind == "loom":
        parts.append(f'<rect x="20" y="72" width="160" height="56" rx="28" fill="{main}"/>')
        parts.append(f'<rect x="72" y="20" width="56" height="160" rx="28" fill="{trim}"/>')
        if variant == 1:
            parts.append(f'<rect x="82" y="82" width="36" height="36" rx="8" fill="{main}" transform="rotate(45 100 100)"/>')
        elif variant == 2:
            parts.append(f'<circle cx="100" cy="100" r="22" fill="{main}"/>')
            parts.append(f'<circle cx="100" cy="100" r="8" fill="{trim}"/>')
        else:
            parts.append(f'<circle cx="100" cy="100" r="18" fill="{main}"/>')
    else:
        raise ValueError(f"unknown emblem symbol: {kind}")

    inner = f'<g transform="rotate({_n(rotation)} 100 100)">{"".join(parts)}</g>'
    return (
        f'<g transform="translate({_n(x)} {_n(y)}) scale({_n(size / 200.0)})">{inner}</g>'
    )


def _emblem_colors(ctx: BrandContext, variant: str) -> tuple[Scheme, str, str, str]:
    scheme = _scheme(ctx, variant)
    sem = ctx.palette["semantic"]
    if variant == "icon":
        fill = scheme.fg
        ink = scheme.bg
        trim = ensure_contrast(sem["accent"], fill, 3.0)
    else:
        fill = scheme.c1
        ink = _best_from(fill, ["#FFFDF8", sem["ink"], sem["paper"], scheme.fg])
        trim = ensure_contrast(sem["accent"], fill, 3.0)
    return scheme, fill, ink, trim


def _arc_text(
    path_id: str,
    text: str,
    font_size: float,
    fill: str,
    family: str,
    weight: int,
    tracking: float,
) -> str:
    return (
        f'<text font-family="{_esc(family)}" font-size="{_n(font_size)}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="middle" '
        f'letter-spacing="{_n(font_size * tracking)}">'
        f'<textPath href="#{path_id}" startOffset="50%">{_esc(text)}</textPath></text>'
    )


def _emblem_local(
    ctx: BrandContext,
    design: dict[str, Any],
    fill: str,
    ink: str,
    trim: str,
    *,
    show_text: bool,
) -> tuple[int, int, str]:
    """Return ``(width, height, markup)`` for a badge in its local coordinates."""

    shape = design["shape"]
    display = ctx.display_stack
    body = ctx.body_stack

    if shape == "stamp":
        width = height = 600
        parts: list[str] = []
        if show_text:
            top_arc = _arc_path(300, 300, 207, 204, 336)
            bottom_arc = _arc_path(300, 300, 203, 160, 20, sweep=0)
            parts.append(
                f'<defs><path id="blEmblemTop" d="{top_arc}"/>'
                f'<path id="blEmblemBottom" d="{bottom_arc}"/></defs>'
            )
        parts.append(f'<circle cx="300" cy="300" r="286" fill="{fill}"/>')
        parts.append(
            f'<circle cx="300" cy="300" r="262" fill="none" stroke="{ink}" '
            f'stroke-width="4" stroke-opacity="0.86"/>'
        )
        ring_style = design.get("ring_style", "dots")
        if ring_style == "dots":
            parts.append(
                f'<circle cx="300" cy="300" r="244" fill="none" stroke="{ink}" '
                f'stroke-width="2.4" stroke-opacity="0.58" stroke-dasharray="0.5 13" '
                f'stroke-linecap="round"/>'
            )
        elif ring_style == "double":
            parts.append(
                f'<circle cx="300" cy="300" r="246" fill="none" stroke="{ink}" '
                f'stroke-width="2.2" stroke-opacity="0.5"/>'
            )
            parts.append(
                f'<circle cx="300" cy="300" r="238" fill="none" stroke="{ink}" '
                f'stroke-width="1.4" stroke-opacity="0.4"/>'
            )
        if show_text:
            name_size = _fit_size(ctx.name, 430, 56, tracking=0.07, minimum=7)
            tag_size = _fit_size(ctx.tagline_display, 410, 25, tracking=0.075, minimum=6)
            parts.append(_arc_text("blEmblemTop", ctx.name, name_size, ink, display, 700, 0.07))
            parts.append(
                _arc_text("blEmblemBottom", ctx.tagline_display, tag_size, ink, body, 600, 0.075)
            )
            symbol_size = 180.0
            symbol_x = symbol_y = 210.0
            parts.append(_emblem_symbol(design, symbol_x, symbol_y, symbol_size, ink, trim))
            parts.append(_star4(166, 300, 13, ink, 0.8))
            parts.append(_star4(434, 300, 13, ink, 0.8))
            parts.append(
                _text(300, 444, "EST. 2026", 16.5, ink, body, 600, anchor="middle", tracking=0.2, extra='fill-opacity="0.72"')
            )
        else:
            parts.append(_emblem_symbol(design, 204, 204, 192, ink, trim))
            parts.append(_star4(168, 300, 11, ink, 0.78))
            parts.append(_star4(432, 300, 11, ink, 0.78))
        return width, height, "".join(parts)

    if shape == "crest":
        width, height = 420, 520
        parts = [
            f'<path d="M210 18 L394 72 L394 270 C394 366 326 436 210 498 '
            f'C94 436 26 366 26 270 L26 72 Z" fill="{fill}" stroke-linejoin="round"/>',
            f'<path d="M210 42 L374 89 L374 270 C374 352 316 416 210 474 '
            f'C104 416 46 352 46 270 L46 89 Z" fill="none" stroke="{ink}" '
            f'stroke-width="3.4" stroke-opacity="0.68" stroke-linejoin="round"/>',
        ]
        if show_text:
            name_size = _fit_size(ctx.name, 294, 43, tracking=0.04, minimum=7)
            tag_size, tag_lines = _fit_wrapped(ctx.tagline_display, 300, 22, 2, tracking=0.025, min_size=5)
            parts.append(_text(210, 148, ctx.name, name_size, ink, display, 700, anchor="middle", tracking=0.04))
            parts.append(_line(118, 172, 302, 172, trim, 2.6, opacity=0.92))
            parts.append(_emblem_symbol(design, 148, 196, 124, ink, trim))
            tag_top = 350.0
            tag_line_height = tag_size * 1.28
            for index, line in enumerate(tag_lines):
                baseline = tag_top + 0.72 * tag_size + index * tag_line_height
                parts.append(_text(210, baseline, line, tag_size, ink, body, 600, anchor="middle", tracking=0.025))
            parts.append(_text(210, 432, "EST. 2026", 14, ink, body, 600, anchor="middle", tracking=0.18, extra='fill-opacity="0.72"'))
        else:
            parts.append(_star4(210, 100, 17, trim))
            parts.append(_line(176, 128, 244, 128, trim, 3, opacity=0.84))
            parts.append(_emblem_symbol(design, 124, 166, 172, ink, trim))
            parts.append(_line(160, 392, 260, 392, trim, 3, opacity=0.8))
            parts.append(f'<circle cx="210" cy="414" r="5" fill="{trim}"/>')
        return width, height, "".join(parts)

    if shape == "arch":
        width, height = 400, 520
        parts = [
            f'<path d="M40 498 Q16 498 16 474 L16 190 A184 184 0 0 1 384 190 '
            f'L384 474 Q384 498 360 498 Z" fill="{fill}" stroke-linejoin="round"/>',
            f'<path d="M48 480 Q34 480 34 466 L34 190 A166 166 0 0 1 366 190 '
            f'L366 466 Q366 480 352 480 Z" fill="none" stroke="{ink}" '
            f'stroke-width="3.2" stroke-opacity="0.68" stroke-linejoin="round"/>',
        ]
        if show_text:
            name_size = _fit_size(ctx.name, 272, 40, tracking=0.04, minimum=7)
            tag_size, tag_lines = _fit_wrapped(ctx.tagline_display, 282, 22, 2, tracking=0.025, min_size=5)
            parts.append(_text(200, 158, ctx.name, name_size, ink, display, 700, anchor="middle", tracking=0.04))
            parts.append(_line(122, 183, 278, 183, trim, 2.6, opacity=0.92))
            parts.append(_emblem_symbol(design, 138, 198, 124, ink, trim))
            tag_top = 350.0
            tag_line_height = tag_size * 1.28
            for index, line in enumerate(tag_lines):
                baseline = tag_top + 0.72 * tag_size + index * tag_line_height
                parts.append(_text(200, baseline, line, tag_size, ink, body, 600, anchor="middle", tracking=0.025))
            parts.append(_text(200, 432, "EST. 2026", 14, ink, body, 600, anchor="middle", tracking=0.18, extra='fill-opacity="0.72"'))
        else:
            parts.append(_star4(200, 88, 16, trim))
            parts.append(_line(162, 116, 238, 116, trim, 3, opacity=0.84))
            parts.append(_emblem_symbol(design, 116, 164, 168, ink, trim))
            parts.append(_line(150, 378, 250, 378, trim, 3, opacity=0.8))
            parts.append(f'<circle cx="200" cy="400" r="5" fill="{trim}"/>')
        return width, height, "".join(parts)

    raise ValueError(f"unknown emblem shape: {shape}")


def _emblem_placement(shape: str, *, icon: bool) -> tuple[float, float, float]:
    if icon:
        if shape == "stamp":
            return 60.0, 60.0, 1.0
        return (137.0 if shape == "crest" else 148.0), 84.0, 1.06
    if shape == "stamp":
        return 276.0, 36.0, 1.08
    return (339.6 if shape == "crest" else 352.0), 37.6, 1.24


def _render_emblem_art(
    ctx: BrandContext,
    design: dict[str, Any],
    variant: str,
) -> str:
    _scheme_obj, fill, ink, trim = _emblem_colors(ctx, variant)
    width, height, local = _emblem_local(ctx, design, fill, ink, trim, show_text=True)
    x, y, scale = _emblem_placement(design["shape"], icon=False)
    return (
        f'<g transform="translate({_n(x)} {_n(y)}) scale({_n(scale)})" '
        f'data-badge="{design["shape"]}">{local}</g>'
    )


def _render_emblem_icon(ctx: BrandContext, design: dict[str, Any]) -> str:
    scheme = _scheme(ctx, "icon")
    _scheme_obj, fill, ink, trim = _emblem_colors(ctx, "icon")
    _width, _height, local = _emblem_local(ctx, design, fill, ink, trim, show_text=False)
    x, y, scale = _emblem_placement(design["shape"], icon=True)
    return "".join(
        [
            f'<rect width="720" height="720" fill="{scheme.bg}"/>',
            f'<rect x="30" y="30" width="660" height="660" rx="132" fill="none" '
            f'stroke="{scheme.fg}" stroke-opacity="0.26" stroke-width="3"/>',
            f'<g transform="translate({_n(x)} {_n(y)}) scale({_n(scale)})">{local}</g>',
        ]
    )


# ---------------------------------------------------------------------------
# Family 4 — typographic wordmark
# ---------------------------------------------------------------------------


def _wordmark_can_split(text: str) -> bool:
    if " " in text.strip():
        return True
    chars = [char for char in text if not char.isspace()]
    return len(chars) >= 4 and _has_cjk(text)


def _apply_case(text: str, mode: str) -> str:
    if mode == "upper":
        return text.upper()
    if mode == "lower":
        return text.lower()
    return text


def _split_wordmark_lines(text: str, two_lines: bool) -> list[str]:
    text = text.strip()
    if not two_lines:
        return [text]
    if " " in text:
        words = text.split()
        if len(words) < 2:
            return [text]
        best_split = 1
        best_delta = float("inf")
        for index in range(1, len(words)):
            left = " ".join(words[:index])
            right = " ".join(words[index:])
            delta = abs(_text_units(left) - _text_units(right))
            if delta < best_delta:
                best_delta, best_split = delta, index
        return [" ".join(words[:best_split]), " ".join(words[best_split:])]
    chars = list(text)
    if len(chars) >= 4:
        middle = len(chars) // 2
        return ["".join(chars[:middle]), "".join(chars[middle:])]
    return [text]


def _make_wordmark(ctx: BrandContext, rng: random.Random) -> dict[str, Any]:
    style = ctx.style
    can_split = _wordmark_can_split(ctx.name)
    two_lines = bool(can_split and (len(ctx.name) > 13 or rng.random() < 0.42))
    case_pool = {
        "minimal": ["as-is", "upper", "as-is"],
        "geometric": ["upper", "upper", "as-is"],
        "editorial": ["as-is", "upper", "as-is"],
        "organic": ["as-is", "lower", "as-is"],
    }[style]
    case_mode = rng.choice(case_pool)
    if not re.search(r"[A-Za-z]", ctx.name):
        case_mode = "as-is"
    if ctx.is_cjk:
        tracking = float(rng.choice([0.06, 0.08, 0.10, 0.12]))
    else:
        tracking = float(
            rng.choice(
                {
                    "minimal": [0.0, 0.02, 0.04],
                    "geometric": [0.02, 0.04, 0.06],
                    "editorial": [0.0, 0.01, 0.02],
                    "organic": [0.0, 0.015, 0.03],
                }[style]
            )
        )
    weight = _style_weight(rng, style)
    align = rng.choice(
        {
            "minimal": ["center", "center", "left"],
            "geometric": ["center", "center"],
            "editorial": ["center", "left"],
            "organic": ["center", "left"],
        }[style]
    )
    device = rng.choice(
        {
            "minimal": ["underline", "dot", "thin-rules"],
            "geometric": ["bracket", "block", "frame"],
            "editorial": ["frame", "rule", "double-rule"],
            "organic": ["arc", "dot", "underline"],
        }[style]
    )
    ornaments = {
        "minimal": ["none", "bar"],
        "geometric": ["bar", "dots"],
        "editorial": ["bar", "dots", "none"],
        "organic": ["dots", "bar", "none"],
    }[style]
    icon_design = {
        "glyph": ctx.monogram,
        "frame": rng.choice(MONOGRAM_FRAME_POOLS[style]),
        "ornament": rng.choice(ornaments),
        "glyph_scale": rng.uniform(0.95, 1.04),
        "glyph_weight": int(
            {"minimal": 700, "geometric": 800, "editorial": 700, "organic": 600}[style]
        ),
    }
    return {
        "two_lines": two_lines,
        "case_mode": case_mode,
        "tracking": tracking,
        "weight": weight,
        "align": align,
        "device": device,
        "name_base_one": float(
            {"minimal": 158, "geometric": 156, "editorial": 162, "organic": 158}[style]
        ),
        "name_base_two": float(
            {"minimal": 138, "geometric": 136, "editorial": 142, "organic": 138}[style]
        ),
        "icon": icon_design,
    }


def _wordmark_device(
    ctx: BrandContext,
    design: dict[str, Any],
    scheme: Scheme,
    device: str,
    left: float,
    right: float,
    top: float,
    bottom: float,
    max_width: float,
    *,
    align: str,
    font_size: float,
) -> str:
    """Geometric furniture placed around (never over) the set wordmark."""

    style = ctx.style
    center_x = (left + right) / 2.0
    c1, c2, c3 = scheme.c1, scheme.c2, scheme.c3
    parts: list[str] = []

    if device == "underline":
        if align == "left":
            x1 = left + 4.0
            x2 = x1 + min(max_width * 0.26, 190.0)
        else:
            half = min(max_width * 0.18, 145.0)
            x1, x2 = center_x - half, center_x + half
        y = bottom + 34.0
        stroke = {"minimal": 8.0, "geometric": 13.0, "organic": 11.0, "editorial": 8.0}[style]
        parts.append(_line(x1, y, x2, y, c2, stroke))
        parts.append(f'<circle cx="{_n(x2 + 18)}" cy="{_n(y)}" r="6" fill="{c1}"/>')
    elif device == "arc":
        half = min(max_width * 0.25, 155.0)
        y = bottom + 25.0
        path = f"M {_n(center_x - half)} {_n(y)} Q {_n(center_x)} {_n(y + 36)} {_n(center_x + half)} {_n(y)}"
        parts.append(
            f'<path d="{path}" fill="none" stroke="{c2}" stroke-width="10" stroke-linecap="round"/>'
        )
        parts.append(f'<circle cx="{_n(center_x + half + 17)}" cy="{_n(y)}" r="5.5" fill="{c1}"/>')
    elif device == "dot":
        parts.append(f'<circle cx="{_n(right + 38)}" cy="{_n(top + 26)}" r="17" fill="{c2}"/>')
        parts.append(f'<circle cx="{_n(right + 62)}" cy="{_n(top + 54)}" r="7" fill="{c3}"/>')
    elif device == "thin-rules":
        parts.append(_line(left, top - 24, right, top - 24, c1, 2.4, opacity=0.78))
        parts.append(
            _line(left, bottom + 31, left + min(max_width * 0.16, 112), bottom + 31, c2, 9)
        )
    elif device == "bracket":
        margin = 30.0
        arm = 56.0
        tl = (
            f"M {_n(left - margin)} {_n(top - margin + arm)} V {_n(top - margin)} "
            f"H {_n(left - margin + arm)}"
        )
        br = (
            f"M {_n(right + margin - arm)} {_n(bottom + margin)} H {_n(right + margin)} "
            f"V {_n(bottom + margin - arm)}"
        )
        parts.append(
            f'<path d="{tl}" fill="none" stroke="{c1}" stroke-width="7" stroke-linecap="square"/>'
        )
        parts.append(
            f'<path d="{br}" fill="none" stroke="{c1}" stroke-width="7" stroke-linecap="square"/>'
        )
    elif device == "block":
        parts.append(
            f'<rect x="{_n(left - 38)}" y="{_n(top - 4)}" width="14" height="{_n(bottom - top + 8)}" '
            f'rx="3" fill="{c2}"/>'
        )
        parts.append(
            f'<rect x="{_n(left - 38)}" y="{_n(bottom + 18)}" width="14" height="14" '
            f'rx="2" fill="{c1}"/>'
        )
    elif device == "frame":
        radius = 8.0 if style == "geometric" else 25.0
        frame_width = 4.2 if style == "geometric" else 3.0
        parts.append(
            f'<rect x="{_n(left - 30)}" y="{_n(top - 26)}" width="{_n(max_width + 60)}" '
            f'height="{_n(bottom - top + 52)}" rx="{_n(radius)}" fill="none" '
            f'stroke="{c2}" stroke-width="{_n(frame_width)}"/>'
        )
    elif device == "rule":
        parts.append(_line(left, top - 24, right, top - 24, c1, 2.4, opacity=0.78))
        short_end = left + min(max_width * 0.18, 112)
        parts.append(_line(left, bottom + 29, short_end, bottom + 29, c2, 9))
        parts.append(f'<circle cx="{_n(short_end + 17)}" cy="{_n(bottom + 29)}" r="4.8" fill="{c1}"/>')
    elif device == "double-rule":
        parts.append(_line(center_x - 112, bottom + 28, center_x + 112, bottom + 28, c2, 8))
        parts.append(_line(center_x - 44, bottom + 42, center_x + 44, bottom + 42, c1, 3.6))
    else:
        raise ValueError(f"unknown wordmark device: {device}")

    return "".join(parts)


def _render_wordmark_art(
    ctx: BrandContext,
    design: dict[str, Any],
    variant: str,
) -> str:
    scheme = _scheme(ctx, variant)
    display_name = _apply_case(ctx.name, design["case_mode"])
    lines = _split_wordmark_lines(display_name, bool(design["two_lines"]))
    tracking = float(design["tracking"])
    weight = int(design["weight"])
    width, height = 1200.0, 720.0
    max_text_width = 860.0

    if len(lines) > 1:
        size = float(design["name_base_two"])
        size = min(
            size,
            min(_fit_size(line, max_text_width, size, tracking=tracking) for line in lines),
        )
        line_height = size * 0.93
        total_height = 0.72 * size + line_height + 0.10 * size
        block_top = (height - total_height) / 2.0
        baselines = [block_top + 0.72 * size + index * line_height for index in range(len(lines))]
    else:
        size = float(design["name_base_one"])
        size = _fit_size(lines[0], max_text_width, size, tracking=tracking)
        baselines = [height / 2.0 + 0.36 * size]

    widths = [_text_width(line, size, tracking) for line in lines]
    max_width = max(widths)
    align = design["align"]
    if align == "left":
        text_x = 168.0
        anchor = "start"
        left = text_x
        right = text_x + max_width
    else:
        text_x = width / 2.0
        anchor = "middle"
        left = text_x - max_width / 2.0
        right = text_x + max_width / 2.0

    parts: list[str] = []
    for index, (line, baseline) in enumerate(zip(lines, baselines)):
        fill = scheme.fg if index == 0 else scheme.c1
        parts.append(
            _text(
                text_x,
                baseline,
                line,
                size,
                fill,
                ctx.display_stack,
                weight,
                anchor=anchor,
                tracking=tracking,
            )
        )
    bbox_top = baselines[0] - 0.72 * size
    bbox_bottom = baselines[-1] + 0.14 * size
    parts.append(
        _wordmark_device(
            ctx,
            design,
            scheme,
            design["device"],
            left,
            right,
            bbox_top,
            bbox_bottom,
            max_width,
            align=align,
            font_size=size,
        )
    )
    return "".join(parts)


def _render_wordmark_icon(ctx: BrandContext, design: dict[str, Any]) -> str:
    scheme = _scheme(ctx, "icon")
    icon_design = design["icon"]
    return "".join(
        [
            f'<rect width="720" height="720" fill="{scheme.bg}"/>',
            f'<rect x="30" y="30" width="660" height="660" rx="132" fill="none" '
            f'stroke="{scheme.fg}" stroke-opacity="0.28" stroke-width="3"/>',
            _draw_monogram_mark(ctx, icon_design, scheme, 120, 120, 480, icon=True),
        ]
    )


# ---------------------------------------------------------------------------
# Real application mockups (all SVG, all generated from the same design)
# ---------------------------------------------------------------------------


def _nested_icon(
    icon_body: str,
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    clip_id: str | None = None,
) -> str:
    """Embed the 720×720 icon artwork inside another SVG at an arbitrary rect."""

    inner = (
        f'<svg x="{_n(x)}" y="{_n(y)}" width="{_n(width)}" height="{_n(height)}" '
        f'viewBox="0 0 720 720" preserveAspectRatio="xMidYMid slice">{icon_body}</svg>'
    )
    if clip_id:
        return f'<g clip-path="url(#{clip_id})">{inner}</g>'
    return inner


def _render_avatar(ctx: BrandContext, icon_body: str) -> str:
    width = height = 720
    sem = ctx.palette["semantic"]
    paper, ink = sem["paper"], sem["ink"]
    ring_line = mix_hex(paper, ink, 0.16)
    ring_soft = mix_hex(paper, ink, 0.075)
    accent_ring = ensure_contrast(sem["accent"], paper, 3.0)
    dot_angle = math.radians(-52)
    dot_x, dot_y = 360 + 318 * math.cos(dot_angle), 360 + 318 * math.sin(dot_angle)
    parts = [
        f'<rect width="720" height="720" fill="{paper}"/>',
        f'<circle cx="360" cy="360" r="338" fill="none" stroke="{ring_soft}" stroke-width="2"/>',
        f'<circle cx="360" cy="360" r="318" fill="none" stroke="{ring_line}" stroke-width="1.6"/>',
        '<defs><clipPath id="blAvatarClip"><circle cx="360" cy="360" r="294"/></clipPath></defs>',
        _nested_icon(icon_body, 66, 66, 588, 588, clip_id="blAvatarClip"),
        f'<circle cx="360" cy="360" r="294" fill="none" stroke="{ink}" stroke-opacity="0.14" stroke-width="2"/>',
        f'<circle cx="{_n(dot_x)}" cy="{_n(dot_y)}" r="14" fill="{accent_ring}"/>',
        f'<circle cx="{_n(360 - 126)}" cy="{_n(360 + 290)}" r="5" fill="{accent_ring}" fill-opacity="0.75"/>',
    ]
    return _svg_document(
        width,
        height,
        f"{ctx.name} · 社交头像",
        "从同一套品牌图形中取出的 1:1 圆角头像样机：居中的图标、细环与一个强调色圆点。",
        "".join(parts),
    )


def _render_social_card(ctx: BrandContext, design: dict[str, Any], icon_body: str) -> str:
    width, height = 1200, 630
    sem = ctx.palette["semantic"]
    scheme = _scheme(ctx, "reverse")
    ink, paper = scheme.bg, scheme.fg
    c1, c2, muted = scheme.c1, scheme.c2, scheme.muted
    parts: list[str] = [
        f'<rect width="{width}" height="{height}" fill="{ink}"/>',
        '<g aria-hidden="true">',
        f'<circle cx="936" cy="310" r="248" fill="none" stroke="{paper}" stroke-opacity="0.07" stroke-width="2"/>',
        f'<circle cx="936" cy="310" r="278" fill="none" stroke="{paper}" stroke-opacity="0.045" stroke-width="2"/>',
        f'<circle cx="12" cy="636" r="208" fill="none" stroke="{paper}" stroke-opacity="0.06" stroke-width="2"/>',
        "</g>",
        f'<rect x="72" y="58" width="26" height="4" rx="2" fill="{c2}"/>',
        _text(112, 74, "BRAND NOTES / 01", 16, muted, ctx.body_stack, 600, tracking=0.13),
        '<defs><clipPath id="blSocialIconClip"><circle cx="936" cy="310" r="190"/></clipPath></defs>',
        _nested_icon(icon_body, 746, 120, 380, 380, clip_id="blSocialIconClip"),
        f'<circle cx="936" cy="310" r="190" fill="none" stroke="{paper}" stroke-opacity="0.2" stroke-width="2"/>',
        f'<circle cx="936" cy="310" r="208" fill="none" stroke="{paper}" stroke-opacity="0.3" stroke-width="2"/>',
        f'<circle cx="{_n(936 + 208 * math.cos(math.radians(-48)))}" '
        f'cy="{_n(310 + 208 * math.sin(math.radians(-48)))}" r="10" fill="{c2}"/>',
    ]

    style = ctx.style
    title_weight = {"minimal": 600, "geometric": 800, "editorial": 600, "organic": 600}[style]
    if _has_cjk(ctx.name):
        title_tracking = 0.03
        tag_tracking = 0.025
    else:
        title_tracking = 0.015 if style in ("geometric", "minimal") else 0.005
        tag_tracking = 0.01
    title_size, title_lines = _fit_wrapped(
        ctx.name, 548, 94, 2, tracking=title_tracking, min_size=28
    )
    title_line_height = title_size * 1.04
    title_top = 168.0
    title_baselines = [
        title_top + 0.72 * title_size + index * title_line_height
        for index in range(len(title_lines))
    ]
    for index, (line, baseline) in enumerate(zip(title_lines, title_baselines)):
        parts.append(
            _text(
                72,
                baseline,
                line,
                title_size,
                paper if index == 0 else c1,
                ctx.display_stack,
                title_weight,
                tracking=title_tracking,
            )
        )
    last_title_bottom = title_baselines[-1] + 0.12 * title_size
    tag_size, tag_lines = _fit_wrapped(
        ctx.tagline_display, 548, 28, 2, tracking=tag_tracking, min_size=14
    )
    tag_baselines = [
        last_title_bottom + 30.0 + 0.72 * tag_size + index * tag_size * 1.36
        for index in range(len(tag_lines))
    ]
    for line, baseline in zip(tag_lines, tag_baselines):
        parts.append(_text(72, baseline, line, tag_size, muted, ctx.body_stack, 500, tracking=tag_tracking))

    parts.extend(
        [
            _line(72, 548, 622, 548, paper, 1.5, opacity=0.2),
            _text(72, 580, "BRAND SYSTEM / 2026", 15, muted, ctx.body_stack, 600, tracking=0.14),
        ]
    )
    return _svg_document(
        width,
        height,
        f"{ctx.name} · 社交分享卡片",
        "1200×630 的 OG 分享卡片样机：深色底、品牌名、标语与圆形应用图标。",
        "".join(parts),
    )


def _render_business_card(ctx: BrandContext, design: dict[str, Any], icon_body: str) -> str:
    width, height = 1400, 860
    sem = ctx.palette["semantic"]
    ink, paper = sem["ink"], sem["paper"]
    primary, on_primary, support = sem["primary"], sem["onPrimary"], sem["support"]
    accent_light = ensure_contrast(sem["accent"], ink, 3.0)
    muted_light = ensure_contrast(mix_hex(ink, paper, 0.62), ink, 4.5)
    line_dark = mix_hex(ink, paper, 0.16)
    line_on_paper = mix_hex(paper, ink, 0.17)
    card_w, card_h = 586.0, 334.0
    ax, ay = 86.0, 252.0
    bx, by = 728.0, 374.0
    display, body = ctx.display_stack, ctx.body_stack

    parts: list[str] = [
        f'<rect width="{width}" height="{height}" fill="{ink}"/>',
        '<g aria-hidden="true">',
        f'<circle cx="1204" cy="790" r="266" fill="none" stroke="{mix_hex(ink, paper, 0.11)}" stroke-width="2"/>',
        f'<circle cx="1204" cy="790" r="320" fill="none" stroke="{mix_hex(ink, paper, 0.07)}" stroke-width="2"/>',
        f'<circle cx="26" cy="106" r="190" fill="none" stroke="{mix_hex(ink, paper, 0.07)}" stroke-width="2"/>',
        "</g>",
        _text(86, 88, "STATIONERY / 品牌名片", 29, paper, display, 600, tracking=0.04),
        _text(1314, 86, "85.6 × 54 MM · FRONT & BACK", 13.5, muted_light, body, 600, anchor="end", tracking=0.13),
        _line(86, 112, 1314, 112, line_dark, 1.5),
        # soft, layered contact shadows
        f'<rect x="{_n(ax)}" y="{_n(ay + 20)}" width="{_n(card_w)}" height="{_n(card_h)}" rx="18" fill="#000000" opacity="0.16"/>',
        f'<rect x="{_n(ax)}" y="{_n(ay + 11)}" width="{_n(card_w)}" height="{_n(card_h)}" rx="18" fill="#000000" opacity="0.2"/>',
        f'<rect x="{_n(bx)}" y="{_n(by + 20)}" width="{_n(card_w)}" height="{_n(card_h)}" rx="18" fill="#000000" opacity="0.16"/>',
        f'<rect x="{_n(bx)}" y="{_n(by + 11)}" width="{_n(card_w)}" height="{_n(card_h)}" rx="18" fill="#000000" opacity="0.2"/>',
        f'<rect x="{_n(ax)}" y="{_n(ay - 60)}" width="22" height="3" rx="1.5" fill="{accent_light}"/>',
        _text(ax, ay - 32, "01 / 正面", 16, paper, body, 600, tracking=0.09),
        f'<rect x="{_n(bx)}" y="{_n(by - 60)}" width="22" height="3" rx="1.5" fill="{accent_light}"/>',
        _text(bx, by - 32, "02 / 背面", 16, paper, body, 600, tracking=0.09),
        "<defs>",
        f'<clipPath id="blCardFrontClip"><rect x="{_n(ax)}" y="{_n(ay)}" width="{_n(card_w)}" height="{_n(card_h)}" rx="18"/></clipPath>',
        f'<clipPath id="blCardBackClip"><rect x="{_n(bx)}" y="{_n(by)}" width="{_n(card_w)}" height="{_n(card_h)}" rx="18"/></clipPath>',
        f'<clipPath id="blCardIconClip"><rect x="{_n(ax + 42)}" y="{_n(ay + 40)}" width="92" height="92" rx="22"/></clipPath>',
        "</defs>",
    ]

    # ---- front card -------------------------------------------------------
    parts.append('<g clip-path="url(#blCardFrontClip)">')
    parts.append(f'<rect x="{_n(ax)}" y="{_n(ay)}" width="{_n(card_w)}" height="{_n(card_h)}" fill="{paper}"/>')
    parts.append(
        f'<circle cx="{_n(ax + card_w - 16)}" cy="{_n(ay + 12)}" r="168" fill="none" '
        f'stroke="{ink}" stroke-opacity="0.08" stroke-width="2"/>'
    )
    parts.append(
        f'<circle cx="{_n(ax + card_w - 16)}" cy="{_n(ay + 12)}" r="124" fill="none" '
        f'stroke="{ink}" stroke-opacity="0.055" stroke-width="2"/>'
    )
    parts.append(_nested_icon(icon_body, ax + 42, ay + 40, 92, 92, clip_id="blCardIconClip"))
    name_tracking = 0.02 if _has_cjk(ctx.name) else 0.008
    name_size, name_lines = _fit_wrapped(ctx.name, 368, 44, 2, tracking=name_tracking, min_size=16)
    name_x = ax + 158.0
    name_top = ay + 48.0
    name_line_height = name_size * 1.02
    for index, line in enumerate(name_lines):
        baseline = name_top + 0.72 * name_size + index * name_line_height
        parts.append(_text(name_x, baseline, line, name_size, ink, display, 700, tracking=name_tracking))
    parts.append(_line(ax + 42, ay + card_h - 82, ax + card_w - 42, ay + card_h - 82, line_on_paper, 1.4))
    tag_size = _fit_size(ctx.tagline_display, 474, 19, tracking=0.02)
    parts.append(
        _text(
            ax + 42,
            ay + card_h - 42,
            ctx.tagline_display,
            tag_size,
            support,
            body,
            500,
            tracking=0.02,
        )
    )
    parts.append("</g>")

    # ---- back card --------------------------------------------------------
    parts.append('<g clip-path="url(#blCardBackClip)">')
    parts.append(f'<rect x="{_n(bx)}" y="{_n(by)}" width="{_n(card_w)}" height="{_n(card_h)}" fill="{primary}"/>')
    parts.append(
        f'<circle cx="{_n(bx + card_w - 6)}" cy="{_n(by + card_h + 6)}" r="184" fill="none" '
        f'stroke="{on_primary}" stroke-opacity="0.14" stroke-width="2"/>'
    )
    parts.append(
        f'<circle cx="{_n(bx + card_w - 6)}" cy="{_n(by + card_h + 6)}" r="236" fill="none" '
        f'stroke="{on_primary}" stroke-opacity="0.09" stroke-width="2"/>'
    )
    parts.append(
        f'<rect x="{_n(bx + 46)}" y="{_n(by + 50)}" width="24" height="3" rx="1.5" '
        f'fill="{on_primary}" fill-opacity="0.6"/>'
    )
    parts.append(
        _text(
            bx + 46,
            by + 80,
            "品牌主张 / BRAND BELIEF",
            14,
            on_primary,
            body,
            600,
            tracking=0.11,
            extra='fill-opacity="0.82"',
        )
    )
    belief_tracking = 0.02
    belief_size, belief_lines = _fit_wrapped(
        ctx.tagline_display, card_w - 104, 42, 3, tracking=belief_tracking, min_size=15
    )
    belief_top = by + 112.0
    belief_line_height = belief_size * 1.16
    for index, line in enumerate(belief_lines):
        baseline = belief_top + 0.72 * belief_size + index * belief_line_height
        parts.append(_text(bx + 46, baseline, line, belief_size, on_primary, display, 600, tracking=belief_tracking))
    parts.append(
        _line(bx + 46, by + card_h - 70, bx + card_w - 46, by + card_h - 70, on_primary, 1.3, opacity=0.32)
    )
    back_name_size = _fit_size(ctx.name, card_w - 190, 24, tracking=0.02)
    parts.append(
        _text(bx + 46, by + card_h - 30, ctx.name, back_name_size, on_primary, display, 600, tracking=0.02)
    )
    parts.append(
        _text(
            bx + card_w - 46,
            by + card_h - 30,
            "EST. 2026",
            12.5,
            on_primary,
            body,
            600,
            anchor="end",
            tracking=0.16,
            extra='fill-opacity="0.82"',
        )
    )
    parts.append("</g>")

    parts.extend(
        [
            _line(86, 808, 1314, 808, line_dark, 1.5),
            _text(86, 838, "APPLICATION STUDY — STATIONERY / 01", 13, muted_light, body, 600, tracking=0.13),
            _text(1314, 838, "BRANDLOOM · LOCAL BRAND SYSTEM", 13, muted_light, body, 600, anchor="end", tracking=0.13),
        ]
    )
    return _svg_document(
        width,
        height,
        f"{ctx.name} · 品牌名片双面样机",
        "正反双面名片应用样机：浅色正面承载图标、名称与标语，主色背面呈现品牌主张。",
        "".join(parts),
    )


def _render_poster(ctx: BrandContext, design: dict[str, Any], icon_body: str) -> str:
    width, height = 900, 1200
    scheme = _scheme(ctx, "primary")
    ink, paper = scheme.fg, scheme.bg
    primary, c2, c3 = scheme.c1, scheme.c2, scheme.c3
    display, body = ctx.display_stack, ctx.body_stack
    parts: list[str] = [
        f'<rect width="{width}" height="{height}" fill="{paper}"/>',
        '<g aria-hidden="true">',
        f'<circle cx="778" cy="902" r="202" fill="none" stroke="{primary}" stroke-opacity="0.15" stroke-width="2"/>',
        f'<circle cx="844" cy="864" r="72" fill="{c2}"/>',
        f'<circle cx="748" cy="978" r="32" fill="{c3}"/>',
        f'<circle cx="844" cy="864" r="72" fill="none" stroke="{ink}" stroke-opacity="0.12" stroke-width="2"/>',
        "</g>",
        _text(64, 70, "BRAND STUDY — 01", 16, ink, body, 600, tracking=0.14),
        _text(836, 70, "2026", 16, ink, body, 600, anchor="end", tracking=0.14),
        _line(64, 94, 836, 94, ink, 1.8, opacity=0.75),
        f'<rect x="72" y="137" width="326" height="326" rx="62" fill="{ink}" opacity="0.14"/>',
        '<defs><clipPath id="blPosterIconClip"><rect x="64" y="128" width="326" height="326" rx="62"/></clipPath></defs>',
        _nested_icon(icon_body, 64, 128, 326, 326, clip_id="blPosterIconClip"),
        _text(430, 236, "01", 166, primary, display, 600, tracking=-0.03),
        _text(436, 292, "IDENTITY", 20, ink, body, 700, tracking=0.18),
        _text(436, 320, "IN USE", 20, ink, body, 700, tracking=0.18),
        _line(436, 338, 560, 338, ink, 2.2, opacity=0.72),
        f'<rect x="436" y="354" width="120" height="17" rx="8.5" fill="{primary}"/>',
        f'<rect x="436" y="380" width="92" height="17" rx="8.5" fill="{c2}"/>',
        f'<rect x="436" y="406" width="64" height="17" rx="8.5" fill="{c3}"/>',
        _text(
            436,
            454,
            f"{FAMILIES[ctx.family]['en']} / {STYLES[ctx.style]['en']}",
            12.5,
            ink,
            body,
            600,
            tracking=0.1,
        ),
    ]
    name_tracking = 0.03 if _has_cjk(ctx.name) else 0.008
    name_size, name_lines = _fit_wrapped(ctx.name, 772, 124, 2, tracking=name_tracking, min_size=30)
    name_top = 544.0
    name_line_height = name_size * 1.02
    name_baselines: list[float] = []
    for index, line in enumerate(name_lines):
        baseline = name_top + 0.72 * name_size + index * name_line_height
        name_baselines.append(baseline)
        parts.append(
            _text(64, baseline, line, name_size, ink if index == 0 else primary, display, 700, tracking=name_tracking)
        )
    last_name_bottom = name_baselines[-1] + 0.12 * name_size
    tag_tracking = 0.03 if _has_cjk(ctx.tagline_display) else 0.01
    tag_size, tag_lines = _fit_wrapped(ctx.tagline_display, 700, 32, 2, tracking=tag_tracking, min_size=15)
    tag_top = last_name_bottom + 42.0
    tag_line_height = tag_size * 1.38
    for index, line in enumerate(tag_lines):
        baseline = tag_top + 0.72 * tag_size + index * tag_line_height
        parts.append(_text(64, baseline, line, tag_size, ink, body, 500, tracking=tag_tracking))
    parts.extend(
        [
            _line(64, 1090, 836, 1090, ink, 1.5, opacity=0.3),
            _text(64, 1128, "BRANDLOOM — LOCAL BRAND SYSTEM", 13.5, ink, body, 600, tracking=0.13),
            _text(836, 1128, "PAGE 01 / 01", 13.5, ink, body, 600, anchor="end", tracking=0.13),
        ]
    )
    return _svg_document(
        width,
        height,
        f"{ctx.name} · 品牌海报",
        "900×1200 的系列品牌海报：图标、字体、色条与品牌名在同一张纸面上排布。",
        "".join(parts),
    )


MOCKUP_SPECS: list[dict[str, Any]] = [
    {
        "id": "avatar",
        "label": "社交头像",
        "en": "SOCIAL AVATAR",
        "description": "圆形取景的 1:1 头像。",
        "filename": "social-avatar.svg",
        "width": 720,
        "height": 720,
    },
    {
        "id": "social",
        "label": "分享卡片",
        "en": "SOCIAL CARD",
        "description": "1200×630 的 OG 分享图。",
        "filename": "social-card.svg",
        "width": 1200,
        "height": 630,
    },
    {
        "id": "card",
        "label": "品牌名片",
        "en": "STATIONERY",
        "description": "正反双面的名片展示样机。",
        "filename": "business-card.svg",
        "width": 1400,
        "height": 860,
    },
    {
        "id": "poster",
        "label": "品牌海报",
        "en": "BRAND POSTER",
        "description": "900×1200 的系列海报。",
        "filename": "poster.svg",
        "width": 900,
        "height": 1200,
    },
]


def _build_mockups(ctx: BrandContext, design: dict[str, Any], icon_body: str) -> list[dict[str, Any]]:
    renderers: dict[str, Callable[[], str]] = {
        "avatar": lambda: _render_avatar(ctx, icon_body),
        "social": lambda: _render_social_card(ctx, design, icon_body),
        "card": lambda: _render_business_card(ctx, design, icon_body),
        "poster": lambda: _render_poster(ctx, design, icon_body),
    }
    mockups = []
    for spec in MOCKUP_SPECS:
        item = dict(spec)
        item["svg"] = renderers[spec["id"]]()
        mockups.append(item)
    return mockups


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

_FAMILY_MAKERS: dict[str, Callable[[BrandContext, random.Random], dict[str, Any]]] = {
    "monogram": _make_monogram,
    "abstract": _make_abstract,
    "emblem": _make_emblem,
    "wordmark": _make_wordmark,
}

_VARIANT_BY_ID = {item["id"]: item for item in VARIANTS}


def _make_design(ctx: BrandContext) -> dict[str, Any]:
    return _FAMILY_MAKERS[ctx.family](ctx, ctx.rng)


def _icon_content(ctx: BrandContext, design: dict[str, Any]) -> str:
    if ctx.family == "monogram":
        return _render_monogram_icon(ctx, design)
    if ctx.family == "abstract":
        return _render_abstract_icon(ctx, design)
    if ctx.family == "emblem":
        return _render_emblem_icon(ctx, design)
    if ctx.family == "wordmark":
        return _render_wordmark_icon(ctx, design)
    raise ValueError(f"unknown family: {ctx.family}")


def _render_logo_document(
    ctx: BrandContext,
    design: dict[str, Any],
    variant: str,
    icon_body: str,
) -> str:
    info = _VARIANT_BY_ID[variant]
    title = f"{ctx.name} · {info['label']} · {FAMILIES[ctx.family]['label']}"
    description = (
        f"{FAMILIES[ctx.family]['longDescription']} {info['description']} "
        f"由 BrandLoom 在本地按种子 {ctx.seed} 生成。"
    )
    if variant == "icon":
        return _svg_document(720, 720, title, description, icon_body)
    scheme = _scheme(ctx, variant)
    if ctx.family == "monogram":
        art = _render_monogram_art(ctx, design, variant, scheme)
    elif ctx.family == "abstract":
        art = _render_abstract_art(ctx, design, variant, scheme)
    elif ctx.family == "emblem":
        art = _render_emblem_art(ctx, design, variant)
    elif ctx.family == "wordmark":
        art = _render_wordmark_art(ctx, design, variant)
    else:
        raise ValueError(f"unknown family: {ctx.family}")
    return _svg_document(1200, 720, title, description, _backdrop(ctx, scheme, variant) + art)


def generate_brand(payload: Any) -> dict[str, Any]:
    """Generate the complete Brand Kit for one brief.

    The return value is JSON-serializable and contains all three logo previews
    plus the four rendered application mockups. Exporters use the same data.
    """

    config = normalize_config(payload)
    ctx = _make_context(config)
    design = _make_design(ctx)
    icon_body = _icon_content(ctx, design)
    logos: list[dict[str, Any]] = []
    for variant_info in VARIANTS:
        variant = variant_info["id"]
        item = dict(variant_info)
        item["svg"] = _render_logo_document(ctx, design, variant, icon_body)
        logos.append(item)
    mockups = _build_mockups(ctx, design, icon_body)
    return {
        "engine": {"name": "BrandLoom", "version": VERSION},
        "config": config,
        "brand": {
            "name": ctx.name,
            "tagline": ctx.tagline,
            "taglineDisplay": ctx.tagline_display,
            "slug": ctx.slug,
            "zipName": f"brandloom-{ctx.slug}.zip",
        },
        "family": dict(FAMILIES[ctx.family]),
        "style": dict(STYLES[ctx.style]),
        "mood": dict(MOODS[ctx.mood]),
        "palette": ctx.palette,
        "typography": ctx.typography,
        "logos": logos,
        "mockups": mockups,
    }
