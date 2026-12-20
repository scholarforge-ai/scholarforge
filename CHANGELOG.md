# Changelog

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
