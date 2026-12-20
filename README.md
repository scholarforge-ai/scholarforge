# ScholarForge

Write scientific books with Claude Code or Codex: research plans, sources checked against Crossref, OpenAlex
and arXiv, formulas checked with SymPy, figures, and HTML, EPUB, PDF and print-ready PDF built on your own
computer with Quarto and LuaLaTeX. ScholarForge reports what it could not verify; read and check a book before
you publish it.

Version 1.0.2. ScholarForge Pro: $20 a month, every feature, no page or project limits.
[Subscribe](https://scholarforge.scholarforge-ai.workers.dev/pricing). Books you already have stay readable, buildable and exportable without a
subscription.

## Install

Claude Code (2.1.275 or later):

```
/plugin marketplace add scholarforge-ai/scholarforge
/plugin install scholarforge@scholarforge
```

Codex:

```
codex plugin marketplace add scholarforge-ai/scholarforge
codex plugin add scholarforge@scholarforge
```

Nothing else has to be installed by hand. On the first start the plugin downloads its own Python, its
libraries, Quarto and TinyTeX into your user profile (about 1 GB, checksum-verified, no administrator rights);
the first start takes a few minutes, later starts take seconds. Java 11 or later is needed only to validate
EPUB files.

## Activate your subscription

After the payment the website shows your license key once. Give it to the assistant in Claude Code or Codex
("activate my ScholarForge license SFK-..."). A key works on up to 3 devices.

Manage or cancel the subscription: https://scholarforge.scholarforge-ai.workers.dev/manage. Lost your key or need help: https://scholarforge.scholarforge-ai.workers.dev/support or scholarforgesupport@gmail.com.

## Privacy

Book content stays on your computer. Scholarly databases (Crossref, OpenAlex, arXiv, Semantic Scholar, Open
Library) receive bibliographic queries only. The license server receives your license key, a hashed device
id and the app version. Details: https://scholarforge.scholarforge-ai.workers.dev/privacy.

## License

ScholarForge is proprietary software sold by Anna Chukhmara; see [LICENSE.md](LICENSE.md) and
[CHANGELOG.md](CHANGELOG.md). Payments are processed by Paddle, the merchant of record.
