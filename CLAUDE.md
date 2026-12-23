# batchocr

Batch document extraction and OCR — see the module docstring
(`batchocr.py`'s opening comment) for what it actually handles (PDF hybrid
text extraction, lower-quality-score fallback to OCR, and whatever else
the docstring currently lists — check there, not here, for the current
feature set).

This repository is public. Don't commit personal details (absolute
`/Users/...` home paths, names, anything local-only) — use `~/` paths.

## Before touching batchocr.py

**Commit first.** Git replaces manual backup copies: before any edit,
`git status` must be clean (commit or stash anything pending), so the
last commit is the exact pre-edit state. Don't create `.bak` copies.
Older backups live in `~/dev/python-projects/backups/`.

**Versioning:** the version lives in the `BATCHOCR_VERSION` constant right
after the docstring (shown by `--version`), and `CHANGELOG.md` is
newest-first. Any substantive change bumps the constant and adds a changelog
entry in the same commit, following the pattern pdfmd uses. History before
1.1.0 is not tracked and should not be backfilled: reconstructing intent from
old backup diffs alone is unreliable.

**Which commit gets what (the author, 2026-12-14; the same rule in pdfmd, nulabreport and irspec):** a shipped change
bumps the patch and adds its `## vX.Y.Z` entry. A commit that changes only tests (or scripts under `tests/`) keeps
`BATCHOCR_VERSION` and gets a LETTERED entry under the current version (`## v1.3.10a`, then `b`, `c`), with its
"Pre-edit state" line. A documentation-only commit (README, TODO.md, docs, this file) gets no bump, no entry and no
lettered entry.

A version is written with a `v` in commit titles and changelog headings (the author, 2026-12-23): `v1.3.11: what changed`,
`v1.3.11a: ...` for tests only; a commit without a version of its own names the file or area instead (`CLAUDE.md: ...`).

**Releasing:** a version is the commit that bumps `BATCHOCR_VERSION` and adds its changelog entry; `git push origin main`
sends it, on the author's go. Only a version that pdfmd starts using gets a tag (the author, 2026-12-23): an annotated
`vX.Y.Z` on that commit, pushed by name (`git push origin main vX.Y.Z`), never with `--tags`, which would bring deleted
tags back from an old clone. pdfmd installs batchocr from that tag (`BATCHOCR_TAG` in pdfmd's
`lib/pdfmd_routing/__init__.py`), so the tag must be on GitHub before pdfmd raises its own; pdfmd then gets a commit of
its own (the tag, the options it forwards, its docs), and the install command in this README names the same tag. A tag
that a published pdfmd uses is never deleted: v1.2.4, v1.2.6 and v1.3.8 so far.

Open work is in `TODO.md`. A new minor (`1.N.0`) opens a line of work only when the author says; every later change in
that line is a patch (+0.0.1), with its own entry.

**Verify through the real command**, on real input files, not only
synthetic snippets.

## Tests, vendored code, optional dependencies

- `python3 -m unittest discover tests` (fixtures are built at test time; tests
  needing PyMuPDF or Tesseract skip without them). Never commit real documents.
- `m1ck4_pdfmd/` is generated (pinned copy of M1ck4/pdfmd, MIT) by
  `scripts/vendor_m1ck4.py` from pristine upstream plus `scripts/m1ck4.patch`;
  see `VENDORED.md`. Don't hand-edit it without regenerating the patch
  (`--update-patch`); `--check` verifies it. Keep its MIT notice.
- PyMuPDF is AGPL-3.0: an optional, separately installed dependency, only
  needed for `--to md`. Never bundle it or make plain-text mode require it.

## Known gaps (PDF → Markdown, as of 1.2.4)

Open by design or not yet done; check here before "fixing" any of them.

- A paragraph that continues across a page or column break stays two
  paragraphs, with the page marker between them.
- Side-by-side columns on OCR pages are read one after the other (a two-column
  dictionary page comes out as two runs, not a table).
