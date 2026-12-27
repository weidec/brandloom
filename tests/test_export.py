"""ZIP export tests: expected files, tokens, guide and injection safety."""

from __future__ import annotations

import io
import json
import sys
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from brandloom.engine import generate_brand
from brandloom.exporter import build_zip, tokens_json
from brandloom.presets import EXAMPLES

EXPECTED_FILES = {
    "logos/logo-primary.svg",
    "logos/logo-reverse.svg",
    "logos/logo-icon.svg",
    "logos/logo-transparent.svg",
    "mockups/social-avatar.svg",
    "mockups/social-card.svg",
    "mockups/business-card.svg",
    "mockups/poster.svg",
    "tokens/brand-tokens.css",
    "tokens/brand-tokens.json",
    "brand-guide.html",
    "brand-guide.md",
    "README.txt",
}


def open_archive(brand):
    archive = zipfile.ZipFile(io.BytesIO(build_zip(brand)))
    return archive


class ExportTests(unittest.TestCase):
    def test_zip_has_every_expected_real_file(self):
        for example in EXAMPLES:
            with self.subTest(example=example["name"]):
                brand = generate_brand(example)
                archive = open_archive(brand)
                self.addCleanup(archive.close)
                self.assertIsNone(archive.testzip())
                self.assertEqual(set(archive.namelist()), EXPECTED_FILES)
                self.assertEqual(len(archive.namelist()), 13)
                for name in archive.namelist():
                    payload = archive.read(name)
                    self.assertGreater(len(payload), 250, name)
                for name in archive.namelist():
                    if name.endswith(".svg"):
                        root = ET.fromstring(archive.read(name))
                        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
                self.assertEqual(archive.read("logos/logo-primary.svg").decode("utf-8"), brand["logos"][0]["svg"])

    def test_zip_is_reproducible_for_same_brief(self):
        brand = generate_brand(EXAMPLES[0])
        self.assertEqual(build_zip(brand), build_zip(brand))
        # No timestamp dependency in the bytes: rebuilding from a new generation matches.
        self.assertEqual(build_zip(brand), build_zip(generate_brand(EXAMPLES[0])))

    def test_tokens_json_and_css_are_real_and_consistent(self):
        brand = generate_brand(EXAMPLES[1])
        archive = open_archive(brand)
        self.addCleanup(archive.close)
        data = json.loads(archive.read("tokens/brand-tokens.json").decode("utf-8"))
        self.assertEqual(data["brand"]["name"], "Morrow Studio")
        self.assertEqual(data["brand"]["seed"], "73192")
        self.assertEqual(data["semantic"], brand["palette"]["semantic"])
        self.assertEqual(data["contrastChecks"], brand["palette"]["checks"])
        self.assertEqual(data["files"], tokens_json(brand)["files"])
        self.assertEqual(len(data["files"]), 13)
        css = archive.read("tokens/brand-tokens.css").decode("utf-8")
        self.assertIn("--brand-primary: " + brand["palette"]["semantic"]["primary"] + ";", css)
        self.assertIn("--brand-accent:", css)
        self.assertIn("--brand-font-display:", css)
        self.assertIn("--brand-font-body:", css)
        self.assertIn(":root {", css)

    def test_guide_html_is_standalone_and_embeds_art(self):
        brand = generate_brand(EXAMPLES[0])
        archive = open_archive(brand)
        self.addCleanup(archive.close)
        guide = archive.read("brand-guide.html").decode("utf-8")
        self.assertTrue(guide.startswith("<!doctype html>"))
        self.assertIn("<title>山岚茶室 · 品牌手册 · BrandLoom</title>", guide)
        self.assertIn("data:image/svg+xml;base64,", guide)
        self.assertIn("WCAG 对比度检查", guide)
        self.assertIn("brand-tokens.css", guide)
        self.assertNotIn("<script", guide.lower())
        self.assertNotIn("http://", guide.replace("http://www.w3.org/", ""))
        self.assertNotIn("https://", guide)
        self.assertIn("山岚茶室", guide)

    def test_guide_markdown_links_to_existing_archive_files(self):
        brand = generate_brand(EXAMPLES[2])
        archive = open_archive(brand)
        self.addCleanup(archive.close)
        markdown = archive.read("brand-guide.md").decode("utf-8")
        self.assertIn("# Northbound Coffee · 品牌手册", markdown)
        self.assertIn("](logos/logo-primary.svg)", markdown)
        self.assertIn("](mockups/social-card.svg)", markdown)
        self.assertIn("WCAG 对比度检查", markdown)
        self.assertIn("## 05 · 文件清单", markdown)
        for name in ("logos/logo-primary.svg", "mockups/poster.svg", "tokens/brand-tokens.css"):
            self.assertIn("`" + name + "`", markdown)
            self.assertIn(name, archive.namelist())

    def test_readme_txt_lists_variants_and_honest_notes(self):
        brand = generate_brand(EXAMPLES[3])
        archive = open_archive(brand)
        self.addCleanup(archive.close)
        readme = archive.read("README.txt").decode("utf-8")
        self.assertIn("BrandLoom", readme)
        self.assertIn("形态种子：96024", readme)
        self.assertIn("logo-transparent.svg", readme)
        self.assertIn("转为轮廓", readme)
        self.assertIn("不包含 PNG/JPG", readme)

    def test_injection_names_never_become_markup_in_exports(self):
        payload = {
            "name": "</title><script>alert(1)</script>",
            "tagline": "<img src=x onerror=alert(2)>",
            "family": "monogram",
            "style": "minimal",
            "mood": "iris",
            "seed": "<seed&>",
        }
        # The seed has unsafe XML characters on purpose; it must be escaped in SVG
        # title/desc and must not become extra attributes.
        brand = generate_brand(payload)
        archive = open_archive(brand)
        self.addCleanup(archive.close)
        for name in archive.namelist():
            if name.endswith(".svg"):
                svg = archive.read(name).decode("utf-8")
                ET.fromstring(svg)
                self.assertNotIn("<script>alert", svg)
                self.assertNotIn("<img src=x", svg)
        guide_html = archive.read("brand-guide.html").decode("utf-8")
        self.assertNotIn("<script>alert(1)</script>", guide_html)
        self.assertNotIn("<img src=x onerror", guide_html)
        self.assertIn("&lt;/title&gt;&lt;script&gt;alert(1)&lt;/script&gt;", guide_html)
        guide_md = archive.read("brand-guide.md").decode("utf-8")
        self.assertNotIn("<script>alert(1)</script>", guide_md)
        self.assertNotIn("<img src=x onerror", guide_md)
        # Raw data is fine in JSON and plain text, but not as unescaped markup.
        tokens = json.loads(archive.read("tokens/brand-tokens.json").decode("utf-8"))
        self.assertEqual(tokens["brand"]["name"], payload["name"])
        self.assertEqual(tokens["brand"]["seed"], payload["seed"])

    def test_archive_entry_names_are_safe_ascii(self):
        brand = generate_brand({"name": "山岚 / 茶室 <script>", "family": "emblem", "style": "organic", "mood": "tide", "seed": "77"})
        archive = open_archive(brand)
        self.addCleanup(archive.close)
        for name in archive.namelist():
            self.assertNotIn("..", name)
            self.assertFalse(name.startswith("/"))
            self.assertTrue(all(ord(char) < 128 for char in name), name)
        self.assertTrue(brand["brand"]["zipName"].startswith("brandloom-"))
        self.assertTrue(brand["brand"]["zipName"].endswith(".zip"))
        self.assertEqual(set(archive.namelist()), EXPECTED_FILES)


if __name__ == "__main__":
    unittest.main()
