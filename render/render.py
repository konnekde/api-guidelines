#!/usr/bin/env python3
"""Render outline.md, security.md and examples.md into one HTML reading page (stdlib only).

usage: render.py [-o FILE]        default: target/index.html

Every "- must: ", "- should: " or "- don't: " line in a numbered section becomes a rule with a number:
G2.3 is the third rule of section 2 in the guide, S2.3 the same on the security page. The part of
examples.md headed "## G2.3 first words of the rule" opens under that rule. If number and words do not fit
together the renderer stops; a rule without an example only gets a warning. Only the Markdown used in the
files is supported: headings, paragraphs, lists, one nested list level, fenced code, `code`, **bold** and
[links](url). Colours and layout are in style.css.
"""
import argparse
import datetime
import html
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUTPUT = ROOT / "target" / "index.html"
LEVELS = {"must": "m", "should": "s", "don't": "d"}  # level -> CSS class
LEVEL_NAMES = {css: level for level, css in LEVELS.items()}
JUMP_BUTTON = ('<button type="button" aria-expanded="false" aria-controls="jump-panel" '
               'aria-label="Open the table of contents"><svg width="20" height="20" viewBox="0 0 16 16" '
               'fill="currentColor" aria-hidden="true"><path d="M5 3.5h9a.5.5 0 0 1 0 1H5a.5.5 0 0 1 0-1Zm0 4h9a.5.5 '
               '0 0 1 0 1H5a.5.5 0 0 1 0-1Zm0 4h9a.5.5 0 0 1 0 1H5a.5.5 0 0 1 0-1ZM2.5 3a.75.75 0 1 1 0 1.5.75.75 0 0 '
               '1 0-1.5Zm0 4a.75.75 0 1 1 0 1.5.75.75 0 0 1 0-1.5Zm0 4a.75.75 0 1 1 0 1.5.75.75 0 0 1 0-1.5Z">'
               '</path></svg></button>')
PAGES = {"outline.md": "#guide", "security.md": "#security"}  # links between the files -> anchors on the page
RFC = re.compile(r"RFC (\d+)( §[\d.]*\d(?:, §[\d.]*\d)*)?")
STANDARD_WEBHOOKS = "https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md"
OWASP_API = "https://owasp.org/API-Security/editions/2023/en/"
OWASP_API_PAGES = {
    "1": "0xa1-broken-object-level-authorization/",
    "2": "0xa2-broken-authentication/",
    "3": "0xa3-broken-object-property-level-authorization/",
    "4": "0xa4-unrestricted-resource-consumption/",
    "5": "0xa5-broken-function-level-authorization/",
    "6": "0xa6-unrestricted-access-to-sensitive-business-flows/",
    "7": "0xa7-server-side-request-forgery/",
    "8": "0xa8-security-misconfiguration/",
    "9": "0xa9-improper-inventory-management/",
    "10": "0xaa-unsafe-consumption-of-apis/",
}
OWASP_ASVS = "https://github.com/OWASP/ASVS/blob/v5.0.0_release/5.0/en/"
OWASP_ASVS_PAGES = {  # the chapters cited so far
    "4": "0x13-V4-API-and-Web-Service.md",
    "8": "0x17-V8-Authorization.md",
    "10": "0x19-V10-OAuth-and-OIDC.md",
    "14": "0x23-V14-Data-Protection.md",
    "15": "0x24-V15-Secure-Coding-and-Architecture.md",
    "16": "0x25-V16-Security-Logging-and-Error-Handling.md",
}
RULE_NUMBER =re.compile(r"(?<![\w.#])[GS]\d+\.\d+\b")
# BRAND and LOGO are proprietary to konnek.de and not covered by the Apache License of this repository, see NOTICE.
# The name in running text links to the website, styled as there; not in code, addresses or words like konnekde.
BRAND = '<a class="brand" href="https://konnek.de">konnek</a>'
BRAND_NAME = re.compile(r"(?<![\w./@-])konnek(?![\w-]|\.\w)")
# The wordmark of konnek.tech (konnekde.github.io/index.html); currentColor instead of #1b1b1b for the dark mode.
LOGO = ('<a class="logo" href="https://konnek.de" aria-label="konnek">'
        '<svg width="136" height="50" viewBox="0 0 136.432 49.88" aria-hidden="true">'
        '<rect x="0" y="43.56" width="132.432" height="2" rx="1" fill="#ff7a59"></rect>'
        '<text x="0" y="37.8" font-family="\'Space Grotesk\', sans-serif" font-weight="400" font-size="36" '
        'letter-spacing="1.2" fill="currentColor">konnek</text></svg></a>')
