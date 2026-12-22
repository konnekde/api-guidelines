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


def all_rules(sections):
    return [rule for section in sections for rule in section["rules"]]


def title_of(text):
    return render.short_title(text)


# Rule text (its beginning) -> short title, from the design the owner approved.
APPROVED_TITLES = [
    ("name resources as plural nouns", "name resources as plural nouns"),
    ("use opaque page tokens;", "use opaque page tokens"),
    ("define what PATCH does:", "define what PATCH does"),
    ("return an `ETag` and honour `If-Match`;", "return an <code>ETag</code> and honour <code>If-Match</code>"),
    ("send times in UTC, ending in `Z`;", "send times in UTC, ending in <code>Z</code>"),
    ("use correct status codes [RFC 9110];", "use correct status codes"),
    ("publish the timeout (", "publish the timeout"),
    ("major version in the path (`/v1`);", "major version in the path"),
    ("publish what counts as a breaking change;", "publish what counts as a breaking change"),
    ("publish an OpenAPI description;", "publish an OpenAPI description"),
    ("support and enforce PKCE (S256)", "support and enforce PKCE"),
    ("match redirect URIs exactly;", "match redirect URIs exactly"),
    ("use the password grant [RFC 9700 §2.4] or", "use the password grant or the implicit grant"),
    ("if you offer API keys as a fallback,", "if you offer API keys as a fallback, follow all of these rules"),
    ("keep access tokens short-lived (", "keep access tokens short-lived"),
    ("offer narrow permissions (scopes)", "offer narrow permissions"),
    ("sign every delivery (", "sign every delivery"),
    ("answer every bad token or API key with 401,",
     "answer every bad token or API key with 401, a <code>WWW-Authenticate</code> header with "
     '<code>error="invalid_token"</code>, and a request ID'),
    ("use 403 only when the credential is valid but lacks a permission,",
     "use 403 only when the credential is valid but lacks a permission, and name the missing permission"),
    ("tell the caller whether it is unknown, expired or revoked;",
     "tell the caller whether it is unknown, expired or revoked"),
    ("redirect API calls from HTTP to HTTPS;", "redirect API calls from HTTP to HTTPS"),
    ("retry with growing delays over days;", "retry with growing delays over days"),
    ("keep the external ID unique per customer;", "keep the external ID unique per customer"),
    ("accept a wrong value or an unknown field and carry on silently;",
     "accept a wrong value or an unknown field and carry on silently"),
    ('filter by "changed since"', 'filter by "changed since"'),
    ("accept the caller's own external ID", "accept the caller's own external ID and filter by it"),
    ("give every list a fixed order with a unique tie-breaker,",
     "give every list a fixed order with a unique tie-breaker, for example change time, then ID"),
]


TOC_OUTLINE = """# Guide (draft for review, 2026-01-02)

## 1. A
- must: one [konnek]

## 2. B
- should: two (`x`) [konnek]
- don't: three

## Plain
Text.

## 3. C
- must: four

## 4. D
- must: five
"""

TOC_EXAMPLES = "".join(f"## {number} {first}\nx\n\n" for number, first in (
    ("G1.1", "one"), ("G2.1", "two"), ("G2.2", "three"), ("G3.1", "four"), ("G4.1", "five"), ("S1.1", "check")))


def rule_line(number, css, level, short):
    return (f'<li class="{css}"><a href="#{number}"><span class="no">{number}</span>'
            f'<b class="lv">{level}</b><span class="what">{short}</span></a></li>')


