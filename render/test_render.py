import contextlib
import io
import json
import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

import render

OUTLINE = """# Guide (draft for review, 2026-01-02)

Read [security.md](security.md) and **this**.

## 1. Lists & sync
- must: use `<id>` tags [RFC 9110 §13.1.1, §15.5.13, AIP-158]
- don't: guess
- should: do all of these:
  - first [AIP-155 says may; konnek level]
  - second

**Breaking:**
- a plain item

## Licence
- Errors: not a rule here
"""
SECURITY = "# Security\n\n## 1. Access\n- must: check\n\n```http\nA: <b>\n```\n\n## Licence\nFree to use.\n\n## Links\n- one\n"
EXAMPLES = """# Examples

## G1.1 use `<id>`
See S1.1.

```http
## not a heading
```

## G1.2 guess
Don't.

## G1.3 do all
- one

## S1.1 check
Always.
"""


BRAND = '<a class="brand" href="https://konnek.de">konnek</a>'


def read(name):
    return (render.ROOT / name).read_text(encoding="utf-8")


class Structure(HTMLParser):
    """Collects ids and anchors and fails on tags that are not closed in order."""
    VOID = {"meta", "link"}

    def __init__(self, page):
        super().__init__()
        self.stack, self.ids, self.anchors = [], [], []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag not in self.VOID:
            self.stack.append(tag)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if attrs.get("href", "").startswith("#"):
            self.anchors.append(attrs["href"][1:])

    def handle_endtag(self, tag):
        assert self.stack and self.stack[-1] == tag, f"</{tag}> closes {self.stack[-1:]}"
        self.stack.pop()


