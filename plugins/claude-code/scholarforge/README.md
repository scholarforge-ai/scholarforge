# ScholarForge for Claude Code

ScholarForge is a Claude Code plugin for writing scientific books: textbooks, monographs, handbooks and lecture
notes. The assistant in Claude Code does the research and the writing; ScholarForge plans the work, checks the
sources against scholarly databases, checks formulas with SymPy, renders figures and builds HTML, EPUB, PDF and
print-ready PDF on your computer with Quarto and LuaLaTeX. It reports what it could not verify; read and check a
book before you publish it.

It runs as a local MCP server, so it works in Claude Code (in the terminal, the IDE extensions and the Code tab of the Claude desktop app), not in the claude.ai chat.

Version 1.0.4. Website: https://scholarforge.scholarforge-ai.workers.dev.

## Install

```
/plugin install scholarforge --marketplace scholarforge-ai/scholarforge
```

In Claude Code 2.1.275 or later, which fetches the plugin with Git: Git has to be installed. The first start downloads what the plugin needs (below) and takes a few minutes; later starts take seconds.

## Update

In a terminal:

```
claude plugin marketplace update scholarforge
claude plugin update scholarforge@scholarforge
```

Without a terminal: run `/plugin` in Claude Code, open the Marketplaces tab, select scholarforge and choose Update marketplace. The same menu turns on auto-update, so that new versions arrive by themselves.

Then restart Claude Code. The first start of a new version takes a few minutes again, because it downloads its own
libraries; those of the version before are deleted. Your license, your books and your settings stay.

## Examples

- "Write a graduate textbook on Bayesian statistics, about 120 pages, with worked examples and exercises."
- "Continue my linear algebra book and build the PDF and EPUB."
- "How reliable is my book? Show the verification report and fix the failed checks."

## Subscription

Writing and new projects need ScholarForge Pro ($20 a month, https://scholarforge.scholarforge-ai.workers.dev/pricing). Opening, reading, building and
exporting books you already have never need a subscription. After the payment the website shows your license
key once; give it to the assistant ("activate my ScholarForge license SFK-..."). A book you ask for before that
is saved as a request on your computer and starts after the activation. Manage or cancel the subscription at
https://scholarforge.scholarforge-ai.workers.dev/manage.

## What the plugin runs, downloads and sends

The plugin starts one local MCP server, `runtime/scholarforge` (`runtime/scholarforge.cmd` on Windows). Nothing
has to be installed by hand and no administrator rights are needed. It downloads about 1 GB in all into the
plugin's data folder and your user profile. On the first start:

- Python 3.13.18 from github.com/astral-sh/python-build-standalone, checked against the SHA-256 sums in
  `runtime/python.lock`;
- Python libraries from PyPI (pypi.org, files.pythonhosted.org) at the versions pinned in
  `runtime/constraints.txt`; the ScholarForge package itself ships in `runtime/wheels`. On Windows, if the
  plugin's data folder is too deep for the 260-character path limit, they go to `%LOCALAPPDATA%\ScholarForge\rt`.

Once a license key is active, or when a book you already have is built:

- Quarto from github.com/quarto-dev/quarto-cli, checked against its release checksums;
- TinyTeX (LuaLaTeX), installed by Quarto from GitHub; LaTeX packages a book needs are fetched from CTAN
  mirrors during a PDF build;
- epubcheck from github.com/w3c/epubcheck, only when Java 11 or later is installed.

While you work it connects to:

- api.crossref.org, api.openalex.org, export.arxiv.org, api.semanticscholar.org and openlibrary.org, with
  bibliographic queries only (titles, authors, identifiers), to verify sources;
- scholarforge-license.fly.dev, with your license key, a hashed device id and the app version, when you activate a key and
  from time to time to renew the subscription.

Book text, sources and files stay on your computer, in `Documents/ScholarForge` unless you choose another folder.

## Settings

One optional key, entered in the plugin's settings in Claude Code (`/plugin`), which keeps it in its secure storage: an OpenAlex API key (free from openalex.org) for higher lookup limits. ScholarForge does not read keys such as OPENALEX_API_KEY from your environment.

## Privacy, terms and support

Privacy policy: https://scholarforge.scholarforge-ai.workers.dev/privacy. Terms: https://scholarforge.scholarforge-ai.workers.dev/terms ([LICENSE.md](LICENSE.md)). Refunds: https://scholarforge.scholarforge-ai.workers.dev/refunds.
Support: https://scholarforge.scholarforge-ai.workers.dev/support or scholarforgesupport@gmail.com. ScholarForge is sold by Anna Chukhmara; payments are processed by Paddle, the
merchant of record.
