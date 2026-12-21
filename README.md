# ScholarForge

Write scientific books with Claude Code or Codex: research plans, sources checked against Crossref, OpenAlex
and arXiv, formulas checked with SymPy, figures, and HTML, EPUB, PDF and print-ready PDF built on your own
computer with Quarto and LuaLaTeX. ScholarForge reports what it could not verify; read and check a book before
you publish it.

Version 1.0.4. ScholarForge Pro: $20 a month, every feature, no page or project limits.
[Subscribe](https://scholarforge.scholarforge-ai.workers.dev/pricing). Books you already have stay readable, buildable and exportable without a
subscription.

## Install

Claude Code (2.1.275 or later):

```
/plugin marketplace add scholarforge-ai/scholarforge
/plugin install scholarforge@scholarforge
```

Claude Code fetches the plugin with Git. If it answers that the command `git` was not found, install Git (on
Windows: [Git for Windows](https://git-scm.com/download/win)), open a new terminal and repeat the commands. If
Windows does not know the command `claude`, its folder is missing from the Path; Claude Code's
[installation help](https://code.claude.com/docs/en/troubleshoot-install) shows how to add it.

Codex:

```
codex plugin marketplace add scholarforge-ai/scholarforge
codex plugin add scholarforge@scholarforge
```

Nothing else has to be installed by hand. On the first start the plugin downloads its own Python and its
libraries; Quarto and TinyTeX follow once your license key is active, or when a book you already have is built.
Everything goes into your user profile (about 1 GB in all, checksum-verified, no administrator rights). The first
start takes a few minutes, later starts take seconds. Java 11 or later is needed only to validate EPUB files.

## Update

Claude Code, in a terminal:

```
claude plugin marketplace update scholarforge
claude plugin update scholarforge@scholarforge
```

Without a terminal: run `/plugin` in Claude Code, open the Marketplaces tab, select scholarforge and choose Update
marketplace. The same menu turns on auto-update, so that new versions arrive by themselves.

Codex:

```
codex plugin marketplace upgrade scholarforge
codex plugin add scholarforge@scholarforge
```

Then restart Claude Code or Codex. The first start of a new version takes a few minutes again, because it downloads
its own libraries; those of the version before are deleted. Your license, your books and your settings stay.
[CHANGELOG.md](CHANGELOG.md) says what is new.

## Activate your subscription

After the payment the website shows your license key once. Give it to the assistant in Claude Code or Codex
("activate my ScholarForge license SFK-..."). If pasting with Ctrl+V does nothing in an older Windows console,
click the icon at the left end of its title bar and choose Edit, then Paste.

A key works on up to 3 devices. If you asked for a book before you had a key, the request is saved on your computer
and the book starts after the activation.

Manage or cancel the subscription: https://scholarforge.scholarforge-ai.workers.dev/manage. Lost your key or need help: https://scholarforge.scholarforge-ai.workers.dev/support or scholarforgesupport@gmail.com.

## Privacy

Book content stays on your computer. Scholarly databases (Crossref, OpenAlex, arXiv, Semantic Scholar, Open
Library) receive bibliographic queries only. The license server receives your license key, a hashed device
id and the app version. Details: https://scholarforge.scholarforge-ai.workers.dev/privacy.

## License

ScholarForge is proprietary software sold by Anna Chukhmara; see [LICENSE.md](LICENSE.md) and
[CHANGELOG.md](CHANGELOG.md). Payments are processed by Paddle, the merchant of record.
