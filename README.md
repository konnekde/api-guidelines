# konnek API guide

Rules for small SaaS teams that offer an HTTP API to integrators: how to design it, how to secure it, and what
integrators need so that their connection keeps working. Written by [konnek](https://konnek.de). This is a draft for
review.

| File | Content |
|---|---|
| [outline.md](outline.md) | The guide: resources, lists and sync, errors, webhooks, versioning |
| [security.md](security.md) | The security page: access to records, tokens, login, API keys, webhook signing, limits |
| [examples.md](examples.md) | One worked example for every rule |

Every rule is a **must**, a **should** or a **don't**, and names its source.

## Read it as one page

```
python3 render/render.py
```

This writes `target/index.html`, where every rule has a number and an example that you can open. It needs Python 3.12
or newer and nothing else. The page loads its fonts from Google Fonts.

If you add or move a rule, adjust the headings in `examples.md`: each one is the number of its rule and the rule's
first words. The renderer stops when they no longer match.

## Contributing

Turn on the git hooks once per clone, and run the tests before you commit:

```
git config core.hooksPath .githooks
python3 -m unittest discover -s render
```

## License

The texts and the code are licensed under the Apache License 2.0, see [LICENSE](LICENSE).

**The design is proprietary to konnek.de and not covered by that license.** This means the name konnek, the logo and
the visual design of the rendered page: `render/style.css` and the logo in `render/render.py`. All rights reserved. If
you publish your own version, use your own name, logo and design. See [NOTICE](NOTICE).

The rules are written in our own words and cite their sources. The licences of those sources are named in
[outline.md](outline.md#credit-to-google) and [security.md](security.md#licence).

Contact: <info@konnek.de>
