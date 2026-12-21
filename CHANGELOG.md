# Changelog

## 1.0.4

- An update no longer leaves the Python libraries of earlier versions on your disk (about 450 MB for each version).
  They are deleted once the new version runs. Your books and settings are kept in other folders and stay as they are.
- Figures and covers no longer leave their working files in the computer's temporary folder.
- The README and the install page say how to update.

## 1.0.3

- A book you ask for before you have a license key is no longer refused with an error: the request is saved on
  your computer, the assistant tells you how to subscribe, and the same book starts after the activation.
- Quarto and TinyTeX are downloaded once a license key is active (or when a book you already have is built), not
  on the first start. Trying the plugin takes much less time and disk space.
- TikZ drawings are used only when LuaLaTeX is installed, so figures no longer fail while it is being downloaded.
- Looking at several pages of a book at once no longer stops the plugin's server.
- Checks of long sums and other numeric values take a fraction of a second instead of up to a minute.
- If you ask for a printed book, the print edition is built from the start and the length is planned for the
  printed page.
- The font size of the print edition can be changed and is 10.5 pt for new books. Books you already have keep the
  size they were made with.
- Formula checks no longer fail on Windows when a check or its answer contains letters outside the Latin alphabet.
- The command line needs a subscription for new writing, as the plugin does. Reading, building and exporting do not.

## 1.0.2

- Windows: the first start no longer fails when the plugin's data folder is deeply nested (for example a long
  user name or a Claude Code profile in a custom folder). The Python libraries then go to
  `%LOCALAPPDATA%\ScholarForge\rt`.
- Website address: https://scholarforge.scholarforge-ai.workers.dev. The previous addresses forward there.

## 1.0.1

- New website address: https://www.scholarforge-ai.workers.dev (pricing, subscription management and support).
  The old address forwards there.

## 1.0.0

First release.

- Research plan, outline, chapters and preface written by Claude Code or Codex, with sources registered and
  checked against Crossref, OpenAlex, arXiv, Semantic Scholar and Open Library.
- Formulas, derivations and claims checked with SymPy where they can be stated as checks; a verification
  report lists what was checked, how, and what was not.
- Figures from code (Matplotlib, Graphviz, TikZ, SVG, Mermaid), reviewed from their rendered images.
- HTML, EPUB 3, PDF and print-ready PDF with cover (PDF/X-4 when achievable), LaTeX and Quarto sources, with
  a preflight report.
