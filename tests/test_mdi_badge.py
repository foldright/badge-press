import base64
import sys
import unittest
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import mdi_badge as mb

SAMPLE_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
    '<path d="M0 0h24v24H0z"/></svg>'
)


class TestEscape(unittest.TestCase):
    def test_chinese_percent_encoded(self):
        self.assertEqual(mb.escape_text("文档"), "%E6%96%87%E6%A1%A3")

    def test_dash_and_underscore_doubled(self):
        self.assertEqual(mb.escape_text("a-b_c"), "a--b__c")

    def test_space_percent_encoded(self):
        self.assertEqual(mb.escape_text("在线 演示"), "%E5%9C%A8%E7%BA%BF%20%E6%BC%94%E7%A4%BA")

    def test_normalize_color_strips_hash(self):
        self.assertEqual(mb.normalize_color("#FF0000"), "FF0000")
        self.assertEqual(mb.normalize_color("blue"), "blue")


class TestInjectFill(unittest.TestCase):
    def test_inserts_fill_on_root_svg(self):
        out = mb.inject_fill(SAMPLE_SVG, "#ffffff")
        self.assertTrue(
            out.startswith(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="#ffffff">'
            )
        )
        self.assertIn('<path d="M0 0h24v24H0z"/></svg>', out)

    def test_replaces_existing_fill(self):
        svg = '<svg fill="#000" viewBox="0 0 24 24"><path d="M0 0"/></svg>'
        out = mb.inject_fill(svg, "#fff")
        self.assertIn('fill="#fff"', out)
        self.assertNotIn('fill="#000"', out)

    def test_replaces_single_quoted_fill(self):
        svg = "<svg fill='#000' viewBox='0 0 24 24'><path d='M0 0'/></svg>"
        out = mb.inject_fill(svg, "#fff")
        self.assertIn('fill="#fff"', out)
        self.assertNotIn("#000", out)

    def test_missing_svg_raises(self):
        with self.assertRaises(mb.BadgeError):
            mb.inject_fill("<div></div>")


class TestEncodeLogo(unittest.TestCase):
    def test_prefix_and_roundtrip(self):
        logo = mb.encode_logo(SAMPLE_SVG, "#ffffff")
        self.assertTrue(logo.startswith("data:image/svg%2bxml;base64,"))
        payload = logo[len("data:image/svg%2bxml;base64,"):]
        self.assertNotIn("+", payload)
        self.assertNotIn("/", payload)
        self.assertNotIn("=", payload)
        decoded = base64.b64decode(urllib.parse.unquote(payload)).decode("utf-8")
        self.assertEqual(decoded, mb.inject_fill(SAMPLE_SVG, "#ffffff"))


class TestBuildBadgeUrl(unittest.TestCase):
    def test_label_only(self):
        url = mb.build_badge_url(label="文档", color="blue")
        self.assertEqual(
            url, "https://img.shields.io/badge/%E6%96%87%E6%A1%A3-blue"
        )

    def test_label_message_color(self):
        url = mb.build_badge_url(label="文档", message="中文", color="blue")
        self.assertEqual(
            url,
            "https://img.shields.io/badge/%E6%96%87%E6%A1%A3-%E4%B8%AD%E6%96%87-blue",
        )

    def test_message_only_matches_shields_docs_example(self):
        url = mb.build_badge_url(message="just the message", color="8A2BE2")
        self.assertEqual(
            url, "https://img.shields.io/badge/just%20the%20message-8A2BE2"
        )

    def test_flat_style_omitted_from_url(self):
        url = mb.build_badge_url(label="x", color="blue", style="flat")
        self.assertEqual(url, "https://img.shields.io/badge/x-blue")

    def test_non_default_style_included(self):
        url = mb.build_badge_url(label="x", color="blue", style="for-the-badge")
        self.assertEqual(url, "https://img.shields.io/badge/x-blue?style=for-the-badge")

    def test_label_color_query_encoded(self):
        url = mb.build_badge_url(label="x", color="blue", label_color="#abcdef")
        self.assertEqual(url, "https://img.shields.io/badge/x-blue?labelColor=abcdef")

    def test_logo_appended(self):
        url = mb.build_badge_url(label="x", color="blue", logo="data:image/svg%2bxml;base64,AAA")
        self.assertEqual(url, "https://img.shields.io/badge/x-blue?logo=data:image/svg%2bxml;base64,AAA")

    def test_empty_label_and_message_raises(self):
        with self.assertRaises(mb.BadgeError):
            mb.build_badge_url(color="blue")


