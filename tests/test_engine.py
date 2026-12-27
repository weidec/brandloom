"""Engine tests: real SVG output, determinism, variants, scripts and safety."""

from __future__ import annotations

import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from brandloom.engine import ValidationError, generate_brand, normalize_config
from brandloom.presets import EXAMPLES, FAMILIES, MOODS, STYLES

SVG_NS = "{http://www.w3.org/2000/svg}"
EXPECTED_LOGO_IDS = ["primary", "reverse", "icon", "transparent"]
EXPECTED_MOCKUP_IDS = ["avatar", "social", "card", "poster"]


def brief(**overrides):
    data = {
        "name": "Morrow Studio",
        "tagline": "Ideas with a point of view.",
        "family": "abstract",
        "style": "geometric",
        "mood": "ember",
        "seed": "73192",
    }
    data.update(overrides)
    return data


def parse_svg(svg: str) -> ET.Element:
    root = ET.fromstring(svg)
    assert root.tag == SVG_NS + "svg"
    assert root.attrib.get("viewBox"), "every SVG needs a viewBox"
    return root


class EngineTests(unittest.TestCase):
    def test_examples_generate_real_parseable_assets(self):
        for example in EXAMPLES:
            with self.subTest(example=example["name"]):
                brand = generate_brand(example)
                self.assertEqual(brand["config"]["seed"], example["seed"])
                self.assertEqual([item["id"] for item in brand["logos"]], EXPECTED_LOGO_IDS)
                self.assertEqual([item["id"] for item in brand["mockups"]], EXPECTED_MOCKUP_IDS)
                for asset in brand["logos"] + brand["mockups"]:
                    parse_svg(asset["svg"])
                    self.assertGreater(len(asset["svg"]), 600)
                    self.assertNotIn("foreignObject", asset["svg"])
                self.assertEqual(len(brand["palette"]["checks"]), 6)
                self.assertEqual(len(brand["palette"]["colors"]), 5)

    def test_all_family_style_combinations_generate_valid_svg(self):
        for family in FAMILIES:
            for style in STYLES:
                with self.subTest(family=family, style=style):
                    brand = generate_brand(brief(name="Aster & Co", family=family, style=style, seed="42"))
                    for asset in brand["logos"] + brand["mockups"]:
                        parse_svg(asset["svg"])
                    self.assertEqual(len({item["svg"] for item in brand["logos"]}), 4)

    def test_generation_is_deterministic_for_same_input(self):
        data = brief(name="山岚茶室", family="monogram", style="editorial", mood="moss", seed="28417")
        first = generate_brand(data)
        second = generate_brand(dict(data))
        self.assertEqual(first, second)
        self.assertEqual(json.dumps(first, ensure_ascii=False), json.dumps(second, ensure_ascii=False))

    def test_omitted_seed_is_derived_deterministically(self):
        first = generate_brand(brief(seed="", name="Seedless Studio"))
        second = generate_brand(brief(seed="", name="Seedless Studio"))
        self.assertRegex(first["config"]["seed"], r"^\d{5}$")
        self.assertEqual(first["config"]["seed"], second["config"]["seed"])
        changed = generate_brand(brief(seed="", name="Seedless Studio", style="organic"))
        self.assertNotEqual(first["config"]["seed"], changed["config"]["seed"])

    def test_changing_seed_changes_the_marks(self):
        first = generate_brand(brief(seed="11111"))
        second = generate_brand(brief(seed="22222"))
        for variant in ("primary", "reverse", "icon", "transparent"):
            with self.subTest(variant=variant):
                one = next(item["svg"] for item in first["logos"] if item["id"] == variant)
                two = next(item["svg"] for item in second["logos"] if item["id"] == variant)
                self.assertNotEqual(one, two)
        self.assertNotEqual(first["mockups"][0]["svg"], second["mockups"][0]["svg"])

    def test_four_families_are_distinct(self):
        rendered = {
            family: generate_brand(brief(name="Morrow Studio", family=family, seed="73192"))["logos"][0]["svg"]
            for family in FAMILIES
        }
        self.assertEqual(len(set(rendered.values())), len(FAMILIES))

    def test_variants_have_expected_sizes_and_differ(self):
        brand = generate_brand(brief())
        logos = {item["id"]: item for item in brand["logos"]}
        self.assertEqual((logos["primary"]["width"], logos["primary"]["height"]), (1200, 720))
        self.assertEqual((logos["icon"]["width"], logos["icon"]["height"]), (720, 720))
        self.assertEqual((logos["transparent"]["width"], logos["transparent"]["height"]), (1200, 720))
        self.assertTrue(logos["primary"]["hasBackground"])
        self.assertFalse(logos["transparent"]["hasBackground"])
        self.assertEqual(len({item["svg"] for item in brand["logos"]}), 4)
        self.assertIn('width="1200" height="720"', logos["primary"]["svg"])
        self.assertIn('width="720" height="720"', logos["icon"]["svg"])

    def test_chinese_name_becomes_a_seal_from_first_character(self):
        brand = generate_brand(brief(name="山岚茶室", family="monogram", style="editorial", seed="28417"))
        primary = brand["logos"][0]["svg"]
        texts = [node.text or "" for node in parse_svg(primary).findall(f".//{SVG_NS}text")]
        self.assertIn("山", texts)
        self.assertIn("山岚茶室", texts)
        self.assertNotIn("岚", [text for text in texts if len(text) == 1])
        icon_texts = [node.text or "" for node in parse_svg(brand["logos"][2]["svg"]).findall(f".//{SVG_NS}text")]
        self.assertIn("山", icon_texts)

    def test_latin_initials_are_used_for_monogram(self):
        brand = generate_brand(brief(name="Morrow Studio", family="monogram", seed="28417"))
        texts = [node.text or "" for node in parse_svg(brand["logos"][0]["svg"]).findall(f".//{SVG_NS}text")]
        self.assertIn("MS", texts)
        single = generate_brand(brief(name="Lumen", family="monogram", seed="28417"))
        texts_single = [node.text or "" for node in parse_svg(single["logos"][0]["svg"]).findall(f".//{SVG_NS}text")]
        self.assertIn("LN", texts_single)

    def test_arbitrary_names_are_escaped_in_every_asset(self):
        nasty_names = [
            "</title><script>alert(1)</script>",
            'A&B <Studio> "Q"',
            "Foo]]>Bar",
            "品牌 <b>安全</b> & \"引号\"",
            "Semi; DROP TABLE brands;--",
        ]
        for name in nasty_names:
            for family in FAMILIES:
                with self.subTest(name=name, family=family):
                    brand = generate_brand(brief(name=name, family=family, style="minimal", seed="9001"))
                    for asset in brand["logos"] + brand["mockups"]:
                        svg = asset["svg"]
                        parse_svg(svg)  # would fail on an unescaped ampersand/tag
                        self.assertNotIn("<script", svg.lower())
                        self.assertNotIn("<foreignObject", svg)
                        self.assertIsNone(re.search(r"\son[a-z]+\s*=", svg, flags=re.IGNORECASE))
                    self.assertEqual(brand["brand"]["name"], name)

    def test_control_characters_are_removed_and_spaces_normalized(self):
        brand = generate_brand(brief(name="  Alpha\u0000\u200e   Beta  ", tagline="  one\n two  "))
        self.assertEqual(brand["brand"]["name"], "Alpha Beta")
        self.assertEqual(brand["brand"]["tagline"], "one two")
        self.assertEqual(brand["config"]["name"], "Alpha Beta")

    def test_input_validation(self):
        invalid = [
            {"family": "abstract", "seed": "1"},
            brief(name="   "),
            brief(name="x" * 41),
            brief(tagline="y" * 81),
            brief(family="bogus"),
            brief(style="bogus"),
            brief(mood="bogus"),
            brief(seed="z" * 33),
            brief(name=123),
            brief(seed=True),
            [],
        ]
        for payload in invalid:
            with self.subTest(payload=payload):
                with self.assertRaises(ValidationError):
                    normalize_config(payload)

    def test_defaults_and_unknown_keys(self):
        config = normalize_config({"name": "Solo", "unexpected": "ignored"})
        self.assertEqual(config["family"], "monogram")
        self.assertEqual(config["style"], "minimal")
        self.assertEqual(config["mood"], "ember")
        self.assertEqual(config["tagline"], "")
        self.assertRegex(config["seed"], r"^\d{5}$")
        self.assertNotIn("unexpected", config)

    def test_empty_tagline_gets_a_readable_descriptor_not_empty_space(self):
        brand = generate_brand(brief(tagline="", name="Solo Brand"))
        self.assertTrue(brand["brand"]["taglineDisplay"])
        self.assertIn(brand["brand"]["taglineDisplay"], brand["logos"][0]["svg"].replace("&amp;", "&"))

    def test_output_is_json_serializable(self):
        brand = generate_brand(brief(name="Serializable Studio"))
        encoded = json.dumps(brand, ensure_ascii=False)
        self.assertGreater(len(encoded), 20000)
        self.assertEqual(json.loads(encoded)["brand"]["name"], "Serializable Studio")

    def test_mockups_are_not_just_logo_duplicates(self):
        brand = generate_brand(brief(name="山岚茶室", family="monogram", style="editorial", mood="moss"))
        primary = brand["logos"][0]["svg"]
        for mockup in brand["mockups"]:
            self.assertNotEqual(mockup["svg"], primary, mockup["id"])
            self.assertGreaterEqual(max(mockup["width"], mockup["height"]), 720)


if __name__ == "__main__":
    unittest.main()