def between(page, start, end):
    first = page.index(start) + len(start)
    return page[first:page.index(end, first)]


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
        self.assertEqual(between(page, "<main>", "</main>").count('class="lv"'), expected)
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
                      '</section>\n<div class="map" role="navigation" aria-label="Contents">', page)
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

    # ---- short titles for the table of contents ----

    def test_short_title_drops_the_source_and_cuts_before_semicolon_or_bracket(self):
        title = render.short_title
        self.assertEqual(title("name resources as plural nouns (`/contacts/{id}`) [AIP-122]"),
                         "name resources as plural nouns")
        self.assertEqual(title("use opaque page tokens; only an empty next token means the end [AIP-158]"),
                         "use opaque page tokens")
        self.assertEqual(title("sign every delivery (event ID, timestamp, body) [Standard Webhooks]"),
                         "sign every delivery")

    def test_short_title_loses_the_source_even_when_it_holds_a_semicolon_or_bracket(self):
        self.assertEqual(title_of("answer 401 and a request ID [RFC 9110 §15.5.2; RFC 6750 (3) says so, konnek]"),
                         "answer 401 and a request ID")

    def test_short_title_loses_an_inline_source_and_its_space(self):
        self.assertEqual(title_of("use the password grant [RFC 9700 §2.4] or the implicit grant [RFC 9700 §2.1.2, konnek]"),
                         "use the password grant or the implicit grant")

    def test_short_title_loses_a_trailing_colon(self):
        self.assertEqual(title_of("if you offer keys, follow all of these rules:"), "if you offer keys, follow all of these rules")

    def test_short_title_is_cut_at_a_colon_that_introduces_the_explanation(self):
        # The approved design shows "define what PATCH does" for a rule that has no semicolon or bracket.
        self.assertEqual(title_of("define what PATCH does: a missing field stays unchanged, `null` clears it [RFC 7396]"),
                         "define what PATCH does")

    def test_short_title_keeps_inline_code_and_never_cuts_inside_it(self):
        self.assertEqual(title_of("return an `ETag` and honour `If-Match`; answer 412 [RFC 9110]"),
                         "return an <code>ETag</code> and honour <code>If-Match</code>")
        self.assertEqual(title_of("send `a; b (c)` in UTC; more [konnek]"), "send <code>a; b (c)</code> in UTC")
        self.assertEqual(title_of("send `<id>` back"), "send <code>&lt;id&gt;</code> back")

    def test_short_title_keeps_quotes_and_apostrophes_literal(self):
        self.assertEqual(title_of('filter by "changed since" [konnek]'), 'filter by "changed since"')
        self.assertEqual(title_of("accept the caller's own ID [konnek]"), "accept the caller's own ID")

    def test_short_title_has_no_links_of_any_kind(self):
        self.assertEqual(title_of("ask konnek, see S1.1 or https://konnek.de/x or [the page](page.md) [AIP-122]"),
                         "ask konnek, see S1.1 or https://konnek.de/x or the page")

    def test_short_titles_of_the_real_rules_match_the_approved_examples(self):
        rules = {}
        for name, prefix in (("outline.md", "G"), ("security.md", "S")):
            for number, _, text in all_rules(render.render_document(read(name), prefix)[1]):
                rules[number] = text
        for start, expected in APPROVED_TITLES:
            with self.subTest(start=start):
                found = [text for text in rules.values() if text.startswith(start)]
                self.assertEqual(len(found), 1, f"{len(found)} rules begin with {start!r}")
                self.assertEqual(render.short_title(found[0]), expected)

    def test_every_real_short_title_is_clean(self):
        for name, prefix in (("outline.md", "G"), ("security.md", "S")):
            for number, _, text in all_rules(render.render_document(read(name), prefix)[1]):
                with self.subTest(rule=number):
                    short = render.short_title(text)
                    plain = re.sub(r"<code>.*?</code>", "", short)
                    self.assertTrue(plain.strip())
                    self.assertNotRegex(plain, r"<a |\[|\]|;| \(|:$")

    # ---- the table of contents in the header ----

    def test_map_is_a_navigation_with_one_column_per_text_and_a_count(self):
        page = render.render_page(TOC_OUTLINE, SECURITY, TOC_EXAMPLES, "")
        self.assertIn('<div class="map" role="navigation" aria-label="Contents">'
                      '<div><h2><a href="#guide">Guide</a></h2><p>5 rules: 3 must, 1 should, 1 don’t</p>'
                      '<ul class="contents">', page)
        self.assertIn('<div><h2><a href="#security">Security page</a></h2><p>1 rules: 1 must, 0 should, 0 don’t</p>'
                      '<ul class="contents">', page)

    def test_map_has_one_part_per_section_with_rules_and_one_line_per_rule(self):
        page = render.render_page(TOC_OUTLINE, SECURITY, TOC_EXAMPLES, "")
        guide = between(page, '<ul class="contents">', "</ul></div>")
        self.assertIn('<li><details class="part" open><summary>1. A <span class="no">1 rule</span></summary><ul>'
                      + rule_line("G1.1", "m", "must", "one") + "</ul></details></li>", guide)
        self.assertIn('<li><details class="part" open><summary>2. B <span class="no">2 rules</span></summary><ul>'
                      + rule_line("G2.1", "s", "should", "two")
                      + rule_line("G2.2", "d", "don't", "three") + "</ul></details></li>", guide)

    def test_map_opens_the_first_two_sections_with_rules_of_each_column_and_skips_sections_without(self):
        page = render.render_page(TOC_OUTLINE, SECURITY, TOC_EXAMPLES, "")
        header = between(page, '<div class="map"', '<p class="key">')
        self.assertEqual(re.findall(r'<details class="part"( open)?><summary>(\d)\.', header),
                         [(" open", "1"), (" open", "2"), ("", "3"), ("", "4"), (" open", "1")])
        self.assertNotIn("Plain", header)

    def test_map_has_no_colour_squares_and_no_legend(self):
        page = render.render_page(TOC_OUTLINE, SECURITY, TOC_EXAMPLES, "")
        header = between(page, "<header", "</header>")
        self.assertNotIn("<i ", header)
        self.assertNotIn("aria-label=\"Rule ", header)
        self.assertIn('<p class="key"><button id="all" type="button">Open all examples</button></p></header>', page)

    def test_map_rule_lines_have_no_links_except_their_own(self):
        page = render.render_page(read("outline.md"), read("security.md"), read("examples.md"), "")
        header = between(page, '<div class="map"', '<p class="key">')
        for line in re.findall(r'<span class="what">.*?</span>', header):
            with self.subTest(line=line):
                self.assertNotIn("<a ", line)

    def test_real_map_lists_every_rule_once_with_its_section_count(self):
        page = render.render_page(read("outline.md"), read("security.md"), read("examples.md"), "")
        header = between(page, '<div class="map"', '<p class="key">')
        self.assertEqual(header.count('<b class="lv">'), page.count('<li id="'))
        for count, rules in re.findall(r'<span class="no">(\d+) rules?</span></summary><ul>(.*?)</ul></details>', header):
            self.assertEqual(int(count), rules.count('<b class="lv">'))

    # ---- the rest of the page ----

    def test_articles_have_no_scroll_navigation_of_their_own(self):
        page = render.render_page(TOC_OUTLINE, SECURITY, TOC_EXAMPLES, "")
        self.assertNotIn('class="scroll"', page)
        self.assertNotIn("<nav", page)
        self.assertIn('<main><article class="band" id="guide"><h1>', page)
        self.assertIn('</article><article class="band alt" id="security"><h1>', page)
        self.assertFalse(hasattr(render, "navigation"))

    def test_lead_and_description_describe_the_table_of_contents(self):
        page = render.render_page(OUTLINE, SECURITY, EXAMPLES, "")
        self.assertIn("The table of contents lists every rule; select one to jump there. "
                      "Every rule has an example that you can open.", page)
        self.assertNotIn("Each square", page)
        self.assertIn("plus a table of contents with every rule marked in the colour of its level. "
                      "Also known as API style guide", page)
        self.assertNotIn("colour-coded map", page)

    # ---- the floating table of contents ----

    def jump_of(self, page):
        return between(page, '</main>\n<div class="jump" hidden>', "</div>\n<script>")

    def test_jump_stands_between_main_and_script_with_its_button_and_panel(self):
        page = render.render_page(TOC_OUTLINE, SECURITY, TOC_EXAMPLES, "")
        jump = self.jump_of(page)
        self.assertTrue(jump.startswith(
            '<button type="button" aria-expanded="false" aria-controls="jump-panel" '
            'aria-label="Open the table of contents"><svg width="20" height="20" viewBox="0 0 16 16" '
            'fill="currentColor" aria-hidden="true"><path d="M5 3.5h9a.5.5'))
        self.assertIn('</svg></button><div id="jump-panel" role="navigation" aria-label="Contents, always at hand" '
                      'hidden><p><a href="#guide">Guide</a></p><ul class="contents">', jump)
        self.assertTrue(jump.endswith("</ul></div>"))

    def test_jump_lists_every_section_of_both_texts_with_rules_below_the_ones_that_have_some(self):
        page = render.render_page(TOC_OUTLINE, SECURITY, TOC_EXAMPLES, "")
        jump = self.jump_of(page)
        self.assertIn('<li><a href="#G-1-a">1. A</a><ul>' + rule_line("G1.1", "m", "must", "one") + "</ul></li>", jump)
        self.assertIn('<li><a href="#G-plain">Plain</a></li>', jump)
        self.assertIn('<li><a href="#G-4-d">4. D</a><ul>' + rule_line("G4.1", "m", "must", "five") + "</ul></li>", jump)
        self.assertIn('</ul><p><a href="#security">Security page</a></p><ul class="contents">'
                      '<li><a href="#S-1-access">1. Access</a><ul>' + rule_line("S1.1", "m", "must", "check")
                      + '</ul></li><li><a href="#S-links">Links</a></li></ul></div>', jump + "</div>")

    def test_jump_has_no_licence_and_its_lines_are_those_of_the_map(self):
        page = render.render_page(TOC_OUTLINE, SECURITY, TOC_EXAMPLES, "")
        jump = self.jump_of(page)
        self.assertNotIn("icence", jump)
        self.assertNotIn("<details", jump)
        header = between(page, '<div class="map"', '<p class="key">')
        self.assertEqual(re.findall(r'<li class="[msd]">.*?</li>', jump), re.findall(r'<li class="[msd]">.*?</li>', header))

    def test_jump_links_every_section_of_the_real_texts(self):
        page = render.render_page(read("outline.md"), read("security.md"), read("examples.md"), "")
        headings = re.findall(r'<h2 id="([GS]-[^"]*)"', page)
        in_jump = re.findall(r'<li><a href="#([GS]-[^"]*)">', self.jump_of(page))
        self.assertEqual(in_jump, headings)
        self.assertIn("G-where-we-differ-from-google", in_jump)
        self.assertIn("S-links", in_jump)
        self.assertNotIn("S-licence", in_jump)

    def test_jump_only_links_to_things_that_exist(self):
        for texts in ((OUTLINE, SECURITY, EXAMPLES), (read("outline.md"), read("security.md"), read("examples.md"))):
            self.check_structure(render.render_page(*texts, ""))

    # ---- what konnek.tech needs from the page ----

    def test_page_keeps_to_what_the_site_parses(self):
        page = render.render_page(read("outline.md"), read("security.md"), read("examples.md"), read("render/style.css"))
        for tag in ("style", "body", "script"):
            with self.subTest(tag=tag):
                self.assertEqual(len(re.findall(f"<{tag}[ >]", page)), 1)
                self.assertEqual(page.count(f"<{tag}>"), 1)
        self.assertNotIn('id="main"', page)
        self.assertNotIn('id="copy-status"', page)

    def test_script_opens_only_the_examples_and_runs_the_floating_contents(self):
        script = render.SCRIPT
        self.assertIn('querySelectorAll(".rules details")', script)  # not the parts of the map
        self.assertNotIn('querySelectorAll("details")', script)
        self.assertIn('getElementById("jump-panel")', script)
        self.assertIn("jump.hidden = false;", script)
        self.assertNotIn("</script", script)

    def test_style_has_the_table_of_contents_and_not_the_squares_or_scroll_bar(self):
        css = read("render/style.css")
        for selector in (".contents", ".jump", "#jump-panel", ".map summary"):
            with self.subTest(selector=selector):
                self.assertIn(selector, css)
        self.assertNotIn(".scroll", css)
        self.assertNotIn(".key i", css)


if __name__ == "__main__":
    unittest.main()