class TestMarkupShieldsSpec(unittest.TestCase):
    """对照 shields.io 官方 generate-image-markup.spec.ts 的期望输出。"""

    URL = "https://img.shields.io/badge"
    LINK = "https://example.com/example"

    def test_bare_link(self):
        self.assertEqual(mb.render_markup(self.URL, self.LINK, "Example", "url"), self.URL)

    def test_html(self):
        self.assertEqual(
            mb.render_markup(self.URL, self.LINK, "Example", "html"),
            '<a href="https://example.com/example"><img alt="Example" src="https://img.shields.io/badge"></a>',
        )
        self.assertEqual(
            mb.render_markup(self.URL, None, "", "html"),
            '<img src="https://img.shields.io/badge">',
        )

    def test_markdown(self):
        self.assertEqual(
            mb.render_markup(self.URL, None, "Example", "markdown"),
            "![Example](https://img.shields.io/badge)",
        )
        self.assertEqual(
            mb.render_markup(self.URL, self.LINK, "Example", "markdown"),
            "[![Example](https://img.shields.io/badge)](https://example.com/example)",
        )
        self.assertEqual(
            mb.render_markup(self.URL, None, "", "markdown"),
            "![](https://img.shields.io/badge)",
        )

    def test_re_structured_text(self):
        self.assertEqual(
            mb.render_markup(self.URL, None, "", "rst"),
            ".. image:: https://img.shields.io/badge",
        )
        self.assertEqual(
            mb.render_markup(self.URL, None, "Example", "rst"),
            ".. image:: https://img.shields.io/badge   :alt: Example",
        )
        self.assertEqual(
            mb.render_markup(self.URL, self.LINK, "Example", "rst"),
            ".. image:: https://img.shields.io/badge   :alt: Example   :target: https://example.com/example",
        )

    def test_render_asciidoc_attributes(self):
        self.assertEqual(mb.render_asciidoc_attributes(["abc", "123"], {}), "[abc,123]")
        self.assertEqual(
            mb.render_asciidoc_attributes(
                ["abc", "123", None], {"foo": "def", "bar": "hello, world!"}
            ),
            '["abc","123",None,foo="def",bar="hello, world!"]',
        )

    def test_asciidoc(self):
        self.assertEqual(
            mb.render_markup(self.URL, None, "", "asciidoc"),
            "image:https://img.shields.io/badge[]",
        )
        self.assertEqual(
            mb.render_markup(self.URL, None, "Example", "asciidoc"),
            "image:https://img.shields.io/badge[Example]",
        )
        self.assertEqual(
            mb.render_markup(self.URL, None, "Example, with comma", "asciidoc"),
            'image:https://img.shields.io/badge["Example, with comma"]',
        )
        self.assertEqual(
            mb.render_markup(self.URL, self.LINK, "Example", "asciidoc"),
            'image:https://img.shields.io/badge["Example",link="https://example.com/example"]',
        )

    def test_unknown_format_raises(self):
        with self.assertRaises(mb.BadgeError):
            mb.render_markup(self.URL, None, "", "unknown")


class TestPresets(unittest.TestCase):
    def test_repo_presets_load_and_unique(self):
        groups, presets = mb.load_presets()
        self.assertGreater(len(presets), 30)
        names = [p["name"] for p in presets]
        aliases = [p["alias"] for p in presets]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(aliases), len(set(aliases)))
        for p in presets:
            mb.validate_icon_name(p["icon"])
            self.assertTrue(p["color"])

    def test_find_preset_by_name_and_alias(self):
        _, presets = mb.load_presets()
        self.assertEqual(mb.find_preset(presets, "文档")["alias"], "docs")
        self.assertEqual(mb.find_preset(presets, "docs")["name"], "文档")
        with self.assertRaises(mb.BadgeError):
            mb.find_preset(presets, "no-such-preset")

    def test_invalid_icon_name_rejected(self):
        with self.assertRaises(mb.BadgeError):
            mb.validate_icon_name("../../etc/passwd")
        with self.assertRaises(mb.BadgeError):
            mb.validate_icon_name("File-Document")


if __name__ == "__main__":
    unittest.main()
