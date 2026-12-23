# Changelog

Newest first. History before 1.1.0 was not tracked.

## v1.3.14 — 2026-12-23

- **Keep a PDF's good text when OCR cannot read its language.** One page of a PDF is read by
  OCR and compared with the PDF's own text, to find broken text layers. The OCR reads English
  unless `--lang` says otherwise, so on a Russian, Kazakh or Greek PDF no word matched, and good
  text was thrown away for gibberish, reported as done. The same happened to an English PDF
  with `--lang rus`, and to a Kazakh one with `--lang rus`. Now only words that Tesseract reads
  with a confidence of 80 or more count (`--ocr-check-confidence`), and when they are fewer
  than 30% of the words (`--ocr-check-share`) the check gives no verdict: the text is kept and
  the note names the `--lang` to use. Broken text is still rejected when the OCR is sure, for
  example Russian stored as `Êîíöåíòðàöèÿ` read with `--lang rus`. Chinese and Japanese are
  compared character by character. Compared on 45 real PDFs in Kazakh, Russian and English:
  all ten Russian ones were thrown away before with the default language and are kept now, and
  no text that was kept before is rejected.
- The README's install command names this version; it still said v1.2.1.

## v1.3.13a — 2026-12-23

- **Run the Windows separator test on every system.** It replaced `os.path` for the whole of
  Python, so on macOS and Linux the test could not create its temporary folder and ended in an
  error. Only batchocr's own `os` is replaced now. Tests only; the test still fails on 1.3.12.

## v1.3.13 — 2026-12-23

- **Repair PowerPoint and Word files on Windows.** The repair of absolute targets built names
  inside the zip with the system's path separator, so on Windows they got backslashes and
  Pandoc could not open the file.

## v1.3.12 — 2026-12-23

- **Write UTF-8 to standard output and error.** Redirected on Windows they used the system
  code page, so `--stdout` and `-` failed on characters it lacks, such as `é` on a Russian
  system.

## v1.3.11 — 2026-12-23

- **Stop garbling non-ASCII text on Windows.** Output from Tesseract, Pandoc, Poppler and
  the other programs, and text files, were decoded with the system code page, so Russian and
  Kazakh came out as mojibake on a Russian Windows. Programs are now read as UTF-8; a source
  file that is not valid UTF-8 is still read with the system code page.

## v1.3.10 — 2026-12-02

- **Recover missing PowerPoint slide text.** When Pandoc returns too little text, short slides
  are recovered from their XML with their notes. `--pptx-text-ratio` sets the letter ratio
  (default 0.5; 0 disables the fallback). The output log reports when recovery is used.
  A synthetic presentation tests slide order, notes and preservation of a complete slide.

## v1.3.9 — 2026-12-02

- **Continue a batch after a file fails.** Conversion failures no longer stop later files.
  The final stderr summary lists each failed file and its reason, and the exit status remains
  non-zero. A CLI test exercises two corrupt Office files followed by a valid document.

## v1.3.8 — 2026-12-01

- **Remove soft hyphens from Markdown.** Discretionary U+00AD marks survived conversion, and wrapped
  words could be split. Markdown removes the marks and joins words at the original soft wrap.
  CLI tests use PDF and text fixtures and verify that plain-text output still preserves U+00AD.

## v1.3.7 — 2026-12-01

- **Render a wrapped figure caption as one paragraph.** PDFs can store each caption line
  in a separate block. Markdown joins adjacent continuation blocks of the same size and
  renders the caption as prose between body paragraphs. The generated PDF test checks a
  three-line caption and the paragraph that follows it.

## v1.3.6 — 2026-12-01

- **Keep PDF figure captions in page order.** Captions stored after the body used to
  appear at the end of the page. Markdown places labelled figure captions using their text
  block coordinates, while keeping the body in its original reading order. A generated PDF
  test includes an image, a late-written caption and a second column.

## v1.3.5 — 2026-12-01

- **Accept HTTP and HTTPS document URLs.** Previously URLs were treated as local paths.
  Downloads are temporary and detected by content. The URL path supplies the output name,
  or `download` when empty. Credentials and redirects to other schemes are refused.
  `--max-download-mb N` defaults to 100 MiB and `--download-timeout SECONDS` sets a socket
  timeout that defaults to 60 seconds. Tests cover validation, bounded streaming and
  redirects, plus loopback downloads and cleanup when binding is available.

## v1.3.4 — 2026-12-01