SCRIPT = """{
const button = document.getElementById("all"), examples = [...document.querySelectorAll(".rules details")];
const allOpen = () => examples.every(example => example.open);
const label = () => button.textContent = allOpen() ? "Close all examples" : "Open all examples";
button.addEventListener("click", () => {
  const open = !allOpen();
  for (const example of examples) example.open = open;
  label();
});
for (const example of examples) example.addEventListener("toggle", label);

// The floating table of contents: opens on click; a link, a click outside or Escape closes it.
const jump = document.querySelector(".jump"), toggle = jump.querySelector("button"), panel = document.getElementById("jump-panel");
const links = [...panel.querySelectorAll("a")], targets = links.map(link => document.getElementById(link.hash.slice(1)));
let current;
const mark = () => {  // the last section or rule whose beginning has reached the top of the window
  const passed = targets.findLastIndex(target => target.getBoundingClientRect().top <= 25);
  if (links[passed] === current) return;
  current?.removeAttribute("aria-current");
  current = links[passed];
  current?.setAttribute("aria-current", "location");
};
const show = open => {
  panel.hidden = !open;
  toggle.setAttribute("aria-expanded", open);
  toggle.setAttribute("aria-label", open ? "Close the table of contents" : "Open the table of contents");
  if (open && current) panel.scrollTop = current.offsetTop - panel.clientHeight / 3;
};
toggle.addEventListener("click", () => show(panel.hidden));
panel.addEventListener("click", event => { if (event.target.closest("a")) show(false); });
document.addEventListener("click", event => { if (!jump.contains(event.target)) show(false); });
document.addEventListener("keydown", event => {
  if (event.key !== "Escape" || panel.hidden) return;
  show(false);
  toggle.focus();
});
let waiting = false;
const later = () => {
  if (waiting) return;
  waiting = true;
  requestAnimationFrame(() => { waiting = false; mark(); });
};
addEventListener("scroll", later, {passive: true});
addEventListener("resize", later, {passive: true});
mark();
jump.hidden = false;
}"""


def link(url, text):
    return f'<a href="{html.escape(url)}">{text}</a>'


def link_rfc(match):
    """RFC 9110 §13.1.1, §15.5.13 -> one link per section."""
    url = f"https://www.rfc-editor.org/rfc/rfc{match[1]}.html"
    sections = re.findall(r"§([\d.]*\d)", match[2] or "")
    if not sections:
        return link(url, f"RFC {match[1]}")
    first = link(f"{url}#section-{sections[0]}", f"RFC {match[1]} §{sections[0]}")
    return ", ".join([first] + [link(f"{url}#section-{s}", f"§{s}") for s in sections[1:]])


def link_chapter(base, pages, match):
    if match[1] not in pages:
        raise ValueError(f"no link known for {match[0]}, add its page to render.py")
    return link(base + pages[match[1]], match[0])


def link_sources(text):
    text = BRAND_NAME.sub(BRAND, text)
    text = re.sub(r"AIP-(\d+)", lambda m: link(f"https://google.aip.dev/{m[1]}", m[0]), text)
    text = re.sub(r"OWASP API(\d+)", lambda m: link_chapter(OWASP_API, OWASP_API_PAGES, m), text)
    text = re.sub(r"OWASP ASVS (\d+)\.\d+\.\d+", lambda m: link_chapter(OWASP_ASVS, OWASP_ASVS_PAGES, m), text)
    text = text.replace("Standard Webhooks", link(STANDARD_WEBHOOKS, "Standard Webhooks"))
    return RFC.sub(link_rfc, text)


