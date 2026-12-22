# How this project works

Notes for whoever works here next, person or agent. What the guide is and how to render it is in the
[README](README.md); this file has the rest: how the parts depend on each other, and what was decided and why.

## The files

| File | What it is | Depends on |
|---|---|---|
| `outline.md` | The guide. Its rules get the numbers G1.1, G1.2, … | – |
| `security.md` | The security page. Its rules get the numbers S1.1, S1.2, … | – |
| `examples.md` | One example per rule | The numbers and first words of the rules |
| `render/render.py` | Turns the three into `target/index.html`, Python standard library only | The exact line formats below |
| `render/style.css` | Colours and layout of the page | – |
| `render/test_render.py` | Tests of the renderer **and of the real texts** | All of the above |

`target/` is generated and git-ignored. Never edit it.

- **Numbers are counted, not written.** G2.3 is the third rule of section 2 in `outline.md`. A new rule in the middle
  shifts every rule after it in that section.
- **A rule is one line** in a section with a number (`## 2. Data, lists, sync`):
  `- must: text [source]`, `- should: …` or `- don't: …`. Parts of a rule are `  - ` lines below it.
- **An example** starts with `## G2.3 first words of the rule`. The words must be copied from the beginning of the rule
  exactly, backticks included.
- **The date** on the page is the one in the first line of `outline.md`. Change it in `security.md` too.
- **The section `## Licence`** in `security.md` is shown at the top of the page, not where it stands in the file.

| Mistake | What happens |
|---|---|
| Example heading does not fit its rule, or its rule is gone | Renderer stops |
| Two examples for one rule, or another `## ` heading in `examples.md` | Renderer stops |
| Level other than must, should, don't | Renderer stops |
| Code block never closed, date or `## Licence` missing | Renderer stops |
| New OWASP chapter without a link | Renderer stops: add its page to `OWASP_API_PAGES` or `OWASP_ASVS_PAGES` |
| Rule without an example | Renderer only warns, **the tests fail** |
| Invalid JSON in a `json` example, a source without a link | Only the tests notice |
| A number in running text ("see S3.11") that now means another rule | **Nothing notices**, see below |

## Add, change, move or remove a rule

1. Edit the rule in `outline.md` or `security.md`. A rule stands in one of them only, never in both.
2. Check that the source really says it, in the source itself. If it only allows or recommends it, write that down:
   `[RFC 9110 §15.5.4 allows it, konnek requires it]`.
3. Do the same in `examples.md`: add, change, move or delete the example, and correct the numbers of all later rules in
   that section.
4. Look for numbers in running text, in all three files, and correct them by hand:
   `grep -nE '\b[GS][0-9]+\.[0-9]+' outline.md security.md examples.md | grep -v ':## '`
5. If the change breaks existing APIs or a decision below, ask the owner first.
6. Run both commands, then open `target/index.html` and look at the rule and its example:

   ```
   python3 -m unittest discover -s render
   python3 render/render.py
   ```

There is no CI in this repository. Nobody else runs the tests, so run them before every commit.

## Decisions about the content

| Decision | Reason |
|---|---|
| Security rules are only in `security.md`; the guide links there | Each rule lives in one place, and the guide says plainly that it is not enough on its own |
| A bad token or key always gets 401 and `invalid_token`; the caller is never told whether it is unknown, expired or revoked | The reason helps an attacker. The exact one goes into the log, and the request ID leads support to it |
| Another customer's record gets 404, as if it did not exist | 403 would confirm that it exists. Google does it differently; we say so |
| 403 only for a valid credential that lacks a permission, and the permission is named | The integrator can fix that |
| Security sources are RFCs, OWASP and Standard Webhooks; the guide also uses Google's AIPs | Open, recognised sources that anyone can read |
| OWASP is cited, never copied or translated | Its texts are CC BY-SA, a copied passage would have to carry that licence |
| Our own rules are marked `[konnek]`, never "own" | A source has to name somebody; the renderer links it to konnek.de |
| Deliberately left out: see "Left out on purpose" in `outline.md` | Decided by the owner, do not add it back unasked |

**Wording.** Readers are small teams, many of them not native speakers.
- Short sentences and everyday words. "lose precision", not "inexactly".
- Say who asks for what: "recommends it, konnek requires it", not "konnek level".
- Write abbreviations out: "Standard Webhooks", not "SW". The tests refuse both of these.
- Every source is linked. The renderer does it for `RFC 9110 §13.1.1`, `AIP-158`, `OWASP API1`, `OWASP ASVS 8.2.2`,
  `Standard Webhooks` and `konnek`, when written exactly like this.
- All names, IDs, tokens and secrets in examples are invented.

## Design

- The name konnek is always a link to konnek.de with the coral line below it, as on the website. The renderer does this
  in texts, so write plain `konnek`. **Nothing else is underlined**; other links show by colour.
- The title is the logo followed by "API Guide", not the word konnek.
- The colours are those of konnek.tech (`:root` in `style.css` of `konnekde/konnekde.github.io`). The dark ones are mixed
  from them, because that site has no dark mode. If the site changes its colours, change them here.
- `render/style.css`, the logo and the name are proprietary to konnek.de, everything else is Apache 2.0. New files with
  design in them belong in [NOTICE](NOTICE) as well.

## The page on konnek.tech

https://konnek.tech/api-guidelines/ shows `target/index.html` between the header and footer of the site. The workflow in
`konnekde/konnekde.github.io` runs `render/render.py` from `main` every day, so **what is merged here is public by the
next day**. If the renderer stops, the old page stays online and that workflow turns red.

`scripts/render_guide.py` over there takes the page apart. Keep to this, or change both:

- exactly one `<style>`, one `<body>` and one inline `<script>`, all three without attributes
- no `id="main"` and no `id="copy-status"`, the site uses them
- `:root`, `html` and `body` are the only selectors for the whole page that it translates
- nothing from other hosts: it leaves out the Google Fonts link and replaces the font `Inter` by `Outfit`
- the site shows only the light colours

After a change to `style.css` or to the structure of the page, look at the embedded page too: the site's own styles can
show through. How to render it there is described in that repository.

## Changing the renderer

Tests first: write the test in `render/test_render.py`, see it fail, then change `render.py`. Standard library only.

## Git

- Turn on the hooks once per clone: `git config core.hooksPath .githooks`. They refuse commits that name an AI
  assistant as author or co-author. Such lines are not wanted here at all, also not in pull requests.
- Commit as `konnekde <info@konnek.de>`, set for this clone only. The remote uses the SSH alias of that account:
  `git@github.com-konnekde:konnekde/api-guidelines.git`.
- Work in the normal checkout, no git worktrees.