class RenderTest(unittest.TestCase):
    def check_structure(self, page):
        structure = Structure(page)
        self.assertEqual(structure.stack, [])
        self.assertEqual(len(structure.ids), len(set(structure.ids)), "duplicate ids")
        self.assertEqual(set(structure.anchors) - set(structure.ids), set(), "links that lead nowhere")

    def test_example_page_is_well_formed(self):
        page = render.render_page(OUTLINE, SECURITY, EXAMPLES, "")
        self.check_structure(page)
        self.assertIn("Draft for review, 2 January 2026.", page)
        self.assertIn("3 rules: 1 must, 1 should, 1 don’t", page)

    def test_real_files_lose_no_rule_and_every_rule_has_an_example(self):
        texts = [read("outline.md"), read("security.md")]
        page = render.render_page(*texts, read("examples.md"), read("render/style.css"))
        self.check_structure(page)
        expected = sum(len(re.findall(r"^- (?:must|should|don't): ", text, re.M)) for text in texts)
        self.assertEqual(page.count('class="lv"'), expected)
        self.assertEqual(page.count("<details>"), expected)

    def test_json_in_real_examples_is_valid(self):
        for block in re.findall(r"^```json\n(.*?)^```", read("examples.md"), re.M | re.S):
            with self.subTest(block=block):
                json.loads(block)

    def test_rule_with_code_and_linked_sources(self):
        page, sections = render.render_document(OUTLINE, "G")
        self.assertIn("<code>&lt;id&gt;</code>", page)
        self.assertIn('<a href="https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1">RFC 9110 §13.1.1</a>, '
                      '<a href="https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.13">§15.5.13</a>, '
                      '<a href="https://google.aip.dev/158">AIP-158</a>', page)
        self.assertEqual([rule[0] for rule in sections[0]["rules"]], ["G1.1", "G1.2", "G1.3"])

    def test_konnek_source_links_to_the_website(self):
        self.assertIn('<small><a href="https://google.aip.dev/155">AIP-155</a> says may; '
                      f'{BRAND} level</small>', render.render_document(OUTLINE, "G")[0])

    def test_webhook_and_owasp_sources_are_linked(self):
        self.assertEqual(
            render.link_sources("OWASP API1, OWASP ASVS 8.2.2, Standard Webhooks"),
            '<a href="https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/">'
            'OWASP API1</a>, '
            '<a href="https://github.com/OWASP/ASVS/blob/v5.0.0_release/5.0/en/0x17-V8-Authorization.md">'
            'OWASP ASVS 8.2.2</a>, '
            '<a href="https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md">'
            'Standard Webhooks</a>')

    def test_unknown_owasp_chapter_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "no link known for OWASP ASVS 99.1.1"):
            render.link_sources("OWASP ASVS 99.1.1")

    def test_real_rules_have_no_source_without_a_link_and_no_private_shorthand(self):
        page = render.render_page(read("outline.md"), read("security.md"), read("examples.md"), "")
        for source in re.findall(r"<small>(.*?)</small>", page):
            with self.subTest(source=source):
                self.assertIn("<a ", source)
                unlinked = re.sub(r"<a .*?</a>", "", source)
                self.assertNotRegex(unlinked, r"\bSW\b|OWASP|ASVS|API\d|AIP|RFC|Webhooks| level")

    def test_konnek_is_a_branded_link_wherever_it_is_mentioned(self):
        self.assertEqual(render.inline("Published by konnek."), f"Published by {BRAND}.")
        self.assertEqual(render.inline("[konnek](https://konnek.de) = us"), f"{BRAND} = us")
        self.assertIn(f"<h1>{BRAND} guide</h1>", render.render_document("# konnek guide", "G")[0])

    def test_konnek_inside_code_or_an_address_stays_as_it_is(self):
        self.assertEqual(render.inline("`konnek`"), "<code>konnek</code>")
        self.assertEqual(render.inline("https://konnek.de/en/"),
                         '<a href="https://konnek.de/en/">https://konnek.de/en/</a>')
        self.assertEqual(render.inline("info@konnek.de"), "info@konnek.de")

    def test_link_between_files_becomes_an_anchor(self):
        self.assertEqual(render.inline("[security.md](security.md)"), '<a href="#security">security page</a>')

    def test_rule_number_in_text_links_to_the_rule(self):
        self.assertEqual(render.inline("see S3.11."), 'see <a href="#S3.11">S3.11</a>.')

    def test_code_block_is_escaped(self):
        self.assertIn("<pre>A: &lt;b&gt;</pre>", render.render_document(SECURITY, "S")[0])

    def test_example_opens_under_its_rule(self):
        page, _ = render.render_document(OUTLINE, "G", render.read_examples(EXAMPLES))
        self.assertIn('<details><summary>Example</summary><p>See <a href="#S1.1">S1.1</a>.</p>\n'
                      '<pre>## not a heading</pre></details></div></li>', page)

    def test_example_comes_after_the_nested_list_of_its_rule(self):
        page, _ = render.render_document(OUTLINE, "G", render.read_examples(EXAMPLES))
        self.assertLess(page.index("<li>second</li>"), page.index("<li>one"))

    def test_page_explains_the_examples_and_can_open_them_all_at_once(self):
        page = render.render_page(OUTLINE, SECURITY, EXAMPLES, "")
        self.assertIn("Every rule has an example that you can open.", page)
        self.assertIn('<button id="all" type="button">Open all examples</button>', page)
        self.assertIn(f"<script>{render.SCRIPT}</script>\n</body>", page)

    def test_example_that_does_not_fit_its_rule_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "'G1.2 use' does not fit rule G1.2, which begins 'guess'"):
            render.render_document(OUTLINE, "G", render.read_examples("## G1.2 use"))

    def test_example_without_a_rule_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "no such rule: S9.1"):
            render.render_page(OUTLINE, SECURITY, EXAMPLES + "\n## S9.1 gone\nx", "")

    def test_two_examples_for_one_rule_are_an_error(self):
        with self.assertRaisesRegex(ValueError, "two examples for G1.1"):
            render.read_examples("## G1.1 use\n## G1.1 use")

    def test_title_is_the_logo_followed_by_api_guide(self):
        page = render.render_page(OUTLINE, SECURITY, EXAMPLES, "")
        self.assertIn('<header class="band"><p class="t"><a class="logo" href="https://konnek.de" '
                      'aria-label="konnek"><svg ', page)
        self.assertIn(">konnek</text></svg></a> API Guide</p>", page)
        self.assertIn("family=Space+Grotesk:wght@400;500", page)

    def test_licence_stands_directly_below_the_introduction_and_only_there(self):
        page = render.render_page(OUTLINE, SECURITY, EXAMPLES, "")
        self.assertIn('They exist only on this page.</p>\n<section id="licence"><h2>Licence</h2><p>Free to use.</p>'
                      '</section>\n<div class="map">', page)
        self.assertEqual(page.count("Free to use."), 1)
        self.assertNotIn("S-licence", page)
        self.assertIn('<h2 id="S-links">Links</h2>', page)

    def test_missing_licence_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "security.md: no section 'Licence'"):
            render.render_page(OUTLINE, "# Security\n\n## 1. Access\n- must: check", EXAMPLES, "")

    def test_page_description_uses_the_standard_meta_tag(self):
        page = render.render_page(OUTLINE, SECURITY, EXAMPLES, "")
        self.assertIn('<meta name="description" content="', page)

    def test_page_goes_to_the_target_folder_which_is_created(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "target" / "index.html"
            with mock.patch.object(render, "OUTPUT", output), mock.patch("sys.argv", ["render.py"]), \
                    contextlib.redirect_stdout(io.StringIO()):
                render.main()
            self.assertIn("<!DOCTYPE html>", output.read_text(encoding="utf-8"))
        self.assertEqual(render.OUTPUT, render.ROOT / "target" / "index.html")

    def test_misspelled_level_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "line 2: unknown level 'musst'"):
            render.render_document("## 1. A\n- musst: x", "G")

    def test_unclosed_code_block_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "never closed"):
            render.render_document("```\nx", "G")


if __name__ == "__main__":
    unittest.main()