def inline(text, sources=False):
    """Markdown inside one line. With sources, a [..] at the end of the line becomes the small source line."""
    small = ""
    text = html.escape(text, quote=False)
    if sources and (match := re.search(r"\s\[([^\]]+)\]$", text)):
        text, small = text[:match.start()], f" <small>{link_sources(match[1])}</small>"

    kept = []  # finished HTML is parked here, so that later steps cannot change it

    def keep(markup):
        kept.append(markup)
        return f"\0{len(kept) - 1}\0"

    def markdown_link(match):
        if match[1] == "konnek":
            return keep(BRAND)
        label = "security page" if match[1] == "security.md" else match[1]
        return keep(link(PAGES.get(match[2], html.unescape(match[2])), label))

    text = re.sub(r"`([^`]+)`", lambda m: keep(f"<code>{m[1]}</code>"), text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", markdown_link, text)
    text = re.sub(r"https://[^\s<]+", lambda m: keep(link(html.unescape(m[0]), m[0])), text)
    text = BRAND_NAME.sub(lambda m: keep(BRAND), text)
    text = RULE_NUMBER.sub(lambda m: keep(link(f"#{m[0]}", m[0])), text)
    if sources and not small:
        text = RFC.sub(lambda m: keep(link_rfc(m)), text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    while "\0" in text:  # a link label can itself hold parked code
        text = re.sub("\0(\\d+)\0", lambda m: kept[int(m[1])], text)
    return text + small


def short_title(text):
    """The first clause of a rule for the table of contents: no source, no links, inline code kept."""
    kept = []  # code is parked, so that the cuts below cannot split it

    def keep(match):
        kept.append(f"<code>{html.escape(match[1], quote=False)}</code>")
        return f"\0{len(kept) - 1}\0"

    text = re.sub(r"`([^`]+)`", keep, text)
    text = re.sub(r"\s*\[[^\]]*\](?!\()", "", text)  # [source], with the space before it
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)  # [label](url) -> label
    text = re.split(r";|: | \(", text, maxsplit=1)[0].strip().removesuffix(":").strip()
    return re.sub("\0(\\d+)\0", lambda m: kept[int(m[1])], html.escape(text, quote=False))


def slug(prefix, heading):
    return f"{prefix}-" + re.sub("[^a-z0-9]+", "-", heading.lower()).strip("-")


def read_examples(markdown):
    """Split examples.md at its '## G2.3 first words' headings: {number: (first words, HTML)}."""
    parts = {}
    number, in_code = None, False
    for line in markdown.split("\n"):
        in_code ^= line.startswith("```")
        if line.startswith("## ") and not in_code:
            heading = re.fullmatch(r"## ([GS]\d+\.\d+) (.+)", line)
            if not heading:
                raise ValueError(f"examples.md: heading '{line}' is not '## <rule number> <first words>'")
            number = heading[1]
            if number in parts:
                raise ValueError(f"examples.md: two examples for {number}")
            parts[number] = (heading[2], [])
        elif number:
            parts[number][1].append(line)
    return {number: (words, render_document("\n".join(body), "")[0]) for number, (words, body) in parts.items()}


def render_example(number, text, examples):
    """The part that opens under a rule, or nothing if there is no example for it."""
    if number not in examples:
        return ""
    words, body = examples[number]
    if not text.startswith(words):
        raise ValueError(f"examples.md: '{number} {words}' does not fit rule {number}, which begins '{text[:60]}'")
    return f"<details><summary>Example</summary>{body}</details>"


def check_coverage(sections, examples):
    """An example for a rule that is gone is an error; a rule without an example is only worth a warning."""
    numbers = [number for section in sections for number, _, _ in section["rules"]]
    if unused := [number for number in examples if number not in numbers]:
        raise ValueError(f"examples.md: no such rule: {', '.join(unused)}")
    if missing := [number for number in numbers if number not in examples]:
        print(f"warning: no example for {', '.join(missing)}", file=sys.stderr)


def render_document(markdown, prefix, examples=None):
    """Return the page's HTML and its sections: [{id, title, rules: [(number, class, text)]}]."""
    out, sections = [], []
    open_tags = []  # closing tags of the list we are in, innermost last
    section_number = None

    def close(keep=0):
        while len(open_tags) > keep:
            out.append(open_tags.pop())

    lines = markdown.split("\n")
    position = 0
    while position < len(lines):
        line = lines[position]
        rule = re.match(r"- ([A-Za-z']+): (.*)", line) if section_number else None
        if rule and rule[1] not in LEVELS:
            raise ValueError(f"line {position + 1}: unknown level '{rule[1]}', expected must, should or don't")
        if line.startswith("# "):
            close()
            out.append(f"<h1>{inline(line[2:])}</h1>")
        elif line.startswith("## "):
            close()
            title = line[3:]
            number = re.match(r"(\d+)\. ", title)
            section_number = number[1] if number else None
            sections.append({"id": slug(prefix, title), "title": title, "rules": []})
            out.append(f'<h2 id="{sections[-1]["id"]}">{inline(title)}</h2>')
        elif line.startswith("```"):
            close()
            start = position + 1
            position = start
            while position < len(lines) and not lines[position].startswith("```"):
                position += 1
            if position == len(lines):
                raise ValueError(f"line {start}: code block is never closed")
            out.append("<pre>" + html.escape("\n".join(lines[start:position])) + "</pre>")
        elif rule:
            if open_tags[:1] != ["</ul><!--rules-->"]:
                close()
                out.append('<ul class="rules">')
                open_tags.append("</ul><!--rules-->")
            close(keep=1)
            rules = sections[-1]["rules"]
            rule_id, css = f"{prefix}{section_number}.{len(rules) + 1}", LEVELS[rule[1]]
            rules.append((rule_id, css, rule[2]))
            out.append(f'<li id="{rule_id}" class="{css}"><a class="no" href="#{rule_id}">{rule_id}</a>'
                       f'<b class="lv">{rule[1]}</b><div>{inline(rule[2], sources=True)}')
            open_tags.append(render_example(rule_id, rule[2], examples or {}) + "</div></li>")
        elif line.startswith("  - ") and open_tags:
            if len(open_tags) == 2:
                out.append("<ul>")
                open_tags.append("</ul>")
            out.append(f"<li>{inline(line[4:], sources=True)}</li>")
        elif line.startswith("- "):
            if open_tags[:1] != ["</ul>"]:
                close()
                out.append("<ul>")
                open_tags.append("</ul>")
            close(keep=1)
            out.append(f"<li>{inline(line[2:], sources=True)}")
            open_tags.append("</li>")
        elif line.strip():
            close()
            out.append(f"<p>{inline(line)}</p>")
        position += 1
    close()
    return "\n".join(out).replace("<!--rules-->", ""), sections


def rule_lines(section):
    """One line per rule: number, level in its colour and short title, all one link to the rule."""
    lines = "".join(
        f'<li class="{css}"><a href="#{number}"><span class="no">{number}</span><b class="lv">{LEVEL_NAMES[css]}</b>'
        f'<span class="what">{short_title(text)}</span></a></li>' for number, css, text in section["rules"])
    return f"<ul>{lines}</ul>"


def rule_map(title, anchor, sections):
    """The table of contents at the top: the sections that have rules, only the first of them open."""
    def part(index, section):
        rules = len(section["rules"])
        opened = " open" if index == 0 else ""
        return (f'<li><details class="part"{opened}><summary>{html.escape(section["title"], quote=False)} '
                f'<span class="no">{rules} rule{"" if rules == 1 else "s"}</span></summary>'
                f'{rule_lines(section)}</details></li>')

    classes = [css for section in sections for _, css, _ in section["rules"]]
    count = (f'{len(classes)} rules: {classes.count("m")} must, {classes.count("s")} should, '
             f'{classes.count("d")} don’t')
    parts = "".join(part(index, section) for index, section in enumerate(s for s in sections if s["rules"]))
    return f'<div><h2><a href="#{anchor}">{title}</a></h2><p>{count}</p><ul class="contents">{parts}</ul></div>'


def jump_list(title, anchor, sections):
    """Every section of one text, rules below the ones that have some."""
    items = "".join(
        f'<li><a href="#{section["id"]}">{html.escape(section["title"], quote=False)}</a>'
        f'{rule_lines(section) if section["rules"] else ""}</li>' for section in sections)
    return f'<p><a href="#{anchor}">{title}</a></p><ul class="contents">{items}</ul>'


def floating_contents(guide_sections, secure_sections):
    return (f'<div class="jump" hidden>{JUMP_BUTTON}<div id="jump-panel" role="navigation" '
            f'aria-label="Contents, always at hand" hidden>{jump_list("Guide", "guide", guide_sections)}'
            f'{jump_list("Security page", "security", secure_sections)}</div></div>')


def draft_date(markdown):
    """'(draft for review, 2026-12-22)' in the first line -> '22 December 2026'."""
    match = re.search(r"\d{4}-\d\d-\d\d", markdown.split("\n", 1)[0])
    if not match:
        raise ValueError("outline.md: no date (YYYY-MM-DD) in the first line")
    date = datetime.date.fromisoformat(match[0])
    return f"{date.day} {date:%B %Y}"


def take_licence(security):
    """Split the section 'Licence' off security.md, it stands at the top of the page: (the rest, its HTML)."""
    match = re.search(r"^## Licence\n(.*?)(?=^## |\Z)", security, re.M | re.S)
    if not match:
        raise ValueError("security.md: no section 'Licence'")
    return security[:match.start()] + security[match.end():], render_document(match[1], "")[0]


def render_page(outline, security, examples, css):
    examples = read_examples(examples)
    security, licence = take_licence(security)
    guide, guide_sections = render_document(outline, "G", examples)
    secure, secure_sections = render_document(security, "S", examples)
    check_coverage(guide_sections + secure_sections, examples)
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>konnek API guide draft</title>
<meta name="description" content="Reading view of the draft konnek API guide for small SaaS developers and its companion security page. Shows every must, should and don't rule with a number, linked sources and an example that opens on click, plus a table of contents with every rule marked in the colour of its level. Also known as API style guide, REST guideline or API design rules.">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=Space+Grotesk:wght@400;500&display=swap">
<style>{css}</style></head><body>
<header class="band"><p class="t">{LOGO} API Guide</p><p class="lead">Draft for review, {draft_date(outline)}. Two texts: the guide, and a security page that it links to. The table of contents lists every rule; select one to jump there. Every rule has an example that you can open. Quote the rule numbers, such as G2.3, when you want something changed. They exist only on this page.</p>
<section id="licence"><h2>Licence</h2>{licence}</section>
<div class="map" role="navigation" aria-label="Contents">{rule_map("Guide", "guide", guide_sections)}{rule_map("Security page", "security", secure_sections)}</div>
<p class="key"><button id="all" type="button">Open all examples</button></p></header>
<main><article class="band" id="guide">{guide}</article><article class="band alt" id="security">{secure}</article></main>
{floating_contents(guide_sections, secure_sections)}
<script>{SCRIPT}</script>
</body></html>
'''


def main():
    parser = argparse.ArgumentParser(description="Render outline.md, security.md and examples.md into one page.")
    parser.add_argument("-o", "--output", type=Path, default=OUTPUT, metavar="FILE")
    output = parser.parse_args().output
    sources = (ROOT / "outline.md", ROOT / "security.md", ROOT / "examples.md", HERE / "style.css")
    page = render_page(*(path.read_text(encoding="utf-8") for path in sources))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page, encoding="utf-8")
    print(output.resolve())


if __name__ == "__main__":
    main()