- Tables come only from M1ck4's text-based detector: no ruled (geometric)
  detection. Index pages and forms can come out as 2–3 column tables or
  reordered (a form table is rendered row-major). Headings are H1/H2 only; a
  heading wrapped across blocks becomes two headings; footnotes are plain
  paragraphs or lists.
- Math: M1ck4's equation stage rarely fires, and fragmented equations come out
  as scattered fragments.
- Running-header removal is off below 4 pages and cannot tell a repeated form
  label at the top of a page from a header (`--keep-headers` disables it). It
  is also outside the per-page text-loss check, deliberately.
- `--layout` applies to the text path only; Markdown ignores it.
- Plain-text output differs with and without PyMuPDF installed (PyMuPDF stream
  order vs `pdftotext`, which can misorder e.g. a reference list). Don't assume
  byte-stable `.txt` across machines. Markdown always needs PyMuPDF.
- Typed-page column order assumes the PDF stores columns in reading order (true
  for every tested file); there is no geometric column detection to rescue a
  scrambled stream. 3-column/newspaper layouts are untested. Scans rely on
  Tesseract's layout analysis.
- The OCR cross-check costs about 1 s per PDF in batch runs (`--no-ocr-check`).
  Its 0.30 overlap threshold came from 15 genuine typed samples (lowest 0.52)
  plus one synthetic garbage layer; a larger corpus could move it.
  Since v1.3.14 only words read with confidence 80 or more count, and the check judges only when they are 30% of the
  words. Measured on 45 real PDFs (Kazakh, Russian, English) and on made pages with blur, noise and tilt: right language
  0.40 or more (0.62 on the real ones), wrong alphabet 0.29 or less, except two files in mixed languages (0.33 and
  0.37), whose sure words matched the text.

Not verified: Linux/Windows, Python 3.10/3.11 (tested on 3.12 and 3.14), the
apt package names, password-protected PDFs (not prompted for; they fail with a
message), `--ocr ocrmypdf` beyond one sample, a 100+ page *scanned* file in md
mode (only a 447-page native book with 4 OCR pages), `--export-images` on CMYK
images, and any hand-transcribed ground truth for scans.

## Known gaps (Office files, as of 1.2.6)
- pptx/docx output is `.md`, pdf output `.txt` (same stem): two sources with one stem in one folder overwrite each other.

## Benchmark harness (deleted)

The harness used to choose and tune the Markdown design was kept outside the
repo and has been deleted; only the lessons below remain. If you rebuild it,
keep its corpus of real documents out of the repo, or make it path-independent
with a synthetic corpus before adding it.

What to remember when reading its old numbers or rebuilding it:

- Ground truth is PyMuPDF stream order, so batchocr's native-text path scores
  0.0 WER / 1.0 F1 *by construction*. That is not evidence; order is judged on
  the image-of-typed slices (Tesseract layout vs stream order) and by eye.
- M1ck4's `score.py` stripped `<[^>]+>` and matched from "p < 0.10" to a later
  `<http…>` across lines, deleting pages of output before scoring. The bench
  scorer is fixed (real tags only); `scores_v0_buggy_scorer.json` holds the
  old numbers. Treat "stock M1ck4 lost content" claims from the old scorer as
  wrong; its real losses were body text merged with footnotes into a table,
  multi-block tables printed twice, and OCR lines keyed by (block, line).
- Md scores are against truth with detected header/footer lines removed
  (`BENCH_ADJUST=1`). A bigram-F1 metric was added (a moved block costs 2
  bigrams, interleaved columns cost most of them).
- A PDF whose text layer is mojibake scores meaninglessly against its own
  truth; judge it by eye.
- Tesseract output can vary run to run under load (a 334 vs 350 word
  difference on one scan with identical code).

## Location

The real file is `~/dev/py/batchocr/batchocr.py`.
`~/dev/python-projects/batchocr.py` is an old symlink to it; the shell alias
now calls the real file.
