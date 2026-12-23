---
name: scholarforge-publish
description: Build, export and preflight a ScholarForge book — HTML, EPUB 3, PDF, print-ready PDF with cover (PDF/X-4 when achievable), LaTeX and Quarto sources; configure trim size, bleed, paper, colour and printer requirements.
---

# Publishing a ScholarForge book

- `configure_project(project_id, print_settings={...})` sets the print edition. Common keys: `trim` (`6x9in`,
  `7x10in`, `a4`, `b5`, or `170x240mm`), `bleed_mm` (3.175 = 0.125 in), `binding` (perfect, case, saddle, coil),
  `paper` (`kdp-white`, `kdp-cream`, `offset-80gsm`, … or `custom` with `ppi` / `page_thickness_mm` from the
  printer), `color` (`bw` or `color`), `pdfx` (true), `icc_profile` (`auto` = FOGRA39 from TeX, or a file the
  printer supplied), `margins`, `font_size_pt` (10.5; the other PDF has `fontsize` in `build_settings`),
  `chapter_start` (`right`: chapters open on a right-hand page and blank pages are added; `any`: no blank pages;
  `auto`: `any` for short books), `cover` (see below). Change layout only this way: never write layout commands
  into the text and never edit the built files.
- The front cover has a large title over a drawing of the book's subject; the print edition and the EPUB share it.
  Colours: `print_settings={"cover": {"background": "#000000", "text_color": "#FFFFFF", "accent": "#2F6BFF"}}`
  (the next build draws the picture again in them). You write the text on the back cover with the drawing; the
  user's own `back_text` replaces it (`""`: no text). Another picture: `configure_project(project_id,
  redraw_cover="what the user wants")`, then `next_task`, then build again. Look at it with
  `get_figure_preview(project_id, label="cover")`. Pass on the `cover_note` of `build_book` when there is one.
  Books begun before version 1.1.0 keep their plain cover (`design: classic`) until the user asks for a new one.
- `build_book(project_id, formats=[...])` rebuilds everything from the stored sources; it never asks you to rewrite
  text. Formats: html, epub, pdf, print, latex, quarto. It can take several minutes (LaTeX packages are installed
  automatically the first time).
- `preflight_report(project_id)` gives the independent checks: page geometry and boxes, fonts embedded, colour
  spaces, image resolution, annotations, PDF/X-4 identification, EPUB structure and epubcheck, HTML links.
  `preflight_report(project_id, file_path=...)` confirms that a file is one ScholarForge built, unchanged
  (exports/SHA256SUMS); hand over only such files.
- `build_book` reports the page counts; if the book is much longer than requested, say so and offer to shorten
  the text or change the print settings.
- `get_page_preview(project_id, format="print", pages="1-3")` shows built pages as images (at most 4 per call):
  look at the title page, a chapter opening, figures and the back matter before you describe the layout.
- `build_settings={"compact_back_matter": true}` puts glossary, notation and verification report into one
  appendix (`auto`: for books under 48 pages). The verification appendix tells readers what was checked: leave it
  in unless the user asks to remove it; `include_verification_appendix: false` needs `confirm=true` after the user
  agreed.
- Tell the user honestly what the preflight does not cover (ink limits, trapping, the printer's own profile) and
  that the printer's preflight is authoritative. A PDF is labelled PDF/X-4 only if it passes ScholarForge's checks.
- The spine width is computed from the real page count and the paper data: if the printer quotes pages-per-inch
  (PPI), set `paper: custom` and `ppi`.