- **Read a document from stdin with `-`.** Inputs previously needed a filesystem path.
  PDF and Office ZIP signatures select the format, with plain text as the fallback. Use
  `--from FORMAT` to override detection. The result goes to stdout and diagnostics to stderr.
  CLI tests cover text, PDF, DOCX, PPTX, the override and invalid argument combinations.

## v1.3.3 — 2026-12-01

- **Protect folder outputs in both modes.** Both already scanned the top level and merged
  by default. With an output directory, same-stem documents could silently skip or replace
  one another. Single-output names are now checked against one another and against the
  inputs before conversion. CLI tests cover both modes, non-recursive selection, the
  default merge, separate outputs and name collisions.

## v1.3.2 — 2026-12-01

- **Select PDF pages with `--pages SPEC`.** Text and Markdown previously processed the
  entire PDF unless preview was enabled. The option accepts 1-based numbers, inclusive
  ranges, and open ranges such as `7-`. Page markers retain their original numbers. The
  batch is validated before output is written. CLI tests cover both modes, selected image
  exports, out-of-range pages and non-PDF inputs.

## v1.3.1 — 2026-12-01

- **Choose a PDF image export folder with `--extract-images DIR`.** Previously
  `--export-images` always used `<output-stem>_assets/` next to the Markdown output. The
  new option creates DIR if needed and links to it from the Markdown. Both options can be
  supplied when their folders agree. The CLI test checks custom and default folders,
  relative links and conflicting options.

## v1.3.0 — 2026-12-01

- **Select the Tesseract executable with `--tesseract-path FILE`.** Previously OCR always
  used the program on PATH. Relative filenames resolve from the current directory. An
  invalid executable exits with status 2. The CLI test checks language discovery, image
  OCR and invalid paths with a generated executable.

## v1.2.6 — 2026-10-16

- **Office lock files are skipped.** `~$name.docx` (the few bytes Word leaves while a
  document is open) is no document: it is ignored in a directory run and among explicit
  inputs, with a `[skip]` line. It used to stop the whole batch with "couldn't unpack docx
  container".
- **Office files from some generators now convert.** On the pandoc errors "Found content
  after root element ... \65279" and "Entry not found: /...", batchocr converts a mended
  copy and prints `[fix]`: a UTF-8 byte-order mark at the start of XML parts is removed,
  and absolute relationship targets in `.rels` parts are made relative
  (`repair_office_zip`). Tests: `tests/test_office.py`.
- Known: a deck mended this way can still come out as empty slides (see CLAUDE.md, known
  gaps for Office files).

## v1.2.5 — 2026-10-08

- **Plain text to Markdown**: `batchocr notes.txt --to md` writes `notes.md` with headings
  (capitals, `1.2 Title`, underlines, `Chapter N`), bullet, numbered and lettered lists,
  tables from columns separated by runs of spaces, indented blocks as code and paragraphs
  re-flowed from hard-wrapped lines (new module `batchocr_txt.py`, no dependency; off
  unless `--to md` is given). `--txt-structure auto|force|off`.
- Two promises, tested: the letters and digits of the output are the input's (checked on
  every file; plain paragraphs if it fails), and a text that measures as garbled (letters
  and digits under 60% of the characters, replacement or control characters, over 60% very
  short lines, one-letter words, an implausible average word length) is given paragraphs
  only, with the rule printed. A synthetic benchmark of typed documents keeps structure
  recall above 97% with under 2% invented.

## v1.2.4 — 2026-10-07

- Markdown output ends with `<!-- text extracted with batchocr vX.Y.Z -->`
  (version only, so reruns stay byte-identical). `--no-provenance` leaves it out.
- The per-page text-loss check now tolerates 0.3% of a page's letters and digits
  (was 1%); pages over that are re-rendered without table/math detection.
- Fixed `-q` together with `--log`: the log file stayed almost empty.
- `--ocr ocrmypdf` now logs `[done, OCRmyPDF]` instead of `[done, native]`.
- README: native text can differ slightly with and without PyMuPDF installed.

## v1.2.3 — 2026-10-07

- New `--keep-headers` (Markdown output): keep running headers, footers and
  page numbers instead of removing them. A repeated line at the top of every
  page can be content rather than a header (a form field label), and position
  plus repetition cannot always tell.

## v1.2.2 — 2026-10-07

- A directory run with `--to md` and no `-o` merges into `<dir>.md` (it was
  `<dir>.txt`).
