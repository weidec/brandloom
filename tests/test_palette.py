"""Palette and WCAG contrast tests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from brandloom.palette import (
    MOOD_PALETTES,
    best_on,
    build_palette,
    contrast_ratio,
    ensure_contrast,
    grade_for,
    mix_hex,
    normalize_hex,
    relative_luminance,
    tokens_css,
)
from brandloom.presets import MOODS, TYPOGRAPHY


class PaletteTests(unittest.TestCase):
    def test_known_wcag_contrast_values(self):
        self.assertAlmostEqual(contrast_ratio("#000000", "#FFFFFF"), 21.0, places=6)
        self.assertEqual(contrast_ratio("#ABCDEF", "#abcdef"), 1.0)
        self.assertAlmostEqual(contrast_ratio("#777777", "#FFFFFF"), 4.478, places=3)
        self.assertAlmostEqual(contrast_ratio("#767676", "#FFFFFF"), 4.542, places=3)
        self.assertAlmostEqual(relative_luminance("#FFFFFF"), 1.0, places=6)
        self.assertAlmostEqual(relative_luminance("#000000"), 0.0, places=6)

    def test_grade_boundaries(self):
        self.assertEqual(grade_for(7.0), "AAA")
        self.assertEqual(grade_for(6.99), "AA")
        self.assertEqual(grade_for(4.5), "AA")
        self.assertEqual(grade_for(4.49), "AA Large")
        self.assertEqual(grade_for(3.0), "AA Large")
        self.assertEqual(grade_for(2.99), "Fail")

    def test_twelve_palettes_have_valid_hex_and_recomputed_checks(self):
        self.assertEqual(set(MOOD_PALETTES), set(MOODS))
        for mood in MOOD_PALETTES:
            self.assertEqual(len(MOOD_PALETTES[mood]), 3)
            for index in range(3):
                with self.subTest(mood=mood, variation=index + 1):
                    palette = build_palette(mood, index)
                    self.assertEqual(len(palette["colors"]), 5)
                    self.assertEqual(len(palette["checks"]), 6)
                    for color in palette["colors"]:
                        self.assertEqual(normalize_hex(color["hex"]), color["hex"])
                    for check in palette["checks"]:
                        recomputed = contrast_ratio(check["foreground"], check["background"])
                        self.assertAlmostEqual(check["ratio"], round(recomputed, 2), places=2)
                        self.assertEqual(check["grade"], grade_for(recomputed))
                        self.assertEqual(check["normalAA"], recomputed >= 4.5)
                        self.assertEqual(check["normalAAA"], recomputed >= 7.0)
                        self.assertEqual(check["largeAA"], recomputed >= 3.0)
                        self.assertEqual(check["passesAA"], check["normalAA"])
                        self.assertTrue(check["normalAA"], f"{mood}-{index}: {check}")

    def test_all_semantic_pairs_are_usable(self):
        for mood in MOOD_PALETTES:
            for index in range(3):
                with self.subTest(mood=mood, variation=index):
                    sem = build_palette(mood, index)["semantic"]
                    for fg, bg in (
                        ("text", "surface"),
                        ("muted", "paper"),
                        ("onPrimary", "primary"),
                        ("onAccent", "accent"),
                        ("onInk", "ink"),
                        ("paper", "ink"),
                    ):
                        self.assertGreaterEqual(
                            contrast_ratio(sem[fg], sem[bg]), 4.5, f"{fg} on {bg} ({mood}-{index})"
                        )

    def test_advisory_reports_the_real_accent_ratio(self):
        for mood in MOOD_PALETTES:
            for index in range(3):
                palette = build_palette(mood, index)
                sem = palette["semantic"]
                self.assertAlmostEqual(
                    palette["advisory"]["accentOnPaper"],
                    round(contrast_ratio(sem["accent"], sem["paper"]), 2),
                )
                self.assertAlmostEqual(
                    palette["advisory"]["accentOnInk"],
                    round(contrast_ratio(sem["accent"], sem["ink"]), 2),
                )

    def test_variation_index_wraps_deterministically(self):
        self.assertEqual(build_palette("ember", 0), build_palette("ember", 3))
        self.assertNotEqual(build_palette("ember", 0)["semantic"], build_palette("ember", 1)["semantic"])
        with self.assertRaises(ValueError):
            build_palette("does-not-exist", 0)

    def test_ensure_contrast_and_best_on(self):
        self.assertEqual(ensure_contrast("#B13B1E", "#F5EFE3", 4.5), "#B13B1E")
        adjusted = ensure_contrast("#E8A33D", "#F5EFE3", 4.5)
        self.assertGreaterEqual(contrast_ratio(adjusted, "#F5EFE3"), 4.5)
        lightened = ensure_contrast("#E8A33D", "#15140F", 4.5)
        self.assertGreaterEqual(contrast_ratio(lightened, "#15140F"), 4.5)
        self.assertEqual(best_on("#15140F"), "#FFFDF8")
        self.assertEqual(best_on("#FFFDF8"), "#14130F")

    def test_mix_hex_endpoints_and_midpoint(self):
        self.assertEqual(mix_hex("#000000", "#FFFFFF", 0), "#000000")
        self.assertEqual(mix_hex("#000000", "#FFFFFF", 1), "#FFFFFF")
        self.assertEqual(mix_hex("#000000", "#FFFFFF", 0.5), "#808080")

    def test_tokens_css_uses_semantic_values_and_font_stacks(self):
        palette = build_palette("tide", 1)
        typography = {
            "display": dict(TYPOGRAPHY["editorial"]["display"]),
            "body": dict(TYPOGRAPHY["editorial"]["body"]),
        }
        css = tokens_css(palette, typography)
        sem = palette["semantic"]
        self.assertIn(f"--brand-primary: {sem['primary']};", css)
        self.assertIn(f"--brand-on-primary: {sem['onPrimary']};", css)
        self.assertIn("--brand-font-display:", css)
        self.assertIn(typography["body"]["stack"], css)
        self.assertIn("--brand-primary-rgb:", css)
        self.assertTrue(css.startswith("/* BrandLoom"))


if __name__ == "__main__":
    unittest.main()