- README: the OCR language pack matters more than any other setting (Kazakh
  with `rus` vs `kaz+rus`).

## v1.2.1 — 2026-10-07

- **PDF to Markdown.** `--to md` (`-t md`) writes Markdown with headings,
  bold/italic, lists, tables, math and re-flowed, de-hyphenated paragraphs,
  using the same per-page native/OCR routing as the text mode. Needs PyMuPDF
  (AGPL-3.0, installed separately: `pip install pymupdf`); without it the run
  exits with a one-line message. See the README for the full behaviour.
- The structure stages come from a pinned copy of M1ck4/pdfmd (MIT) in
  `m1ck4_pdfmd/`, generated by `scripts/vendor_m1ck4.py` from upstream commit
  17b2cff plus `scripts/m1ck4.patch`; `VENDORED.md` documents it. Patched: tables
  spanning several blocks were printed twice; curly quotes, dashes and ellipses
  were flattened; digit-only lines were deleted anywhere in a paragraph;
  "A. Smith" became a bullet; long blocks in capitals became headings;
  `*word *` emphasis spacing; the deprecated `fitz` import.
- OCR pages are structured from Tesseract TSV keyed by block, paragraph and
  line (keying on block and line alone merges paragraphs and reorders text).
  Running headers/footers are removed from PDFs of 4+ pages by line position
  and repetition. Each page is rendered, then checked against its own text;
  pages where table/math detection lost or duplicated text are re-rendered
  without it. Table detections whose cells are sentences stay paragraphs.
- M1ck4's options are accepted: `--ocr {off,auto,tesseract,ocrmypdf}` (also in
  text mode), `--export-images`, `--page-breaks`, `--preview-only`, `--stats`,
  `--no-progress`, `-q`, `-v`, `--no-color`. `--no-page-markers` also drops
  the `<!-- Page N -->` comments.
- Exit status is now non-zero when any file fails (damaged or encrypted PDF,
  failed OCR page, failed extraction); it used to be 0 with a warning.
- A missing tool now prints the `brew`/`apt` command that installs it, soft
  warnings (Pandoc, Calibre, LibreOffice) appear only when the inputs need
  them, and a missing Tesseract language pack is an error instead of silently
  empty output.
- `pyproject.toml`: installable with `pip install git+...@v1.2.1`; extra `md`
  installs PyMuPDF. The old `python3 batchocr.py` invocation is unchanged.

## v1.2.0 — 2026-10-07

- Native PDF text now comes out in reading order. `pdftotext -layout` kept
  visual rows, so left and right columns were interleaved line by line on
  multi-column pages, tables and figure-adjacent text. Extraction now uses
  PyMuPDF's content-stream order when PyMuPDF is installed (optional) and
  plain `pdftotext` otherwise. New `--layout` flag restores the old output.
- Repaired the native-vs-OCR quality gate. It scored only letter-only tokens
  from the middle page, so a text layer made of symbols (broken font
  encoding) scored 0.99 and was shipped as garbage. It now scores every page
  by characters (private-use, IPA/modifier and replacement glyphs count
  against it) and words, and decides per page, so PDFs mixing typed and
  scanned pages are handled page by page.
- The gate also OCRs one sampled page at 150 dpi and compares its words with
  the text layer; a layer whose words are not on the page is rejected as a
  whole. `--no-ocr-check` skips it. Log lines change accordingly
  (`[hybrid] file.pdf: 3/4 pages pass the text-layer check, ...`).
- Added `tests/` (`python3 -m unittest discover tests`). Fixtures are built
  at test time; tests needing PyMuPDF or Tesseract skip without them.

## v1.1.1 — 2026-09-29

- Fixed `--save-images` on PPTX/DOCX: images were extracted into a `media/`
  folder shared by every document in the output directory, so decks
  overwrote each other's `image1.png` etc., and image OCR also scanned other
  documents' images. Each document now gets its own `<stem>_media/` folder,
  cleared before extraction.

## v1.1.0 — 2026-09-27

- Native-text PDFs (the `pdftotext` path) now get the same `--- Page N ---`
  markers as OCRed PDFs, instead of one unmarked block of text.
- Page markers on both paths include the PDF's printed page label when it
  differs from the physical page number, e.g. `--- Page 150 (3-12) ---`.
  Labels come from PyMuPDF or pypdf, whichever is installed. Both are
  optional: without either, markers show only the physical page number.
- New `--no-page-markers` flag restores the old unmarked native output.
- Added a `--version` flag and this changelog.
