#!/usr/bin/env python3
"""
batchocr -- batch document extraction and OCR.

What it handles:
  - PDF: hybrid text extraction by default, decided per page. Every page's
    native text layer is scored (plausible characters and words); pages that
    score at least the quality threshold keep it, the others (scans, blank
    text layers, broken font encodings) get full-page Tesseract OCR. One
    sampled page is also OCRed and compared with its text layer; if the words
    disagree the whole layer is rejected. Native text comes out in reading
    order (PyMuPDF content-stream order when PyMuPDF is installed, plain
    pdftotext otherwise); --layout restores the old "pdftotext -layout" rows.
    Use --full-ocr (or --ocr tesseract) to force OCR on every page, --ocr off
    to never OCR, --ocr ocrmypdf to run OCRmyPDF first. -H/--hybrid is kept
    as a harmless no-op for backward compatibility.
  - PDF to Markdown: --to md (or -t md) writes .md with headings, emphasis,
    lists, tables and math, using the same per-page routing; OCR pages get
    their structure from Tesseract's layout data. Needs PyMuPDF (AGPL-3.0,
    installed separately: pip install pymupdf) and the bundled m1ck4_pdfmd/
    package (a pinned copy of M1ck4/pdfmd, MIT; see VENDORED.md). Pages start
    with <!-- Page N --> comments (--no-page-markers drops them, --page-breaks
    adds '---' rules); running headers/footers are removed from PDFs of 4+
    pages; every page is checked so no detector can swallow its text.
  - Plain text to Markdown: a .txt file read with --to md gets headings, lists,
    tables and code guessed from how it is typed (batchocr_txt.py), paragraphs
    re-flowed; no dependency. Off unless you ask: --to md is the request. The
    letters and digits never change, and a text that measures as garbled (symbol
    soup, OCR noise, replacement characters) is given paragraphs only, with the
    rule that fired printed (--txt-structure force/off overrides).
  - Images (.png/.jpg/.jpeg/.tif/.tiff/.bmp/.pnm): OCRed directly with
    Tesseract, no rasterisation needed. A single image is treated like a
    single-page document. A directory of page images (page1.png, page2.png,
    ...) is treated like one document's pages: sorted in natural numeric
    order and, since directory input with no -o merges by default (see
    "Directory runs" below), combined into one output automatically -- the
    same way --concat combines multiple files.
  - PPTX/DOCX: converts to Markdown with Pandoc by default, OCRs extracted
    images, and places each image's OCR below its image reference. Images are
    temporary unless --save-images is used. --engine docx=libreoffice switches
    .docx to LibreOffice instead: plain text only, output is .txt, no
    embedded-image OCR -- useful when you just want the text and don't care
    about images. .pptx has no LibreOffice alternative (soffice has no plain-
    text export filter for Impress/presentation files) and always uses Pandoc.
  - Ebook/comic formats: uses Calibre's ebook-convert by default, with Pandoc
    as a fallback when Calibre is unavailable or fails. Image-only comics may
    produce little or no text because this path is extraction, not image OCR.
    --engine epub=pandoc (or mobi=..., cbz=..., or ebook=... for every
    Calibre-supported extension at once) forces Pandoc instead, skipping
    Calibre entirely.
  - Legacy Office/OpenDocument formats (.doc, .xls, .ppt, .pps, .sx*, .od*)
    use LibreOffice headlessly to produce plain text.
  - TXT/MD are copied directly. Pandoc-supported text/document formats are
    passed to Pandoc with an explicit input format where one is known.
  - --engine FORMAT=ENGINE (repeatable) is the general switch above, for any
    format with more than one viable backend. See "Choosing an engine" below.

Important behavior:
  - This is extension-based, not a universal wrapper around every format a
    third-party program might accept. Unknown extensions are explicitly
    reported as skipped. Add a handler before relying on a new format.
  - Single-file and directory runs both accept an optional output; if omitted,
    output is written beside the input (a directory merges into "<dirname>.txt"
    beside it, same as --concat -- see "Directory runs" below).
  - Existing output is skipped on normal reruns. Use --force to redo it.
    Single-file mode always processes the selected file.
  - Completed files are written as soon as ready. With --archive-dir, each
    completed source is moved there immediately; unfinished sources remain.
  - manifest.tsv is a tab-separated summary of outputs, not an OCR transcript;
    off by default in every mode, use -m/--manifest to write it. Columns:
    filename, type, pages, word_count, snippet, output_file, line_range.
    output_file/line_range point into the merged file or stdout stream when
    --concat/--stdout applies to that source; otherwise line_range is '-'.
    With --stdout, -m prints the manifest to stderr instead of a file (real
    stdout stays text-only). --meta-dir collects the manifest, default log,
    and default Office OCR report in a separate directory.
    --log optionally mirrors terminal messages to a log file.
  - Ctrl-C cancels queued PDF pages and terminates OCR workers.
  - PDF output is split into pages with "--- Page N ---" markers on both the
    native (pdftotext) and OCR paths. If the PDF defines printed page labels
    that differ from the physical page number (e.g. a handbook numbered
    "3-12"), the marker shows both: "--- Page 150 (3-12) ---". Labels are read
    with PyMuPDF or pypdf when either is installed; otherwise markers carry
    only the physical number. --no-page-markers restores the old unmarked
    native output (OCR output always keeps its markers).

Dependencies:
  macOS: brew install poppler tesseract pandoc calibre libreoffice
  Extra Tesseract languages: brew install tesseract-lang
  Linux package names vary; install pdfinfo/pdftoppm, tesseract, Pandoc,
  and optionally Calibre. If Calibre is absent, supported ebook formats try
  Pandoc and print a warning.

Common commands:
  batchocr paper.pdf --to md -o paper.md
  batchocr sources/ -o out/ --dpi 300 -a sources/parsed
  batchocr inbox/ -o text/ --quality-threshold 0.85 -a inbox/done
  batchocr sources/ -o out/ --quality-threshold 0.85
  batchocr input.pdf
  batchocr input.pdf -o out/ --force --log
  batchocr input.pdf -o output.txt --full-ocr
  batchocr presentation.pptx -o out/ --save-images --ocr-report
  batchocr a.pdf b.pdf c.pdf -o out/
  batchocr a.pdf b.pdf -m
  batchocr a.pdf b.pdf c.pdf -o notes.txt --concat
  batchocr a.pdf b.pdf --stdout | some-other-tool
  batchocr pages/ -o book.txt --concat
  batchocr scan.png
  batchocr contract.docx --engine docx=libreoffice
  batchocr library/ -o out/ --engine ebook=pandoc

Choosing an engine (--engine FORMAT=ENGINE, repeatable):
  batchocr file.docx --engine docx=libreoffice   -> plain text via LibreOffice,
                                                     output file.txt, no image OCR
  batchocr book.epub --engine epub=pandoc        -> force Pandoc, skip Calibre
  batchocr library/ --engine ebook=pandoc        -> Pandoc for every Calibre-supported
                                                     extension (epub, mobi, cbz, ...)
  Default engines (no --engine needed): .docx -> pandoc; .pptx -> pandoc always
  (no LibreOffice alternative exists); ebook formats -> calibre, falling back
  to Pandoc only if Calibre is missing or fails. --engine office=... and
  --engine pptx=libreoffice are rejected since LibreOffice can't do it.

Input files:
  Give one directory (batch mode), one file (single-file mode), or several
  files (multi-file mode). A directory can't be mixed with other inputs in
  the same run. -a is a short alias for --archive-dir; -H is a legacy short
  alias for --hybrid, now a no-op since hybrid extraction is the default
  (-h is taken by --help).

Single-file output rule (exactly one input file):
  batchocr input.pdf                -> beside input.pdf: input.txt
  batchocr input.pdf -o .           -> ./input.txt
  batchocr input.pdf -o out/        -> out/input.txt
  batchocr input.pdf -o output.txt  -> exactly output.txt (not a directory)
  batchocr input.pdf --stdout       -> extracted text printed to the terminal

Multi-file output rule (more than one input file):
  batchocr a.pdf b.pdf -o out/      -> out/a.txt, out/b.txt
  batchocr a.pdf b.pdf              -> each output written beside its own source
  -o must be a directory (or omitted) when more than one input file is given --
  it is never taken as an exact output filename, so an existing file can't
  accidentally be used as an output target and overwritten.

Merging multiple files into one stream (-c/--concat and -s/--stdout):
  batchocr a.pdf b.pdf -o notes.txt --concat  -> notes.txt, sections headed
                                                  "=== a.pdf ===" / "=== b.pdf ==="
  batchocr sources/ -o notes.txt --concat     -> same, for every file in a directory
  batchocr a.pdf b.pdf --stdout               -> same merge, printed to stdout
  batchocr sources/ --stdout                  -> whole directory batch, to stdout
  batchocr input.pdf --stdout                 -> single file, printed raw (no header)
  --stdout is mutually exclusive with -o/--output. All progress/status/manifest
  messages move to stderr in --stdout mode, so stdout carries only the
  extracted text -- safe to pipe into another command or script.

Directory runs:
  batchocr sources/                      -> merged into sources.txt beside sources/
  batchocr sources/ -o out/               -> one output file per source, in out/
  batchocr sources/ -o notes.txt --concat -> merged into notes.txt (explicit name)
  batchocr sources/ --stdout              -> merged, printed to stdout
  batchocr pages/                         -> folder of page1.png, page2.png, ... merged
                                              into pages.txt in natural page order

Supplementary outputs:
  batchocr sources/ -o out/ --meta-dir out/_meta
  batchocr input.pdf -m
"""

BATCHOCR_VERSION = "1.3.14"
DEFAULT_MAX_DOWNLOAD_MB = 100
DEFAULT_DOWNLOAD_TIMEOUT = 60
BYTES_PER_MIB = 1024 * 1024

EDGE_ZONE = 0.12             # top/bottom share of a page where running headers and footers live
MIN_PAGES_HEADER_FOOTER = 4  # repeated header/footer removal needs at least this many pages
MIN_PAGE_CHARS = 20          # fewer non-space characters than this = no usable text layer
OCR_CHECK_MIN_OVERLAP = 0.3  # sampled-page word overlap below which the text layer is rejected
OCR_CHECK_CONFIDENCE = 80    # Tesseract confidence (0-100) from which the check counts a word (--ocr-check-confidence)
OCR_CHECK_MIN_SHARE = 0.3    # share of such words below which the OCR cannot judge the page (--ocr-check-share)

import argparse
import concurrent.futures as cf
import csv
import http.client
import io
import locale
import math
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import time
import glob
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from contextlib import ExitStack
from itertools import groupby
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

PDF_EXT = {".pdf"}
DIRECT_EXT = {".txt", ".md"}
CALIBRE_EXT = {
    ".epub", ".mobi", ".azw", ".azw3", ".kfx", ".fb2", ".fbz",
    ".lit", ".lrf", ".pdb", ".prc", ".rb", ".snb", ".tcr",
    ".htmlz", ".cbz", ".cbr", ".cb7", ".cbt",
}
LIBREOFFICE_EXT = {
    ".doc", ".docm", ".xls", ".xlsm", ".ppt", ".pptm", ".pps", ".pot",
    ".potx", ".potm", ".xlt", ".xltx", ".xltm", ".sdd", ".sxc", ".sxi", ".sxw",
    ".ods", ".odp", ".odg", ".fodt", ".fods", ".fodp",
}
PANDOC_EXT = {
    ".asciidoc", ".adoc", ".bib", ".biblatex", ".bits", ".commonmark",
    ".creole", ".csv", ".djot", ".docbook", ".dokuwiki", ".epub",
    ".endnotexml", ".fb2", ".html", ".htm", ".ipynb", ".jats", ".jira",
    ".json", ".latex", ".tex", ".man", ".mediawiki", ".muse", ".opml",
    ".org", ".pod", ".ris", ".rst", ".rtf", ".t2t", ".textile", ".tikiwiki",
    ".tsv", ".typst", ".vimwiki", ".xml", ".odt",
}
OFFICE_EXT = {".pptx", ".docx"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".pnm"}
INPUT_EXT = PDF_EXT | OFFICE_EXT | CALIBRE_EXT | LIBREOFFICE_EXT | PANDOC_EXT | DIRECT_EXT | IMAGE_EXT

# Formats where more than one extraction backend is viable; --engine picks between them.
# LibreOffice has no plain-text export filter for Impress (.pptx) documents --
# "soffice --convert-to txt" fails with "no export filter found" for pptx even
# though it works fine for Writer formats -- so pptx only ever gets pandoc.
EBOOK_ENGINES = {"calibre", "pandoc"}
ENGINE_CHOICES = {ext: EBOOK_ENGINES for ext in CALIBRE_EXT}
ENGINE_CHOICES[".docx"] = {"pandoc", "libreoffice"}
ENGINE_CHOICES[".pptx"] = {"pandoc"}


def find_tool(name: str) -> str | None:
    """Find a command, including standard macOS application-bundle paths."""
    found = shutil.which(name)
    if found:
        return found
    candidates = []
    configured = os.environ.get("BATCHOCR_SOFFICE") if name == "soffice" else None
    if configured:
        candidates.append(Path(configured).expanduser())
    if name == "soffice":
        candidates.extend([
            Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"),
            Path.home() / "Applications/LibreOffice.app/Contents/MacOS/soffice",
        ])
    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def run_text(command: list, **kwargs) -> subprocess.CompletedProcess:
    """Run a program and capture its output as UTF-8 text. Without an explicit encoding Python decodes with the
    system's code page (cp1251 on a Russian Windows), which garbles every non-ASCII character."""
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", **kwargs)


def read_source(path: Path) -> str:
    """Read a text file batchocr did not write: UTF-8, else the system's code page (older Windows files)."""
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding=locale.getpreferredencoding(False), errors="replace")


class Tee:
    """Write output to the terminal and, optionally, a log file."""

    def __init__(self, terminal, logfile):
        self.terminal = terminal
        self.logfile = logfile

    def write(self, text):
        self.terminal.write(text)
        self.logfile.write(text)

    def flush(self):
        self.terminal.flush()
        self.logfile.flush()

    def isatty(self):
        return self.terminal.isatty()


# tool -> (brew command, apt package); poppler and tesseract ship several tools each
INSTALL_HINTS = {
    "pdfinfo": ("brew install poppler", "apt install poppler-utils"),
    "pdftoppm": ("brew install poppler", "apt install poppler-utils"),
    "pdftotext": ("brew install poppler", "apt install poppler-utils"),
    "tesseract": ("brew install tesseract", "apt install tesseract-ocr"),
    "pandoc": ("brew install pandoc", "apt install pandoc"),
    "ebook-convert": ("brew install --cask calibre", "apt install calibre"),
    "soffice": ("brew install --cask libreoffice", "apt install libreoffice"),
}


def install_hint(missing: list) -> str:
    """One 'brew ... / apt ...' line per distinct package behind the missing tools."""
    lines = dict.fromkeys(INSTALL_HINTS[t] for t in missing if t in INSTALL_HINTS)
    return "\n".join(f"  macOS: {brew}   Linux: sudo {apt}" for brew, apt in lines)


def tesseract_program(path: Path | None = None) -> str | None:
    """Resolve the explicit executable or find Tesseract on PATH."""
    if path is None:
        return shutil.which("tesseract")
    path = path.expanduser().resolve()
    if not path.is_file() or not os.access(path, os.X_OK):
        raise ValueError(f"{path} is missing or is not an executable file")
    return str(path)


def check_pdf_tools(tesseract: str | None):
    """Hard requirement, checked only once we know the run actually has PDFs."""
    needed = ["pdfinfo", "pdftoppm", "pdftotext"]
    missing = [t for t in needed if shutil.which(t) is None]
    if tesseract is None:
        missing.append("tesseract")
    if missing:
        sys.exit(f"Missing required tools: {', '.join(missing)}.\n{install_hint(missing)}")


def check_image_tools(tesseract: str | None):
    """Hard requirement, checked only once we know the run actually has images."""
    if tesseract is None:
        sys.exit(f"Missing required tool: tesseract.\n{install_hint(['tesseract'])}")


def check_ocr_languages(lang: str, tesseract: str):
    """Tesseract returns nothing for a language pack it lacks; say so instead of writing empty files."""
    result = run_text([tesseract, "--list-langs"])
    have = {l.strip() for l in result.stdout.splitlines()[1:]} if result.returncode == 0 else None
    if have is None:
        return
    missing = [l for l in lang.split("+") if l and l not in have]
    if missing:
        sys.exit(
            f"Tesseract has no language data for: {', '.join(missing)}.\n"
            f"  macOS: brew install tesseract-lang   Linux: sudo apt install "
            + " ".join(f"tesseract-ocr-{l}" for l in missing)
        )


def natural_sort_key(path: Path):
    """Numeric-aware sort key so page2.png sorts before page10.png."""
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", path.name)]


def check_tools(need_pandoc: bool, need_calibre: bool, need_soffice: bool):
    """Soft requirements: warn only for tools this run's inputs would actually use."""
    if need_pandoc and shutil.which("pandoc") is None:
        print(
            "[warn] pandoc not found -- HTML/RTF/ODT files and Calibre fallback "
            f"will be unavailable.\n{install_hint(['pandoc'])}",
            file=sys.stderr,
        )
    if need_calibre and shutil.which("ebook-convert") is None:
        print(
            "[warn] ebook-convert not found -- supported ebook/comic files "
            f"will fall back to Pandoc when possible.\n{install_hint(['ebook-convert'])}",
            file=sys.stderr,
        )
    if need_soffice and find_tool("soffice") is None and shutil.which("libreoffice") is None:
        print(
            "[warn] LibreOffice not found -- legacy Office formats will be skipped.\n"
            + install_hint(["soffice"]),
            file=sys.stderr,
        )


def format_duration(seconds: float) -> str:
    total = max(0, int(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def enable_logging(log_path: Path):
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logfile = log_path.open("a", encoding="utf-8", buffering=1)
    logfile.write(f"\n--- batchocr started {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
    sys.stdout = Tee(sys.__stdout__, logfile)
    sys.stderr = Tee(sys.__stderr__, logfile)


def archive_source(src: Path, archive_dir: Path | None) -> bool:
    """Archive one completed source immediately, if requested."""
    if archive_dir is None or not src.exists():
        return False
    dest = archive_dir / src.name
    if dest.exists():
        print(f"[warn] {dest} already exists in archive dir, leaving {src.name} in place")
        return False
    shutil.move(str(src), str(dest))
    print(f"[archive] {src.name} -> {archive_dir}")
    return True


MANIFEST_HEADER = ["filename", "type", "pages", "word_count", "snippet", "output_file", "line_range"]


def write_manifest_file(meta_dir: Path, manifest_rows: list, manifest_flag: bool, to_stderr: bool = False) -> None:
    if not manifest_flag:
        print("\n[manifest] not written (use -m/--manifest to enable)")
        return
    if to_stderr:
        # --stdout keeps real stdout text-only, so the manifest goes to the
        # terminal via stderr instead of a manifest.tsv file on disk.
        w = csv.writer(sys.stderr, delimiter="\t")
        w.writerow(MANIFEST_HEADER)
        w.writerows(manifest_rows)
        return
    manifest_path = meta_dir / "manifest.tsv"
    with manifest_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(MANIFEST_HEADER)
        w.writerows(manifest_rows)
    print(f"\n[manifest] {manifest_path}")


def build_merge(concat_entries: dict, ordered_files: list) -> tuple[str, dict]:
    """Build the '=== filename ===' merged text and, for each source that made
    it in, the 1-indexed inclusive (start_line, end_line) it occupies there --
    header line through its last line of content, so a manifest row can point
    straight at the right slice of the merged output."""
    chunks = []
    line_ranges = {}
    line_no = 1
    first = True
    for f in ordered_files:
        if f not in concat_entries:
            continue
        if not first:
            chunks.append("")  # blank separator line between sections
            line_no += 1
        first = False
        section_lines = [f"=== {f.name} ===", ""] + concat_entries[f].strip().split("\n")
        start = line_no
        chunks.extend(section_lines)
        line_no += len(section_lines)
        line_ranges[f] = (start, line_no - 1)
    merged = "\n".join(chunks) + ("\n" if chunks else "")
    return merged, line_ranges


def write_merged_output(concat_target: Path | None, dump_stdout: bool,
                         concat_entries: dict, ordered_files: list) -> dict:
    """Merge whatever's in concat_entries, in original input order, either into
    concat_target or (dump_stdout) straight to the real terminal stdout -- which
    stays the true stdout even after main() redirects sys.stdout to sys.stderr.
    Returns the source -> (start_line, end_line) map for the manifest."""
    if concat_target is None and not dump_stdout:
        return {}
    merged, line_ranges = build_merge(concat_entries, ordered_files)
    if dump_stdout:
        sys.__stdout__.write(merged)
        print(f"[stdout] dumped {len(line_ranges)}/{len(ordered_files)} file(s)", file=sys.stderr)
    else:
        concat_target.write_text(merged, encoding="utf-8")
        print(f"\n[concat] merged {len(line_ranges)}/{len(ordered_files)} file(s) -> {concat_target}")
    return line_ranges


def assemble_manifest_rows(all_files: list, manifest_entries: dict, line_ranges: dict,
                            concat_target: Path | None) -> list:
    """Turn the per-source bookkeeping into manifest.tsv rows, in original input
    order. output_file/line_range point into the merged file/stream when one of
    --concat/--stdout applies to this source, otherwise line_range is '-'."""
    merged_label = concat_target.name if concat_target is not None else "(stdout)"
    rows = []
    for f in all_files:
        if f not in manifest_entries:
            continue
        ext, pages, word_count, snippet, label = manifest_entries[f]
        if f in line_ranges:
            start, end = line_ranges[f]
            rows.append([f.name, ext, pages, word_count, snippet, merged_label, f"{start}-{end}"])
        else:
            rows.append([f.name, ext, pages, word_count, snippet, label, "-"])
    return rows


def stop_executor(executor, futures):
    """Cancel queued pages and terminate workers after Ctrl-C."""
    for future in futures:
        future.cancel()

    terminate_workers = getattr(executor, "terminate_workers", None)
    if terminate_workers is not None:
        terminate_workers()
        return

    # Compatibility fallback for Python versions before 3.14.
    for process in getattr(executor, "_processes", {}).values():
        process.terminate()
    executor.shutdown(wait=False, cancel_futures=True)


def pdf_page_count(pdf_path: Path) -> int:
    out = run_text(
        ["pdfinfo", str(pdf_path)]
    ).stdout
    m = re.search(r"Pages:\s*(\d+)", out)
    return int(m.group(1)) if m else 0


def select_pdf_pages(spec: str, count: int) -> list[int]:
    """Parse 1-based page numbers and inclusive ranges in document order."""
    selected = set()
    for part in spec.split(","):
        match = re.fullmatch(r"([0-9]+)(?:\s*-\s*([0-9]*))?", part.strip())
        if not match:
            raise ValueError(f"invalid page selection {part!r}")
        first, last = match.groups()
        start = int(first)
        end = start if last is None else int(last) if last else count
        if not 1 <= start <= count or end > count:
            raise ValueError(f"page selection {part!r} is out of range for a PDF with {count} pages")
        if start > end:
            raise ValueError(f"page range {part!r} is reversed")
        selected.update(range(start, end + 1))
    return sorted(selected)


def word_quality(text: str) -> float:
    """Cheap heuristic: fraction of tokens that look like real words,
    not font-encoding garbage. Returns 1.0 when there are no letter tokens
    to judge (digits, symbols, scripts without word spacing)."""
    tokens = re.findall(r"[A-Za-zÀ-ÿЀ-ӿ][A-Za-zÀ-ÿЀ-ӿ'\-]*", text)
    if not tokens:
        return 1.0
    good = sum(
        1
        for t in tokens
        if 1 <= len(t) <= 25
        and not re.search(r"[bcdfghjklmnpqrstvwxzBCDFGHJKLMNPQRSTVWXZ]{5,}", t)
    )
    return good / len(tokens)


# Letters from these Latin-Extended-B code points are real (Romanian, Vietnamese,
# pinyin); the rest of that block, IPA and modifier letters are what a broken
# font encoding typically produces.
_LATIN_EXT_B_OK = {0x218, 0x219, 0x21A, 0x21B, 0x1A0, 0x1A1, 0x1AF, 0x1B0}
_EXPECTED_PUNCT = frozenset(".,;:'\"()[]-–—/%?!“”‘’«»…&@#*+=<>_|\\^~$€£§©®°±×÷•·†‡¶ﬀﬁﬂﬃﬄ")


def char_quality(text: str) -> float:
    """Share of non-space characters that are plausible text: letters (outside the
    IPA/modifier/Latin-Extended-B ranges that broken font encodings spill into),
    digits and ordinary punctuation. Private-use, replacement and control
    characters count against the page. 1.0 for a page with no characters."""
    chars = [c for c in text if not c.isspace()]
    if not chars:
        return 1.0
    ok = 0
    for c in chars:
        cp = ord(c)
        cat = unicodedata.category(c)
        if cat in ("Co", "Cs", "Cn", "Cc") or cp == 0xFFFD or 0x0250 <= cp <= 0x02FF:
            continue
        if 0x0180 <= cp <= 0x024F and cp not in _LATIN_EXT_B_OK and not 0x1CD <= cp <= 0x1DC:
            continue
        if cat[0] in "LNM" or c in _EXPECTED_PUNCT:
            ok += 1
    return ok / len(chars)


def page_quality(text: str) -> float:
    """Quality of one page's native text layer: the worse of the character check
    and the word check. A page with (almost) no text scores 0 so it gets OCRed."""
    if sum(1 for c in text if not c.isspace()) < MIN_PAGE_CHARS:
        return 0.0
    return min(char_quality(text), word_quality(text))


# A word for the OCR check: 3+ letters, or one Chinese or Japanese character (those scripts have no word spaces, and
# Tesseract's TSV lists them in short pieces).
_CHECK_WORD = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]|[^\W\u3040-\u30ff\u3400-\u9fff]{3,}")


def sure_words(tsv: str, confidence: float) -> tuple[list[str], float]:
    """The words of a Tesseract TSV read with at least this confidence, and their share of all its words."""
    words = []
    for row in tsv.splitlines()[1:]:
        f = row.split("\t")
        if len(f) >= 12 and f[0] == "5":
            words += [(w, float(f[10])) for w in _CHECK_WORD.findall(f[11].lower())]
    sure = [w for w, conf in words if conf >= confidence]
    return sure, (len(sure) / len(words) if words else 0.0)


# The Tesseract language to name for a text, by the script most of its letters are in.
_SCRIPT_LANGUAGE = {
    "LATIN": "eng", "CYRILLIC": "rus", "GREEK": "ell", "HEBREW": "heb", "ARABIC": "ara", "DEVANAGARI": "hin",
    "ARMENIAN": "hye", "GEORGIAN": "kat", "THAI": "tha", "HANGUL": "kor", "HIRAGANA": "jpn", "KATAKANA": "jpn",
    "CJK": "chi_sim",
}


def language_hint(text: str, lang: str) -> str:
    """The --lang to suggest for this text; "" when `lang` has it already or the script is not in the table."""
    from collections import Counter
    scripts = Counter(unicodedata.name(c, "?").split()[0] for c in text if c.isalpha())
    hint = _SCRIPT_LANGUAGE.get(scripts.most_common(1)[0][0], "") if scripts else ""
    if hint == "rus" and re.search("[әғқңұ]", text.lower()):
        hint = "kaz+rus"
    return "" if set(hint.split("+")) <= set(lang.split("+")) else hint


def word_overlap(native: str, ocr: str) -> float:
    """Share of the OCR's words (3+ letters) that also occur in the native text.
    OCR can miss words, but a corrupted text layer cannot reproduce the page's words."""
    ocr_words = _CHECK_WORD.findall(ocr.lower())
    if not ocr_words:
        return 1.0
    have = set(_CHECK_WORD.findall(native.lower()))
    return sum(w in have for w in ocr_words) / len(ocr_words)


def native_pages(pdf_path: Path, layout: bool = False) -> list[str]:
    """Native text of every page, in reading order. PyMuPDF blocks in content-stream
    order when PyMuPDF is installed (columns come out whole); otherwise plain
    pdftotext, which also reads columns in order. layout=True is the old
    'pdftotext -layout' (visual rows: columns and tables come out interleaved)."""
    if not layout:
        try:
            import pymupdf
        except ImportError:
            pymupdf = None
        if pymupdf is not None:
            pymupdf.TOOLS.mupdf_display_errors(False)
            try:
                with pymupdf.open(pdf_path) as doc:
                    return [
                        "\n\n".join(
                            b[4].strip("\n") for b in page.get_text("blocks")
                            if b[6] == 0 and b[4].strip()
                        )
                        for page in doc
                    ]
            except Exception:
                pass  # encrypted or broken for PyMuPDF; pdftotext may still cope
    cmd = ["pdftotext"] + (["-layout"] if layout else []) + [str(pdf_path), "-"]
    out = run_text(cmd).stdout
    pages = out.split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    return pages


def plan_native_pages(pdf_path: Path, page_texts: list[str], threshold: float,
                      lang: str, tmp_root: Path, crosscheck: bool = True,
                      tesseract: str | None = None, *, page_numbers=None,
                      check_confidence: float = OCR_CHECK_CONFIDENCE,
                      check_share: float = OCR_CHECK_MIN_SHARE) -> tuple[dict, str]:
    """Decide per page whether the native text layer can be trusted. Returns
    ({page_number: text} for the pages that keep it, a one-line explanation).
    Pages scoring under the threshold, or with no text, are left out (-> OCR).
    One sampled page is also OCRed and compared word-for-word with its text
    layer; if they disagree the whole layer is distrusted, because a corrupted
    font encoding usually affects the entire document. Only words the OCR is sure
    of count, and when it is sure of too few (a --lang that cannot read the page,
    a very poor scan) it proves nothing and the layer stays."""
    if page_numbers is None:
        page_numbers = range(1, len(page_texts) + 1)
    scores = {pn: page_quality(page_texts[pn - 1]) if pn <= len(page_texts) else 0
              for pn in page_numbers}
    midpoint = (page_numbers[0] + page_numbers[-1] - 1) // 2 if page_numbers else 0
    keep = {pn: page_texts[pn - 1] for pn, q in scores.items() if pn <= len(page_texts) and q >= threshold}
    bad = sorted(set(scores) - set(keep))
    note = f"{len(keep)}/{len(scores)} pages pass the text-layer check"
    if keep and crosscheck:
        sample = min(keep, key=lambda pn: (scores[pn], abs(pn - midpoint)))
        try:
            words, share = sure_words(ocr_one_page(
                pdf_path, sample, 150, lang, tmp_root, True, tesseract), check_confidence)
            overlap = word_overlap(keep[sample], " ".join(words))
        except Exception:
            overlap = share = 1.0
        if share < check_share:
            hint = language_hint(keep[sample], lang)
            note += (f", OCR check skipped: --lang {lang} cannot read page {sample} (sure of {share:.0%} of the words), "
                     "the PDF's own text is kept" + (f"; for this text use --lang {hint}" if hint else ""))
        elif overlap < OCR_CHECK_MIN_OVERLAP:
            return {}, (f"OCR check on page {sample}: only {overlap:.0%} of its words are in the "
                        "text layer -> text layer is corrupt, using OCR")
        else:
            note += f", OCR check on page {sample}: {overlap:.0%} word overlap"
    if bad:
        note += f"; OCR for page{'s' if len(bad) > 1 else ''} {format_page_list(bad)}"
    return keep, note


def format_page_list(pages: list[int], limit: int = 12) -> str:
    shown = ", ".join(str(p) for p in pages[:limit])
    return shown + (f" (+{len(pages) - limit} more)" if len(pages) > limit else "")


def ocr_one_page(pdf_path: Path, page_num: int, dpi: int, lang: str, tmp_root: Path,
                 tsv: bool = False, tesseract: str | None = None) -> str:
    # tmp_root is a run-wide scratch directory owned by the parent process, so
    # that a forcibly-terminated worker (Ctrl-C) still gets its leftovers
    # swept up by the parent's cleanup instead of orphaning files in /tmp.
    td = Path(tempfile.mkdtemp(prefix=f"p{page_num}-", dir=tmp_root))
    try:
        prefix = td / "p"
        subprocess.run(
            [
                "pdftoppm", "-png", "-r", str(dpi),
                "-f", str(page_num), "-l", str(page_num),
                str(pdf_path), str(prefix),
            ],
            check=True,
            capture_output=True,
        )
        imgs = sorted(td.glob("p*.png"))
        if not imgs:
            return ""
        result = run_text(
            [tesseract or tesseract_program(), str(imgs[0]), "stdout", "-l", lang] + (["tsv"] if tsv else []),
        )
        return result.stdout
    finally:
        shutil.rmtree(td, ignore_errors=True)


def pdf_page_labels(pdf_path: Path) -> dict[int, str]:
    """Printed page labels ("iv", "3-12", ...) keyed by 1-based physical page,
    only for pages whose label differs from the physical number. Empty if the
    PDF defines none or neither PyMuPDF nor pypdf is installed (both optional)."""
    labels = []
    try:
        import pymupdf
        with pymupdf.open(pdf_path) as doc:
            labels = [page.get_label() for page in doc]
    except ImportError:
        try:
            import pypdf
            labels = list(pypdf.PdfReader(pdf_path).page_labels)
        except ImportError:
            return {}
        except Exception:
            return {}
    except Exception:
        return {}
    return {i: lab for i, lab in enumerate(labels, start=1) if lab and lab != str(i)}


def page_marker(page_num: int, labels: dict[int, str]) -> str:
    label = labels.get(page_num)
    return f"--- Page {page_num} ({label}) ---" if label else f"--- Page {page_num} ---"


def assemble_pages(pdf_path: Path, texts: dict[int, str], page_markers: bool = True) -> str:
    """Join per-page texts in page order, with '--- Page N ---' markers unless disabled."""
    if not page_markers:
        return "\n".join(texts[pn].strip("\n") + "\n" for pn in sorted(texts))
    labels = pdf_page_labels(pdf_path)
    return "".join(
        f"\n\n{page_marker(pn, labels)}\n\n{texts[pn].strip()}\n" for pn in sorted(texts)
    )


def ocr_image(image_path: Path, lang: str, tesseract: str) -> str:
    """OCR a single standalone image file directly (no rasterisation needed)."""
    result = run_text(
        [tesseract, str(image_path), "stdout", "-l", lang],
    )
    return result.stdout


PANDOC_FORMAT_BY_EXT = {
    ".asciidoc": "asciidoc", ".adoc": "asciidoc", ".bib": "bibtex",
    ".biblatex": "biblatex", ".commonmark": "commonmark", ".creole": "creole",
    ".djot": "djot", ".docbook": "docbook", ".dokuwiki": "dokuwiki",
    ".endnotexml": "endnotexml", ".epub": "epub", ".fb2": "fb2",
    ".html": "html", ".htm": "html", ".ipynb": "ipynb", ".jats": "jats",
    ".jira": "jira", ".json": "json", ".latex": "latex", ".tex": "latex",
    ".man": "man", ".mediawiki": "mediawiki", ".muse": "muse", ".opml": "opml",
    ".org": "org", ".pod": "pod", ".ris": "ris", ".rst": "rst",
    ".rtf": "rtf", ".t2t": "t2t", ".textile": "textile", ".tikiwiki": "tikiwiki",
    ".tsv": "tsv", ".typst": "typst", ".vimwiki": "vimwiki", ".xml": "xml",
    ".odt": "odt",
}


def pandoc_extract(src_path: Path) -> str:
    input_format = PANDOC_FORMAT_BY_EXT.get(src_path.suffix.lower())
    try:
        command = ["pandoc", str(src_path)]
        if input_format:
            command.extend(["-f", input_format])
        command.extend(["-t", "plain"])
        result = run_text(
            command,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout
    except FileNotFoundError:
        pass
    if src_path.suffix.lower() == ".rtf":
        raw = read_source(src_path)
        text = re.sub(r"\\'[0-9a-fA-F]{2}", " ", raw)
        text = re.sub(r"\\[a-zA-Z]+\d* ?", "", text)
        text = re.sub(r"[{}]", "", text)
        return text
    return ""


def calibre_extract(src_path: Path) -> str:
    """Extract readable text through Calibre's ebook-convert command."""
    with tempfile.TemporaryDirectory(prefix="batchocr-calibre-") as td:
        converted = Path(td) / "converted.txt"
        result = run_text(
            ["ebook-convert", str(src_path), str(converted)],
        )
        if result.returncode != 0 or not converted.exists():
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(detail or "ebook-convert produced no output")
        return read_source(converted)


def book_extract(src_path: Path, force_engine: str | None = None) -> tuple[str, str]:
    """Use Calibre first, falling back to Pandoc when Calibre is unavailable.
    force_engine (from --engine) pins the choice instead: 'calibre' or 'pandoc',
    no fallback."""
    calibre = shutil.which("ebook-convert")
    pandoc = shutil.which("pandoc")

    if force_engine == "pandoc":
        if not pandoc:
            raise RuntimeError("pandoc is not installed")
        return pandoc_extract(src_path), "pandoc (--engine)"

    if force_engine == "calibre":
        if not calibre:
            raise RuntimeError("ebook-convert is not installed")
        return calibre_extract(src_path), "calibre (--engine)"

    if calibre:
        try:
            return calibre_extract(src_path), "calibre"
        except Exception as exc:
            if pandoc:
                print(f"[warn] Calibre failed for {src_path.name}: {exc}; falling back to Pandoc",
                      file=sys.stderr)
            else:
                raise
    else:
        print(f"[warn] ebook-convert not found; falling back to Pandoc for {src_path.name}",
              file=sys.stderr)

    if not pandoc:
        raise RuntimeError("Neither ebook-convert nor pandoc is installed")
    return pandoc_extract(src_path), "pandoc fallback"


def libreoffice_extract(src_path: Path) -> str:
    """Extract plain text from legacy Office/OpenDocument files."""
    soffice = find_tool("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise RuntimeError("soffice/libreoffice is not installed")
    with tempfile.TemporaryDirectory(prefix="batchocr-libreoffice-") as td:
        out_dir = Path(td) / "out"
        profile_dir = Path(td) / "profile"
        out_dir.mkdir()
        profile_dir.mkdir()
        profile_uri = profile_dir.as_uri()
        result = run_text(
            [
                soffice,
                f"-env:UserInstallation={profile_uri}",
                "--headless", "--convert-to", "txt:Text (encoded):UTF8",  # the default is the system code page
                "--outdir", str(out_dir), str(src_path),
            ],
        )
        converted = out_dir / f"{src_path.stem}.txt"
        if result.returncode != 0 or not converted.exists():
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(detail or "soffice produced no text output")
        return converted.read_text(encoding="utf-8-sig", errors="replace")


def is_office_lock_file(p: Path) -> bool:
    """Word, Excel and PowerPoint leave `~$name.docx` (a few bytes, no zip inside) while a document is open."""
    return p.name.startswith("~$")


def repair_office_zip(src: Path, dst: Path) -> int:
    """Copy an Office zip with two faults of some generators (.NET Open XML SDK, PowerShell scripts) mended; return how
    many parts changed. (1) A UTF-8 byte-order mark at the start of an XML part: PowerPoint opens it, pandoc's XML
    reader refuses it. (2) Absolute relationship targets (Target="/ppt/slides/slide1.xml") in .rels parts: pandoc
    looks for an entry named "/ppt/..." and fails with "Entry not found", so they are made relative to the part."""
    fixed = 0
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data, name = zin.read(info), info.filename
            if name.lower().endswith((".xml", ".rels")):
                new = data[3:] if data.startswith(b"\xef\xbb\xbf") else data
                if name.lower().endswith(".rels"):
                    # the part a .rels file describes lives one folder up from "_rels/": base = that folder
                    base = posixpath.dirname(posixpath.dirname(name))  # zip names always use "/"
                    new = re.sub(rb'(Target=")/([^"]*)(")',
                                 lambda m: m[1] + posixpath.relpath(m[2].decode("utf8", "replace"), base or ".").encode() + m[3],
                                 new)
                if new != data:
                    data, fixed = new, fixed + 1
            zout.writestr(info.filename, data)
    return fixed


def office_convert(source_path: Path, md_file: Path, pandoc_target: str,
                   save_images: bool) -> tuple[Path, Path]:
    """Convert a PPTX/DOCX to Markdown at exactly md_file; return its Markdown/media paths."""
    md_file.parent.mkdir(parents=True, exist_ok=True)
    # Always a per-document directory. Sharing md_file.parent let pandoc's
    # media/image1.png overwrite between decks, and OCR's rglob then picked up
    # other documents' images.
    media_root = (
        md_file.parent / f"{md_file.stem}_media" if save_images
        else md_file.parent / f".{md_file.stem}_media_tmp"
    )
    shutil.rmtree(media_root, ignore_errors=True)  # drop stale images from earlier runs
    media_root.mkdir(parents=True, exist_ok=True)
    source_format = source_path.suffix.lower().lstrip(".")
    targets = [
        pandoc_target,
        "markdown+tex_math_dollars+tex_math_single_backslash",
        "markdown",
        "gfm+tex_math_dollars",
        "gfm",
        "commonmark",
    ]
    last_err = ""
    pandoc_in, bom_tmp = source_path, None
    try:
        for target in targets:
            while True:
                result = run_text(
                    [
                        "pandoc", str(pandoc_in), "-f", source_format, "-t", target,
                        f"--extract-media={media_root}", "-o", str(md_file), "--wrap=none",
                    ],
                )
                if (result.returncode != 0 and bom_tmp is None and zipfile.is_zipfile(source_path)
                        and ("\\65279" in result.stderr or "Found content after root element" in result.stderr
                             or "Entry not found: /" in result.stderr)):
                    # a byte-order mark or absolute targets inside the Office file: convert a mended copy, retry this target
                    bom_tmp = tempfile.TemporaryDirectory()
                    pandoc_in = Path(bom_tmp.name) / source_path.name
                    if repair_office_zip(source_path, pandoc_in):
                        print(f"[fix] {source_path.name}: converted a mended copy (byte-order marks / absolute targets in its XML parts)", file=sys.stderr)
                        continue
                break
            if result.returncode == 0:
                return md_file, media_root
            if "not supported" in result.stderr or "Unknown extension" in result.stderr:
                last_err = result.stderr.strip()
                continue
            raise RuntimeError(f"Pandoc failed for {source_path.name}: {result.stderr.strip()}")
        raise RuntimeError(f"All Pandoc targets failed for {source_path.name}: {last_err}")
    finally:
        if bom_tmp is not None:
            bom_tmp.cleanup()


def office_inline_ocr(md_file: Path, media_root: Path, out_dir: Path,
                      source_name: str, langs: str, report_path: Path | None,
                      tesseract: str | None) -> int:
    """OCR extracted Office images and place each result below its image."""
    if tesseract is None:
        print("[warn] tesseract not found; Office image OCR skipped", file=sys.stderr)
        return 0

    images = []
    for ext in ("*.png", "*.jpg", "*.jpeg", "*.tiff", "*.bmp", "*.emf", "*.wmf"):
        images.extend(media_root.rglob(ext))
    ocr_results = []
    for image in sorted(set(images)):
        try:
            if image.stat().st_size < 1024:
                continue
            result = run_text(
                [tesseract, str(image), "stdout", "-l", langs, "--psm", "6"],
                timeout=30,
            )
            text = result.stdout.strip()
            if text and len(text) > 2:
                ocr_results.append((image.relative_to(out_dir), text))
        except Exception as exc:
            print(f"[warn] OCR failed for {image.name}: {exc}", file=sys.stderr)

    if not ocr_results:
        return 0

    markdown = md_file.read_text(encoding="utf-8")
    for relative, text in ocr_results:
        relative_text = str(relative).replace("\\", "/")
        marker = (
            f"\n\n<!-- BEGIN IMAGE OCR: {relative_text} -->\n"
            f"{text}\n"
            f"<!-- END IMAGE OCR: {relative_text} -->"
        )
        pattern = re.compile(
            r"(?m)^(?P<line>.*!\[[^\]]*\]\([^\n)]*"
            + re.escape(relative_text)
            + r"[^\n)]*\)[^\n]*)$"
        )
        markdown, count = pattern.subn(
            lambda match: match.group("line") + marker, markdown, count=1
        )
        if count == 0:
            markdown += f"\n\n![{relative.name}]({relative_text}){marker}\n"
    md_file.write_text(markdown, encoding="utf-8")

    if report_path:
        with report_path.open("w", encoding="utf-8") as report:
            report.write(f"# OCR from {source_name}\n\n")
            for relative, text in ocr_results:
                report.write(
                    f"### {relative}\n\n![{relative.name}]({relative})\n\n"
                    f"```\n{text}\n```\n\n---\n\n"
                )
    return len(ocr_results)


def pptx_fallback(source: Path, markdown: str, ratio: float) -> tuple[str, bool]:
    """Recover short slides from their XML, preserving the other Pandoc slides."""
    drawing = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    rel_ns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

    def relationships(archive, part):
        folder, name = posixpath.split(part)
        rels = posixpath.join(folder, "_rels", name + ".rels")
        try:
            root = ET.fromstring(archive.read(rels))
        except KeyError:
            return []
        return [(r.get("Id"), r.get("Type", ""),
                 posixpath.normpath(posixpath.join(folder, r.get("Target", ""))).lstrip("/"))
                for r in root if r.get("TargetMode") != "External"]

    def paragraphs(archive, part):
        root = ET.fromstring(archive.read(part))
        return ["".join(t.text or "" for t in p.iter(drawing + "t"))
                for p in root.iter(drawing + "p") if any(t.text for t in p.iter(drawing + "t"))] or [
                    t.text for t in root.iter(drawing + "t") if t.text]

    def letters(text):
        return sum(c.isalpha() for c in text)

    try:
        with zipfile.ZipFile(source) as archive:
            presentation = "ppt/presentation.xml"
            rels = {ident: target for ident, _, target in relationships(archive, presentation)}
            root = ET.fromstring(archive.read(presentation))
            slide_ids = root.findall(".//{http://schemas.openxmlformats.org/presentationml/2006/main}sldId")
            slides = []
            for slide_id in slide_ids:
                part = rels[slide_id.attrib[rel_ns + "id"]]
                text = paragraphs(archive, part)
                notes = []
                for _, kind, target in relationships(archive, part):
                    if kind.endswith("/notesSlide"):
                        notes.extend(paragraphs(archive, target))
                slides.append((text, notes))
    except (KeyError, ValueError, ET.ParseError, zipfile.BadZipFile):
        return markdown, False

    # Pandoc renders each slide as a heading. Only align when the boundaries are
    # unambiguous; otherwise retain its output rather than attach text to the wrong slide.
    headings = list(re.finditer(r"(?m)^#{1,2} [^\n]*$", markdown))
    if len(headings) != len(slides):
        return markdown, False
    sections = [markdown[m.start():headings[i + 1].start() if i + 1 < len(headings) else len(markdown)]
                for i, m in enumerate(headings)]
    slide_letters = sum(letters(" ".join(text)) for text, _ in slides)
    def section_letters(section):
        heading, _, body = section.partition("\n")
        title = re.sub(r"^#{1,2}\s+|\s*\{#[^}]+\}\s*$", "", heading)
        if re.fullmatch(r"Slide\s+\d+", title, re.IGNORECASE):
            title = ""
        return letters(title + body)

    body_letters = sum(section_letters(section) for section in sections)
    if not slide_letters or body_letters >= ratio * slide_letters:
        return markdown, False
    changed = False
    for i, (text, notes) in enumerate(slides):
        heading, _, body = sections[i].partition("\n")
        if section_letters(sections[i]) < ratio * letters(" ".join(text)):
            # Retain extracted image references for the existing image OCR stage.
            images = [line for line in body.splitlines() if "![" in line]
            sections[i] = heading + "\n\n" + "\n\n".join(text + notes + images) + "\n\n"
            changed = True
    return markdown[:headings[0].start()] + "".join(sections), changed


def process_office(source_path: Path, md_file_target: Path, pandoc_target: str,
                   save_images: bool, do_ocr: bool, langs: str,
                   report_path: Path | None, tesseract: str | None,
                   markdown_mode: bool = False, pptx_text_ratio: float = 0.5) -> tuple[Path, int]:
    md_file, media_root = office_convert(source_path, md_file_target, pandoc_target, save_images)
    try:
        if source_path.suffix.lower() == ".pptx":
            markdown = md_file.read_text(encoding="utf-8")
            recovered, used = pptx_fallback(source_path, markdown, pptx_text_ratio)
            if used:
                md_file.write_text(recovered, encoding="utf-8")
                print(f"[fix] {source_path.name}: used PPTX slide XML text fallback")
        image_count = office_inline_ocr(
            md_file, media_root, md_file.parent, source_path.name, langs, report_path, tesseract
        ) if do_ocr else 0
        if markdown_mode:
            markdown = md_file.read_text(encoding="utf-8")
            cleaned = remove_soft_hyphens(markdown)
            if cleaned != markdown:
                md_file.write_text(cleaned, encoding="utf-8")
        return md_file, image_count
    finally:
        if not save_images:
            shutil.rmtree(media_root, ignore_errors=True)


LIGATURES = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl",
             "ﬅ": "st", "ﬆ": "st"}
SOFT_HYPHEN = "\u00ad"
FIGURE_CAPTION = re.compile(
    r"^\s*fig(?:ure)?\.?\s+\d+(?:[.-]\d+)*(?:[a-z]\b)?"
    r"(?:\s*[.:–—)\-]|\s+(?=(?-i:[A-Z]))|\s*$)", re.IGNORECASE,
)
OCR_MIN_CONF = 70            # mean word confidence under which an OCR line cannot be a heading
OCR_HEADING_RATIO = 1.3      # an OCR line this much taller than the page median may be a heading
PROSE_CELL_WORDS = 8         # a table cell this long is a sentence: the 'table' is really a paragraph
PROVENANCE_COMMENT = f"<!-- text extracted with batchocr v{BATCHOCR_VERSION} -->"
MD_GUARD_TOLERANCE = 0.003   # share of a page's letters/digits a Markdown render may change


def require_markdown_deps():
    """Markdown mode needs PyMuPDF (AGPL-3.0, so installed separately, never bundled)."""
    try:
        import pymupdf
    except ImportError:
        sys.exit("PDF -> Markdown needs PyMuPDF (AGPL-3.0, installed separately): "
                 "pip install pymupdf   (plain-text mode works without it)")
    try:
        import m1ck4_pdfmd  # noqa: F401
    except ImportError as exc:
        sys.exit(f"PDF -> Markdown: the vendored m1ck4_pdfmd package is missing or broken ({exc})")
    return pymupdf


def tsv_to_pagetext(tsv: str):
    """Tesseract TSV -> PageText. One Block per Tesseract paragraph, in Tesseract's own
    reading order; one Span per line. The median word height of a line stands in for font
    size (robust to drop caps), quantised so only clearly taller lines (headings) differ
    from body text; lines Tesseract is unsure about are flagged low_conf and never become headings."""
    from m1ck4_pdfmd.models import Block, Line, PageText, Span

    lines: dict = {}
    page_h = 0
    for row in tsv.splitlines()[1:]:
        f = row.split("\t")
        if len(f) >= 12 and int(f[0]) == 1:
            page_h = int(f[9])
        if len(f) < 12 or int(f[0]) != 5 or not f[11].strip():
            continue
        ln = lines.setdefault((int(f[2]), int(f[3]), int(f[4])),
                              {"words": [], "h": [], "conf": [], "top": float("inf"), "bottom": 0,
                               "left": float("inf"), "right": 0})
        ln["words"].append(f[11].strip())
        ln["h"].append(int(f[9]))
        ln["conf"].append(float(f[10]))
        ln["left"] = min(ln["left"], int(f[6]))
        ln["right"] = max(ln["right"], int(f[6]) + int(f[8]))
        ln["top"] = min(ln["top"], int(f[7]))
        ln["bottom"] = max(ln["bottom"], int(f[7]) + int(f[9]))
    if not lines:
        return PageText()

    def median(xs):
        xs = sorted(xs)
        return xs[len(xs) // 2]

    heights = {k: median(v["h"]) for k, v in lines.items()}
    ref = [h for k, h in heights.items() if len(lines[k]["words"]) >= 2] or list(heights.values())
    body_h = median(ref) or 1
    blocks: dict = {}
    for key, v in lines.items():
        ratio = heights[key] / body_h
        text = " ".join(v["words"])
        starts_like_heading = text.lstrip("\"'\u201c\u2018([ ")[:1].isupper() or text[:1].isdigit()
        big = ratio >= OCR_HEADING_RATIO and starts_like_heading
        span = Span(text=text, size=11.0 * ratio if big else 11.0)
        if sum(v["conf"]) / len(v["conf"]) < OCR_MIN_CONF:
            span.low_conf = True
        line = Line(spans=[span])
        line.bbox = (v["left"], v["top"], v["right"], v["bottom"])
        if page_h:
            line.ymid = (v["top"] + v["bottom"]) / 2 / page_h
        blocks.setdefault(key[:2], []).append(line)
    return PageText(blocks=[Block(lines=ls) for ls in blocks.values()])


def _edge_key(text: str) -> str:
    """Line text with digits and punctuation removed: 'COLLISION CITY ... 92' and '... 93' match."""
    return " ".join(re.sub(r"[\W\d_]+", " ", text.lower()).split())


def strip_running_edges(pages):
    """Remove running headers/footers: lines in the top or bottom 12% of the page whose wording
    (page numbers ignored) repeats on at least 40% of the pages, and at least 3; alternating
    left/right headers are covered by the 40%. Page-number-only lines in those zones go too.
    A repeated line elsewhere on the page (table notes, form fields) is content and stays.
    Lines in a clearly larger font than the body are headings and stay. Pages without line
    geometry fall back to their first and last three lines.
    Returns (pages, removed line texts)."""
    from collections import Counter
    from m1ck4_pdfmd.models import Block

    def in_zone(ln, rank, n):
        y = getattr(ln, "ymid", None)
        return (y <= EDGE_ZONE or y >= 1 - EDGE_ZONE) if y is not None else (rank < 3 or rank >= n - 3)

    def zone_lines(page):
        flat = [(bi, li, ln) for bi, b in enumerate(page.blocks) for li, ln in enumerate(b.lines)
                if ln.text().strip()]
        sizes = sorted(sp.size for _, _, ln in flat for sp in ln.spans if sp.size > 0)
        body = sizes[len(sizes) // 2] if sizes else 0
        # a line set clearly larger than the body text is a heading, not a running header
        return [(bi, li, ln) for rank, (bi, li, ln) in enumerate(flat)
                if in_zone(ln, rank, len(flat))
                and not (body and max((sp.size for sp in ln.spans), default=0) >= 1.25 * body)]

    def edge_key(text):
        k = _edge_key(text)
        return k if len(re.sub(r"\W", "", k)) >= 3 else ""

    zones = [zone_lines(page) for page in pages]
    need = max(3, int(0.4 * len(pages) + 0.999))
    seen = Counter(k for z in zones for k in {edge_key(ln.text()) for _, _, ln in z} - {""})
    repeated = {k for k, n in seen.items() if n >= need}

    removed = []
    for page, z in zip(pages, zones):
        drop = {(bi, li) for bi, li, ln in z
                if edge_key(ln.text()) in repeated
                or re.fullmatch(r"[\W_]{0,2}\d{1,3}[\W_]{0,2}", ln.text().strip())}
        if drop:
            removed.extend(page.blocks[bi].lines[li].text().strip() for bi, li in sorted(drop))
            page.blocks = [
                Block(lines=[ln for li, ln in enumerate(b.lines) if (bi, li) not in drop])
                for bi, b in enumerate(page.blocks)
            ]
            page.blocks = [b for b in page.blocks if b.lines]
    return pages, removed


def remove_soft_hyphens(text: str) -> str:
    """Remove discretionary hyphens and join a word across a single newline."""
    return re.sub(r"(?<=\w)\u00ad[ \t]*\r?\n[ \t]*(?=\w)", "", text).replace(SOFT_HYPHEN, "")


def join_soft_wrapped_line(previous, line):
    """Join the continued word using its original starting style."""
    if not re.search(r"\w\u00ad$", previous.text().rstrip()):
        return False
    text = line.text()
    trimmed = text.lstrip()
    word = re.match(r"[\w\u00ad]+", trimmed)
    if not word:
        return False

    while previous.spans and not previous.spans[-1].text.strip():
        previous.spans.pop()
    tail = previous.spans[-1]
    tail.text = tail.text.rstrip()[:-1] + word[0]
    consumed = len(text) - len(trimmed) + word.end()
    for span in line.spans:
        if consumed >= len(span.text):
            consumed -= len(span.text)
        else:
            span.text = span.text[consumed:]
            consumed = 0
            previous.spans.append(span)
    return True


def clean_pdf_soft_hyphens(page):
    """Rejoin soft-wrapped words before rendering loses the original line breaks."""
    blocks = []
    for block in page.blocks:
        if blocks and blocks[-1].lines and block.lines:
            previous, following = blocks[-1].lines[-1], block.lines[0]
            a, b = getattr(previous, "bbox", None), getattr(following, "bbox", None)
            if (a and b and overlaps_horizontally(a, b)
                    and 0 <= b[1] - a[3] <= a[3] - a[1]
                    and join_soft_wrapped_line(previous, following)):
                blocks[-1].lines.extend(block.lines[1:])
                continue
        blocks.append(block)

    page.blocks = blocks
    for block in blocks:
        lines = []
        for line in block.lines:
            if not lines or not join_soft_wrapped_line(lines[-1], line):
                lines.append(line)
        block.lines = lines
        for line in lines:
            for span in line.spans:
                span.text = span.text.replace(SOFT_HYPHEN, "")


def dehyphenate(pages) -> int:
    """Join words broken across lines ('per-' / 'formance'). A document that elsewhere spells
    the word hyphenated ('twentieth-century') keeps the hyphen; otherwise it is dropped.
    Lines are merged here so the renderer never sees a line-final hyphen. Returns joins made."""
    from collections import Counter
    vocab = Counter(w for page in pages for blk in page.blocks for ln in blk.lines
                    for w in re.findall(r"\w+(?:-\w+)*", ln.text().lower()))
    joins = 0
    for page in pages:
        for blk in page.blocks:
            out = []
            for ln in blk.lines:
                prev = out[-1] if out else None
                if prev is not None and prev.spans and ln.spans:
                    ptxt = prev.text().rstrip()
                    nxt = ln.spans[0].text.lstrip()
                    left = re.search(r"([^\W\d_]+)-$", ptxt)
                    right = re.match(r"([^\W\d_]+)", nxt)
                    if left and right and nxt[:1].islower():
                        lw, rw = left.group(1).lower(), right.group(1).lower()
                        keep = vocab[f"{lw}-{rw}"] > vocab[lw + rw]
                        tail = prev.spans[-1]
                        tail.text = tail.text.rstrip()
                        if not keep:
                            tail.text = tail.text[:-1]
                        first = ln.spans[0]
                        first.text = first.text.lstrip()
                        if (tail.bold, tail.italic) == (first.bold, first.italic):
                            tail.text += first.text
                            prev.spans.extend(ln.spans[1:])
                        else:
                            prev.spans.extend(ln.spans)
                        joins += 1
                        continue
                out.append(ln)
            blk.lines = out
    return joins


def pdf_page_pagetext(page):
    """Native page -> PageText; each line also gets .ymid, its vertical centre as a share of the page height."""
    from m1ck4_pdfmd.models import PageText
    d = page.get_text("dict")
    pt = PageText.from_pymupdf(d)
    height = d.get("height") or 0
    boxes = [ln["bbox"] for b in d.get("blocks", []) if "lines" in b for ln in b["lines"]
             if any(sp.get("text") for sp in ln.get("spans", []))]
    lines = [ln for blk in pt.blocks for ln in blk.lines]
    if len(boxes) == len(lines):
        for ln, bb in zip(lines, boxes):
            ln.bbox = bb
            if height:
                ln.ymid = (bb[1] + bb[3]) / 2 / height
    return pt


def block_bbox(block):
    boxes = [ln.bbox for ln in block.lines if hasattr(ln, "bbox")]
    if not boxes:
        return None
    left, top, right, bottom = zip(*boxes)
    return min(left), min(top), max(right), max(bottom)


def overlaps_horizontally(a, b):
    return a[0] < b[2] and b[0] < a[2]


def is_figure_caption(block):
    return bool(block.lines and FIGURE_CAPTION.match(block.lines[0].text()))


def join_figure_caption_blocks(page):
    """Collect close, same-size continuation lines into the caption's first block."""
    if not any(is_figure_caption(block) for block in page.blocks):
        return

    positioned = [(block_bbox(block), i, block) for i, block in enumerate(page.blocks)]
    positioned = sorted((entry for entry in positioned if entry[0]),
                        key=lambda entry: (entry[0][1], entry[0][0]))
    joined = set()
    for anchor, caption_index, caption in positioned:
        if not is_figure_caption(caption):
            continue
        for box, i, block in positioned:
            if i == caption_index or i in joined:
                continue
            tail = caption.lines[-1]
            if not hasattr(tail, "bbox") or box[1] < tail.bbox[3]:
                continue
            if box[1] - tail.bbox[3] > tail.bbox[3] - tail.bbox[1]:
                break
            if not overlaps_horizontally(anchor, box):
                continue
            if is_figure_caption(block) or tail.spans[-1].size != block.lines[0].spans[0].size:
                break
            caption.lines.extend(block.lines)
            joined.add(i)
    page.blocks = [block for i, block in enumerate(page.blocks) if i not in joined]


def order_figure_captions(page):
    """Place caption blocks using their coordinates and keep body blocks in stream order."""
    body, captions = [], []
    for block in page.blocks:
        box = block_bbox(block)
        if box and is_figure_caption(block):
            captions.append((block, box, len(body)))
        else:
            body.append((block, box))
    if not captions:
        return

    placed = {}
    positioned = [(i, box) for i, (_, box) in enumerate(body) if box]
    for block, box, original in sorted(captions, key=lambda entry: (entry[1][1], entry[1][0])):
        column = [(i, b) for i, b in positioned if overlaps_horizontally(box, b)] or positioned
        preceding = [i for i, b in column if b[3] <= box[1]]
        fallback = preceding[-1] + 1 if preceding else original
        insertion = next((i for i, b in column if b[1] >= box[3]), fallback)
        placed.setdefault(insertion, []).append(block)
    page.blocks = [
        block
        for i in range(len(body) + 1)
        for block in placed.get(i, []) + ([body[i][0]] if i < len(body) else [])
    ]


def expand_ligatures(pages) -> None:
    for page in pages:
        for blk in page.blocks:
            for ln in blk.lines:
                for sp in ln.spans:
                    if any(c in sp.text for c in LIGATURES):
                        sp.text = "".join(LIGATURES.get(c, c) for c in sp.text)


def _letters(text: str):
    from collections import Counter
    return Counter(c for c in text.lower() if c.isalnum())


def _page_letters(page):
    return _letters("".join(ln.text() for blk in page.blocks for ln in blk.lines))


def prune_prose_tables(page) -> int:
    """Un-table detections whose cells are sentences: a paragraph cut at wide word gaps is not a
    table. A multi-block table drops its continuation marks too. Returns tables dropped."""
    dropped = 0
    for i, blk in enumerate(page.blocks):
        grid = getattr(blk, "table_grid", None)
        if not getattr(blk, "is_table", False) or not grid:
            continue
        cells = [c for row in grid for c in row if c.strip()]
        if cells and sum(len(c.split()) >= PROSE_CELL_WORDS for c in cells) / len(cells) >= 0.2:
            blk.is_table, blk.table_grid = False, None
            for nxt in page.blocks[i + 1:]:
                if not getattr(nxt, "table_continuation", False):
                    break
                nxt.table_continuation = False
            dropped += 1
    return dropped


def render_page_guarded(base_page, body_size, options, render_document, verbose=0, label=""):
    """Render one page, trying the table and math stages first and falling back to simpler
    rendering when the output no longer contains the page's letters and digits. A page
    never loses text to a detector: the least-changed attempt wins."""
    import copy
    from dataclasses import replace
    from m1ck4_pdfmd import transform as T
    from m1ck4_pdfmd.models import PageText

    sections = [(caption, PageText(blocks=list(blocks)))
                for caption, blocks in groupby(base_page.blocks, key=is_figure_caption)]
    caption_options = replace(options, caps_to_headings=False, heading_size_ratio=float("inf"))
    want = _page_letters(base_page)
    total = sum(want.values()) or 1
    best = None
    for stage, (tables, math) in enumerate(((True, True), (True, False), (False, False))):
        parts = []
        for caption, section in sections:
            page = copy.deepcopy(section)
            if caption:
                for block in page.blocks:
                    for line in block.lines:
                        line.spans[-1].text = line.spans[-1].text.rstrip()
            else:
                if tables:
                    page = T.annotate_tables([page])[0]
                    prune_prose_tables(page)
                if math:
                    T.annotate_math_on_page(page)
            part = render_document([page], caption_options if caption else options,
                                   body_sizes=[body_size]).strip()
            if part:
                parts.append(part)
        md = "\n\n".join(parts) + "\n"
        diff = sum(((want - _letters(md)) + (_letters(md) - want)).values()) / total
        if best is None or diff < best[0]:
            best = (diff, md, stage)
        if diff <= MD_GUARD_TOLERANCE:
            break
    diff, md, stage = best
    if verbose and (stage or diff > MD_GUARD_TOLERANCE):
        print(f"[md] {label}: simplified rendering "
              f"({['', 'no math', 'no tables or math'][stage]}), {diff:.1%} of characters differ")
    return md, stage, diff


def pages_to_markdown(pdf_path: Path, total: int, ocr_tsv: dict, page_limit: int | None, *,
                      page_markers=True, page_breaks=False, verbose=0, native_pdf: Path | None = None,
                      strip_edges=True, provenance=True, page_numbers=None):
    """Whole-document Markdown. Pages in ocr_tsv (page -> Tesseract TSV) are OCR pages; every
    other page is read from its native text layer (PyMuPDF), so a PDF may mix both."""
    pymupdf = require_markdown_deps()
    from m1ck4_pdfmd import transform as T
    from m1ck4_pdfmd.models import Options
    from m1ck4_pdfmd.render import render_document

    pymupdf.TOOLS.mupdf_display_errors(False)
    if page_numbers is None:
        last = min(total, page_limit) if page_limit else total
        page_numbers = range(1, last + 1)
    pages = []
    with pymupdf.open(native_pdf or pdf_path) as doc:
        for pn in page_numbers:
            pages.append(tsv_to_pagetext(ocr_tsv[pn]) if pn in ocr_tsv
                         else pdf_page_pagetext(doc[pn - 1]))
    expand_ligatures(pages)
    options = Options(defragment_short=False, insert_page_breaks=False)

    pages = T.strip_drop_caps(pages)
    removed = []
    if strip_edges and len(pages) >= MIN_PAGES_HEADER_FOOTER:
        pages, removed = strip_running_edges(pages)
        if removed:
            shown = "; ".join(dict.fromkeys(removed[:4]))
            print(f"[md] removed {len(removed)} running header/footer/page-number line(s), e.g. {shown!r}")
    for page in pages:
        join_figure_caption_blocks(page)
        order_figure_captions(page)
        clean_pdf_soft_hyphens(page)
    dehyphenate(pages)
    pages = T.merge_bullet_lines(pages)
    body_sizes = T.estimate_body_size(pages)

    labels = pdf_page_labels(pdf_path) if page_markers else {}
    parts, simplified = [], 0
    for pn, page, body in zip(page_numbers, pages, body_sizes):
        md, stage, _ = render_page_guarded(page, body, options, render_document,
                                           verbose, f"page {pn}")
        simplified += bool(stage)
        head = []
        if page_breaks and parts:
            head.append("---")
        if page_markers:
            head.append(page_marker_comment(pn, labels))
        parts.append("\n\n".join(head + ([md.strip()] if md.strip() else [])))
    text = re.sub(r"\n{3,}", "\n\n", "\n\n".join(p for p in parts if p)).strip() + "\n"
    if provenance:
        text += f"\n{PROVENANCE_COMMENT}\n"
    return remove_soft_hyphens(text), {"pages": len(pages), "ocr_pages": len(ocr_tsv), "simplified": simplified,
                  "removed_lines": len(removed)}


def page_marker_comment(page_num: int, labels: dict) -> str:
    label = labels.get(page_num)
    return f"<!-- Page {page_num} ({label}) -->" if label else f"<!-- Page {page_num} -->"


def markdown_stats(md: str) -> str:
    lines = md.splitlines()
    words = len(re.findall(r"\w+", md))
    headings = sum(l.startswith("#") for l in lines)
    tables = sum(1 for l in lines if re.match(r"\|[ :|-]+\|$", l) and "---" in l)
    items = sum(1 for l in lines if re.match(r"(- |\d+\. )", l))
    return f"{words} words, {headings} headings, {tables} tables, {items} list items"


def run_ocrmypdf(pdf_path: Path, lang: str, tmp_root: Path,
                 tesseract: str | None = None, page_numbers=None) -> Path:
    """Run OCRmyPDF and return the OCRed copy for native text extraction."""
    exe = shutil.which("ocrmypdf")
    if exe is None:
        raise RuntimeError("--ocr ocrmypdf needs ocrmypdf (brew install ocrmypdf, or pipx install ocrmypdf)")
    out = tmp_root / f"{pdf_path.stem}.ocr.pdf"
    env = None
    if tesseract is not None:
        # OCRmyPDF finds its Tesseract by name on PATH.
        bin_dir = tmp_root / "bin"
        bin_dir.mkdir(exist_ok=True)
        command = bin_dir / "tesseract"
        if not command.exists():
            command.symlink_to(tesseract)
        env = {**os.environ, "PATH": str(bin_dir) + os.pathsep + os.environ.get("PATH", os.defpath)}
    pages_arg = []
    if page_numbers is not None:
        spans = []
        for _, group in groupby(enumerate(page_numbers), key=lambda item: item[1] - item[0]):
            run = [number for _, number in group]
            spans.append(str(run[0]) if len(run) == 1 else f"{run[0]}-{run[-1]}")
        pages_arg = ["--pages", ",".join(spans)]
    result = run_text([exe, "--force-ocr", "-l", lang, *pages_arg, str(pdf_path), str(out)], env=env)
    if result.returncode != 0 or not out.exists():
        lines = (result.stderr or result.stdout).strip().splitlines()
        raise RuntimeError(f"ocrmypdf failed: {lines[-1] if lines else 'no output'}")
    return out


def pdf_assets_dir(md_path: Path) -> Path:
    return md_path.with_name(md_path.stem + "_assets")


def export_pdf_images(pdf_path: Path, md_path: Path, md_text: str, page_numbers,
                      assets_dir: Path, exported: set[Path]) -> str:
    """Export embedded images as PNGs and append links relative to the Markdown."""
    from m1ck4_pdfmd.pipeline import _append_image_refs

    pymupdf = require_markdown_deps()
    assets_dir.mkdir(parents=True, exist_ok=True)
    try:
        link_dir = Path(os.path.relpath(assets_dir, md_path.parent)).as_posix()
    except ValueError:  # On Windows the two directories can be on different drives.
        link_dir = None

    mapping = {}
    with pymupdf.open(pdf_path) as doc:
        for pn in page_numbers:
            page_index = pn - 1
            for idx, image in enumerate(doc[page_index].get_images(full=True), start=1):
                target = assets_dir / f"img_{page_index + 1:03d}_{idx:02d}.png"
                if target in exported:
                    sys.exit(f"{pdf_path.name}: image export would overwrite {target}")
                try:
                    pix = pymupdf.Pixmap(doc, image[0])
                    if pix.colorspace and pix.colorspace.n > 3:
                        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                    if pix.alpha:
                        pix = pymupdf.Pixmap(pix, 0)
                    pix.save(str(target))
                except Exception as exc:
                    print(f"[warn] {pdf_path.name}: could not export {target.name}: {exc}",
                          file=sys.stderr)
                    continue
                exported.add(target)
                link = target.as_uri() if link_dir is None else quote(
                    (Path(link_dir) / target.name).as_posix())
                mapping.setdefault(page_index, []).append(link)
    if mapping:
        print(f"[md] Exported images to folder: {assets_dir}")
    return _append_image_refs(md_text, mapping)


def parse_engine_overrides(specs: list, ap: argparse.ArgumentParser) -> dict:
    """Turn --engine FORMAT=ENGINE specs into an {extension: engine} map.
    FORMAT is a bare extension (docx, epub, cbz, ...) or a group alias:
    'office' means docx+pptx, 'ebook' means every Calibre-supported extension."""
    groups = {"office": OFFICE_EXT, "ebook": CALIBRE_EXT}
    overrides = {}
    for spec in specs:
        if "=" not in spec:
            ap.error(f"--engine expects FORMAT=ENGINE, got: {spec!r}")
        fmt, engine = spec.split("=", 1)
        fmt = fmt.strip().lower().lstrip(".")
        engine = engine.strip().lower()
        exts = groups.get(fmt, {f".{fmt}"})
        for ext in exts:
            valid = ENGINE_CHOICES.get(ext)
            if valid is None:
                ap.error(
                    f"--engine: unknown format {fmt!r} -- supported: docx, pptx, "
                    f"office (both), ebook (all Calibre formats), or any Calibre "
                    f"extension such as epub, mobi, cbz"
                )
            if engine not in valid:
                ap.error(f"--engine {fmt}={engine!r}: engine must be one of {sorted(valid)}")
            overrides[ext] = engine
    return overrides


def sniff_document(path: Path) -> str:
    """Return the suffix for a PDF, Office ZIP or plain-text stream."""
    with path.open("rb") as stream:
        if stream.read(4) == b"%PDF":
            return ".pdf"
    try:
        with zipfile.ZipFile(path) as archive:
            parts = archive.namelist()
            if any(part.startswith("word/") for part in parts):
                return ".docx"
            if any(part.startswith("ppt/") for part in parts):
                return ".pptx"
    except zipfile.BadZipFile:
        pass
    return ".txt"


def validate_http_url(url: str):
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"}:
        raise ValueError("only HTTP and HTTPS URLs are supported")
    if parts.username is not None or parts.password is not None:
        raise ValueError("credentials in URLs are refused")
    if not parts.hostname:
        raise ValueError("URL is missing a host")
    return parts


class HttpOnlyRedirect(HTTPRedirectHandler):
    def http_error_302(self, req, fp, code, msg, headers):
        # urllib normally drains a redirect body before opening its target.
        # Discard it so only the bounded final response is downloaded.
        fp.close()
        return super().http_error_302(req, io.BytesIO(), code, msg, headers)

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_http_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download_url(url: str, target: Path, max_bytes: int, timeout: float) -> None:
    """Stream an HTTP response to a temporary file with a byte limit."""
    with build_opener(HttpOnlyRedirect()).open(url, timeout=timeout) as response:
        length = response.headers.get("Content-Length", "")
        expected = int(length) if length.isascii() and length.isdigit() else None
        if expected is not None and expected > max_bytes:
            raise ValueError("download exceeds --max-download-mb")
        received = 0
        with target.open("wb") as stream:
            while chunk := response.read1(min(shutil.COPY_BUFSIZE, max_bytes - received + 1)):
                received += len(chunk)
                if received > max_bytes:
                    raise ValueError("download exceeds --max-download-mb")
                stream.write(chunk)
        if expected is not None and received != expected:
            raise ValueError(f"incomplete download ({received} of {expected} bytes)")


def use_utf8_streams():
    """Make our own standard streams UTF-8: redirected on Windows they take the system code page, which cannot
    hold every character. The error handler of each stream is kept."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)


def main():
    use_utf8_streams()
    ap = argparse.ArgumentParser(
        description="Batch force-OCR / extract text from a mixed folder of source documents."
    )
    ap.add_argument("--version", action="version", version=f"batchocr {BATCHOCR_VERSION}")
    ap.add_argument("inputs", nargs="+",
                     help="one or more source files, or a single source directory")
    ap.add_argument("--max-download-mb", type=float, default=DEFAULT_MAX_DOWNLOAD_MB, metavar="N",
                     help="maximum bytes per URL download in MiB (default: %(default)s)")
    ap.add_argument("--download-timeout", type=float, default=DEFAULT_DOWNLOAD_TIMEOUT, metavar="SECONDS",
                     help="HTTP socket timeout in seconds (default: %(default)s)")
    ap.add_argument("--from", dest="input_format", metavar="FORMAT",
                     help="override stdin format sniffing with a filename extension (e.g. pdf or txt)")
    ap.add_argument("-o", "--output", type=Path, default=None,
                     help="output directory (batch/multi-file mode), or -- with a single "
                          "input file, or with --concat -- an exact output file; "
                          "omit to write beside each input")
    ap.add_argument("-c", "--concat", action="store_true",
                     help="with multiple input files, merge all extracted text into the "
                          "single -o/--output file (each section headed by '=== filename ==='), "
                          "instead of -o needing to be a directory")
    ap.add_argument("-s", "--stdout", action="store_true",
                     help="print extracted text to the terminal instead of writing files "
                          "(single file: raw; directory/multi-file: merged with '=== filename ===' "
                          "headers, like --concat). Mutually exclusive with -o/--output; all "
                          "progress/status/manifest messages move to stderr so stdout stays clean "
                          "for piping into another command or script")
    ap.add_argument("-j", "--jobs", type=int, default=None,
                     help="parallel workers (default: CPU count)")
    ap.add_argument("--dpi", type=int, default=300,
                     help="OCR rasterisation DPI (default 300)")
    ap.add_argument("--lang", default="eng",
                     help="tesseract language(s), e.g. eng+rus for a mixed English/Russian document")
    ap.add_argument("--tesseract-path", type=Path, metavar="FILE",
                     help="use this executable for Tesseract (default: tesseract on PATH)")
    ap.add_argument("-H", "--hybrid", action="store_true",
                     help="hybrid PDF text extraction is on by default; this flag is kept only "
                          "for backward compatibility and does nothing extra (-H since -h is "
                          "taken by --help). Use --full-ocr to turn hybrid off instead")
    ap.add_argument("--full-ocr", action="store_true",
                     help="always force full-page Tesseract OCR on every PDF page, bypassing "
                          "native-text-layer detection -- this was the old default, still the "
                          "better choice for garbled/scanned sources")
    ap.add_argument("-t", "--to", choices=["txt", "md"], default="txt",
                     help="output format for PDFs and .txt files: txt (default) or md (Markdown with headings, "
                          "lists, tables and emphasis; a PDF needs PyMuPDF, installed separately, a .txt file "
                          "needs nothing: see --txt-structure). Other input types keep their usual output")
    ap.add_argument("--txt-structure", choices=["auto", "force", "off"], default="auto",
                     help="a .txt file read with --to md: auto (default) = guess headings, lists, tables and "
                          "code from how the text is typed, unless it measures as garbled (then paragraphs "
                          "only, with the rule that fired); force = always guess; off = paragraphs only. The "
                          "letters and digits never change")
    ap.add_argument("--ocr", choices=["off", "auto", "tesseract", "ocrmypdf"], default="auto",
                     help="PDF OCR policy: auto (default) = per-page hybrid; off = never OCR; "
                          "tesseract = OCR every page (same as --full-ocr); ocrmypdf = run "
                          "OCRmyPDF first and read its text layer")
    ap.add_argument("--export-images", action="store_true",
                     help="Markdown output: save the PDF's images to <name>_assets/ and append "
                          "references to them")
    ap.add_argument("--extract-images", type=Path, metavar="DIR",
                     help="--export-images with a specified folder (PDF to Markdown)")
    ap.add_argument("--pages", metavar="SPEC",
                     help="PDF pages in document order, e.g. 1,3,5-8 or 7- (default: all)")
    ap.add_argument("--page-breaks", action="store_true",
                     help="Markdown output: put a '---' rule between pages")
    ap.add_argument("--preview-only", action="store_true",
                     help="PDFs: process only the first 3 pages")
    ap.add_argument("--keep-headers", action="store_true",
                     help="Markdown output: keep running headers, footers and page numbers "
                          "(by default they are removed from PDFs of 4+ pages and listed in the log)")
    ap.add_argument("--no-provenance", action="store_true",
                     help="Markdown output: leave out the closing '<!-- text extracted with "
                          "batchocr vX.Y.Z -->' comment")
    ap.add_argument("--stats", action="store_true",
                     help="Markdown output: print word/heading/table/list counts when done")
    ap.add_argument("--no-progress", action="store_true", help="suppress [progress] lines")
    ap.add_argument("--no-color", action="store_true", help="accepted for compatibility; output is never coloured")
    ap.add_argument("-q", "--quiet", action="store_true", help="only errors and warnings on the terminal")
    ap.add_argument("-v", "--verbose", action="count", default=0,
                     help="more detail about page decisions (-v)")
    ap.add_argument("--layout", action="store_true",
                     help="native-text PDFs: use 'pdftotext -layout' (visual rows, the pre-1.2.0 "
                          "behavior) instead of reading-order extraction; keeps wide tables aligned "
                          "but interleaves columns line by line")
    ap.add_argument("--no-ocr-check", action="store_true",
                     help="hybrid mode: skip the OCR of one sampled page that cross-checks a "
                          "PDF's text layer against what is actually printed on the page")
    ap.add_argument("--ocr-check-confidence", type=float, default=OCR_CHECK_CONFIDENCE, metavar="N",
                     help="that check compares only words Tesseract reads with this confidence, "
                          "0 to 100 (default %(default)s)")
    ap.add_argument("--ocr-check-share", type=float, default=OCR_CHECK_MIN_SHARE, metavar="SHARE",
                     help="with a smaller share of such words the OCR cannot judge the page (wrong "
                          "--lang, very poor scan) and the PDF's own text is kept (default %(default)s)")
    ap.add_argument("--no-page-markers", action="store_true",
                    help="native-text PDFs: output pdftotext's text without '--- Page N ---' "
                         "markers (the pre-1.1.0 behavior); OCR output always keeps them. "
                         "Markdown output: drop the '<!-- Page N -->' comments")
    ap.add_argument("--quality-threshold", type=float, default=0.75,
                     help="native-quality cutoff for hybrid mode (default 0.75)")
    ap.add_argument("--engine", action="append", default=[], metavar="FORMAT=ENGINE",
                     help="pick the extraction backend for a format that has more than one; "
                          "repeatable. docx defaults to pandoc (Markdown + embedded-image OCR), "
                          "alt libreoffice (plain text only, no image OCR, output is .txt instead "
                          "of .md); pptx has no LibreOffice alternative and always uses pandoc. "
                          "ebook, or any Calibre extension such as epub/mobi/cbz, defaults to "
                          "calibre with a Pandoc fallback, alt pandoc (forces Pandoc, no Calibre "
                          "attempt). Example: --engine docx=libreoffice --engine epub=pandoc")
    ap.add_argument("--force", action="store_true",
                     help="reprocess files even if output already exists")
    ap.add_argument("-a", "--archive-dir", type=Path, default=None,
                     help="after processing, move each source file here once its output "
                          "exists -- keeps the input folder clean so future runs only see new files")
    ap.add_argument("-m", "--manifest", action="store_true",
                     help="write manifest.tsv (off by default in every mode); with --stdout, "
                          "the manifest is printed to stderr instead of written to disk")
    ap.add_argument("--meta-dir", type=Path, default=None,
                     help="directory for manifest, default log, and default Office OCR reports")
    ap.add_argument("--log", nargs="?", const="", metavar="FILE",
                     help="also write terminal progress to FILE; without a path, use meta_dir/batchocr.log")
    ap.add_argument("--save-images", action="store_true",
                     help="retain extracted Office images (default: temporary only)")
    ap.add_argument("--no-office-ocr", action="store_true",
                     help="skip OCR of images extracted from PPTX/DOCX")
    ap.add_argument("--ocr-report", nargs="?", const="", metavar="FILE",
                     help="also write a separate Office OCR report; without a path, use meta_dir/<stem>_images_ocr.md")
    ap.add_argument("--pandoc-to", default="markdown+tex_math_dollars",
                     help="preferred Pandoc target for PPTX/DOCX")
    ap.add_argument("--pptx-text-ratio", type=float, default=0.5, metavar="RATIO",
                     help="PPTX XML text fallback ratio (default: 0.5; 0 disables)")
    args = ap.parse_args()
    with ExitStack() as input_resources:
        run(args, ap, input_resources)


def run(args, ap, input_resources):
    if not math.isfinite(args.pptx_text_ratio) or not 0 <= args.pptx_text_ratio <= 1:
        ap.error("--pptx-text-ratio must be between 0 and 1")
    run_started = time.monotonic()
    try:
        tesseract = tesseract_program(args.tesseract_path)
    except (OSError, RuntimeError, ValueError) as exc:
        ap.error(f"--tesseract-path: {exc}")
    for option, value in [("--max-download-mb", args.max_download_mb),
                          ("--download-timeout", args.download_timeout)]:
        if not math.isfinite(value) or value <= 0:
            ap.error(f"{option} must be a finite positive number")
    mb_numerator, mb_denominator = args.max_download_mb.as_integer_ratio()
    max_bytes = mb_numerator * BYTES_PER_MIB // mb_denominator

    stdin_mode = "-" in args.inputs
    if stdin_mode:
        if len(args.inputs) != 1:
            ap.error("stdin (-) must be the only input")
        if args.output is not None:
            ap.error("stdin (-) writes to stdout and cannot be combined with -o/--output")
        args.stdout = True
    elif args.input_format is not None:
        ap.error("--from applies only to stdin (-)")
    if args.input_format is not None:
        suffix = "." + args.input_format.lower().removeprefix(".")
        if suffix == ".text":
            suffix = ".txt"
        if suffix not in INPUT_EXT:
            ap.error(f"--from: no handler for format {args.input_format!r}")
    else:
        suffix = None

    md_mode = args.to == "md"
    failed_files = {}

    def record_failure(source, reason):
        failed_files.setdefault(source, []).append(str(reason))

    def report_failures():
        if failed_files:
            print(f"batchocr: {len(failed_files)} file(s) failed:", file=sys.stderr)
            for source, reasons in failed_files.items():
                print(f"  {source.name}: {'; '.join(reasons)}", file=sys.stderr)

    if args.stdout and args.output is not None:
        sys.exit("--stdout/-s and -o/--output are mutually exclusive")
    engine_for = parse_engine_overrides(args.engine, ap)

    # --- resolve inputs: expand any shell-quoted glob patterns, keep literal
    # files/dirs as given. Every item here is checked to actually exist. ---
    resolved_inputs = []
    remote_inputs = set()
    if stdin_mode:
        scratch = Path(input_resources.enter_context(tempfile.TemporaryDirectory(prefix="batchocr-stdin-")))
        staged = scratch / "stream"
        with staged.open("wb") as target:
            shutil.copyfileobj(sys.stdin.buffer, target)
        source = staged.with_name("stdin" + (suffix or sniff_document(staged)))
        staged.rename(source)
        resolved_inputs.append(source)
        if args.archive_dir is not None:
            print("[warn] --archive-dir has no effect on stdin", file=sys.stderr)
            args.archive_dir = None
    for position, raw in enumerate([] if stdin_mode else args.inputs, start=1):
        if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", raw):
            label = f"URL input {position}"
            try:
                parts = validate_http_url(raw)
                name = unquote(parts.path.rsplit("/", 1)[-1])
                name = re.sub(r'[\x00-\x1f/\\<>:"|?*]', "_", name)
                if name in {"", ".", ".."}:
                    name = "download"
                label += f" ({parts.hostname}/{name})"
                scratch = Path(input_resources.enter_context(
                    tempfile.TemporaryDirectory(prefix="batchocr-download-")))
                staged = scratch / "body"
                download_url(raw, staged, max_bytes, args.download_timeout)
                source = staged.with_name(Path(name).stem + sniff_document(staged))
                staged.rename(source)
            except (ValueError, OSError, OverflowError, http.client.HTTPException) as exc:
                print(f"[error] {label}: {exc}", file=sys.stderr)
                record_failure(Path(label), exc)
                continue
            resolved_inputs.append(source)
            remote_inputs.add(source)
            continue
        raw_str = str(Path(raw).expanduser())
        if any(ch in raw_str for ch in "*?[") and not Path(raw_str).exists():
            matches = sorted(Path(p).resolve() for p in glob.glob(raw_str) if Path(p).is_file())
            if not matches:
                record_failure(Path(raw_str), "no files matched pattern")
            resolved_inputs.extend(matches)
        else:
            resolved_inputs.append(Path(raw_str).resolve())
    for p in resolved_inputs[:]:
        if not p.exists():
            record_failure(p, "input path not found")
            resolved_inputs.remove(p)
    locks = [p for p in resolved_inputs if p.is_file() and is_office_lock_file(p)]
    for p in locks:
        print(f"[skip] {p.name}: Office lock file (left behind while the document is open), not a document",
              file=sys.stderr)
    resolved_inputs = [p for p in resolved_inputs if p not in locks]
    if not resolved_inputs:
        report_failures()
        sys.exit(1 if failed_files else 0)

    def source_dir(source: Path) -> Path:
        return Path.cwd() if source in remote_inputs or stdin_mode else source.parent

    def archive_input(source: Path) -> None:
        if source not in remote_inputs:
            archive_source(source, args.archive_dir)

    # A single directory is batch mode. Anything else (one file, or several
    # files) never gets to silently swallow a positional "output" argument --
    # output is only ever taken from the explicit -o/--output flag, which is
    # what stops a second *input* file from being mistaken for an output
    # target and overwritten.
    is_dir_mode = not failed_files and len(resolved_inputs) == 1 and resolved_inputs[0].is_dir()
    if is_dir_mode:
        input_path = resolved_inputs[0]
        single_file = False
        selected_file = None
        explicit_files = None
    else:
        for p in resolved_inputs:
            if p.is_dir():
                sys.exit(
                    f"{p} is a directory; pass a single directory on its own, "
                    "not mixed with other inputs"
                )
        single_file = not failed_files and len(resolved_inputs) == 1
        input_path = resolved_inputs[0]
        selected_file = input_path if single_file else None
        explicit_files = None if single_file else resolved_inputs
        if single_file and input_path.suffix.lower() not in INPUT_EXT:
            sys.exit("No handler is registered for this single-file extension")

    if args.concat and single_file:
        print("[warn] --concat/-c only applies with a directory or multiple input files; ignoring",
              file=sys.stderr)
        args.concat = False

    def resolve_concat_target(requested: Path | None) -> Path:
        """Validate -o for --concat (dir batch or multi-file) and return the merge target."""
        if requested is None or not requested.expanduser().suffix:
            sys.exit(
                "--concat/-c requires -o/--output to be an exact output filename "
                "(e.g. -o notes.txt), not a directory"
            )
        target = requested.expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        if args.save_images:
            print(
                "[warn] --save-images has no effect on Office files in --concat mode "
                "(each conversion uses a throwaway scratch directory)",
                file=sys.stderr,
            )
        return target

    single_output_path = None
    concat_target = None
    requested_output = args.output
    if args.stdout:
        # Real output goes to the terminal; this is just a harmless default
        # location for manifest.tsv (no per-file writes happen in this mode).
        args.output_dir = input_path if is_dir_mode else source_dir(input_path)
        if args.save_images:
            print("[warn] --save-images has no effect on Office files with --stdout "
                  "(each conversion uses a throwaway scratch directory)", file=sys.stderr)
    elif is_dir_mode:
        if args.concat:
            concat_target = resolve_concat_target(requested_output)
            args.output_dir = None
        elif requested_output is not None:
            args.output_dir = requested_output.expanduser()
        else:
            # No -o and no --concat: merge the whole directory into
            # "<dirname>.txt" beside it -- the same "write beside the input,
            # named after it" convention single-file mode already uses.
            concat_target = input_path.parent / f"{input_path.name}{'.md' if md_mode else '.txt'}"
            args.output_dir = None
            args.concat = True
    elif single_file:
        if requested_output is None:
            args.output_dir = source_dir(input_path)
        else:
            requested_output = requested_output.expanduser()
            # In single-file mode, a filename (e.g. output.txt) means exactly
            # that file; a directory (or '.') keeps the normal stem-based name.
            if requested_output.exists() and requested_output.is_dir():
                args.output_dir = requested_output
            elif requested_output.suffix:
                single_output_path = requested_output.resolve()
                args.output_dir = single_output_path.parent
            elif requested_output.exists():
                sys.exit(
                    f"{requested_output} already exists and has no file extension; point "
                    "-o/--output at a directory, or an exact filename with an extension"
                )
            else:
                args.output_dir = requested_output
    else:
        # Several explicit input files, no single shared input directory.
        if args.concat:
            concat_target = resolve_concat_target(requested_output)
            args.output_dir = None
        elif requested_output is None:
            args.output_dir = None  # each file's output is written beside itself
        else:
            requested_output = requested_output.expanduser()
            if requested_output.suffix and not (requested_output.exists() and requested_output.is_dir()):
                sys.exit(
                    "-o/--output must be a directory when multiple input files are given "
                    f"(got what looks like a single filename: {requested_output}). "
                    "Pass --concat/-c to merge them into that one file, or --stdout to "
                    "print them to the terminal instead."
                )
            args.output_dir = requested_output

    if args.output_dir is not None:
        args.output_dir = args.output_dir.expanduser().resolve()
        args.output_dir.mkdir(parents=True, exist_ok=True)
        default_meta_dir = args.output_dir
    elif concat_target is not None:
        default_meta_dir = concat_target.parent
    else:
        default_meta_dir = source_dir(input_path)
    args.meta_dir = (args.meta_dir or default_meta_dir).expanduser().resolve()
    args.meta_dir.mkdir(parents=True, exist_ok=True)

    def output_for(source: Path, extension: str) -> Path:
        if single_output_path is not None:
            return single_output_path
        base_dir = args.output_dir if args.output_dir is not None else source_dir(source)
        return base_dir / f"{source.stem}{extension}"

    def should_skip(out_path: Path) -> bool:
        # No sensible "existing output" to compare against once several
        # sources are being merged into one stream (file or stdout).
        return (
            out_path.exists() and not args.force and not single_file
            and not args.concat and not args.stdout
        )

    def route_output(source: Path, extension: str, text: str) -> str:
        """Send extracted text to wherever it belongs; return a label for the log line."""
        if args.stdout:
            if single_file:
                sys.__stdout__.write(text if stdin_mode or text.endswith("\n") else text + "\n")
                return "(stdout)"
            concat_entries[source] = text
            return "(stdout, pending merge)"
        if args.concat:
            concat_entries[source] = text
            return concat_target.name
        out_path = output_for(source, extension)
        out_path.write_text(text, encoding="utf-8")
        return out_path.name
    if is_dir_mode:
        # Natural (numeric-aware) sort so a folder of page images -- page2.png,
        # page10.png, ... -- merges back together in the right page order.
        all_files = sorted((p for p in input_path.iterdir() if p.is_file() and not is_office_lock_file(p)), key=natural_sort_key)
    elif single_file:
        all_files = [selected_file]
    else:
        all_files = explicit_files
    pdf_files, direct_files, calibre_files, libreoffice_files, pandoc_files, office_files, image_files, other_files = [], [], [], [], [], [], [], []
    for f in all_files:
        ext = f.suffix.lower()
        if ext in PDF_EXT:
            pdf_files.append(f)
        elif ext in DIRECT_EXT:
            direct_files.append(f)
        elif ext in CALIBRE_EXT:
            calibre_files.append(f)
        elif ext in LIBREOFFICE_EXT:
            libreoffice_files.append(f)
        elif ext in PANDOC_EXT:
            pandoc_files.append(f)
        elif ext in OFFICE_EXT:
            office_files.append(f)
        elif ext in IMAGE_EXT:
            image_files.append(f)
        else:
            other_files.append(f)

    if is_dir_mode and not args.stdout:
        sources = {f.resolve(): f for f in all_files}
        if args.concat:
            if concat_target.resolve() in sources:
                ap.error(f"directory merge output would overwrite input {concat_target}")
        else:
            outputs = {}
            for f in all_files:
                if f in other_files:
                    continue
                ext = f.suffix.lower()
                markdown = (ext in OFFICE_EXT and engine_for.get(ext) != "libreoffice"
                            or md_mode and ext in PDF_EXT | {".txt"})
                target = output_for(f, ".md" if markdown else ".txt").resolve()
                if target in sources:
                    ap.error(f"{f.name}: output would overwrite input {sources[target].name}")
                if target in outputs:
                    ap.error(f"{f.name} and {outputs[target].name} both write to {target}")
                outputs[target] = f

    if args.pages is not None:
        non_pdfs = [f.name for f in all_files if f.suffix.lower() not in PDF_EXT]
        if non_pdfs:
            ap.error(f"--pages applies only to PDFs: {', '.join(non_pdfs)}")

    if md_mode and args.extract_images is not None:
        args.extract_images = args.extract_images.expanduser().resolve()
        if args.export_images and pdf_files:
            if args.concat or args.stdout:
                ap.error("--export-images has no asset folder with --concat/--stdout")
            for pdf in pdf_files:
                default_assets = pdf_assets_dir(output_for(pdf, ".md")).resolve()
                if args.extract_images != default_assets:
                    ap.error(f"--extract-images disagrees with --export-images: expected {default_assets}")

    pdf_selections = {}
    if args.pages is not None and pdf_files:
        check_pdf_tools(tesseract)
        # Validate the whole batch before opening any document outputs.
        for pdf in pdf_files[:]:
            count = pdf_page_count(pdf)
            if not count:
                record_failure(pdf, "pdfinfo reported zero pages")
                pdf_files.remove(pdf)
                continue
            try:
                pdf_selections[pdf] = select_pdf_pages(args.pages, count)
            except ValueError as exc:
                ap.error(f"{pdf.name}: {exc}")

    if args.log is not None:
        log_path = args.meta_dir / "batchocr.log" if args.log == "" else Path(args.log).expanduser().resolve()
        enable_logging(log_path)
    if args.archive_dir:
        args.archive_dir.mkdir(parents=True, exist_ok=True)
    if args.stdout:
        # Every plain print() from here on lands on stderr (still captured by
        # --log's Tee, if that's active) so real stdout carries only the text
        # written explicitly via sys.__stdout__ -- safe to pipe.
        sys.stdout = sys.stderr
    if args.quiet:
        # real --stdout text goes through sys.__stdout__; a --log file still records everything
        quiet_out = open(os.devnull, "w", encoding="utf-8")
        sys.stdout = Tee(quiet_out, sys.stdout.logfile) if isinstance(sys.stdout, Tee) else quiet_out

    check_tools(
        need_pandoc=bool(pandoc_files or office_files or calibre_files),
        need_calibre=bool(calibre_files),
        need_soffice=bool(libreoffice_files) or any(
            engine_for.get(f.suffix.lower()) == "libreoffice" for f in office_files),
    )
    if pdf_files and args.pages is None:
        check_pdf_tools(tesseract)
    if image_files:
        check_image_tools(tesseract)
    if pdf_files or image_files:
        check_ocr_languages(args.lang, tesseract)

    if other_files:
        print(f"[warn] {len(other_files)} file(s) have no registered handler and will be skipped:",
              file=sys.stderr)
        for f in other_files:
            print(f"       [skipped] {f.name} ({f.suffix or 'no extension'})",
                  file=sys.stderr)

    manifest_entries = {}  # source Path -> (type, pages, word_count, snippet, output_label)
    completed_sources = []  # source Paths whose output is confirmed present
    concat_entries = {}  # source Path -> extracted text, only populated in --concat/--stdout merges

    # --- ebook/comic formats: Calibre first, Pandoc fallback ---
    for f in calibre_files:
        try:
            file_started = time.monotonic()
            out_path = output_for(f, ".txt")
            if should_skip(out_path):
                print(f"[skip] {f.name} already has output")
                text = out_path.read_text(encoding="utf-8", errors="replace")
                method = "existing output"
                label = out_path.name
            else:
                try:
                    text, method = book_extract(f, engine_for.get(f.suffix.lower()))
                except Exception as exc:
                    print(f"[warn] {f.name}: could not extract text; skipped ({exc})",
                          file=sys.stderr)
                    record_failure(f, exc)
                    continue
                label = route_output(f, ".txt", text)
                if not text.strip():
                    print(f"[warn] {f.name}: extracted output is empty; check whether it is image-only",
                          file=sys.stderr)
                print(f"[done, {method}] {f.name} -> {label} ({len(text)} chars)"
                      f" | time {format_duration(time.monotonic() - file_started)}")
            manifest_entries[f] = (f.suffix.lower(), "-", len(text.split()), text[:300].replace("\n", " "), label)
            completed_sources.append(f)
            archive_input(f)
        except Exception as exc:
            record_failure(f, exc)
            continue

    # --- legacy Office/OpenDocument formats: LibreOffice -> plain text ---
    for f in libreoffice_files:
        try:
            file_started = time.monotonic()
            out_path = output_for(f, ".txt")
            if should_skip(out_path):
                print(f"[skip] {f.name} already has output")
                text = out_path.read_text(encoding="utf-8", errors="replace")
                method = "existing output"
                label = out_path.name
            else:
                try:
                    text = libreoffice_extract(f)
                    method = "LibreOffice"
                except Exception as exc:
                    print(f"[warn] {f.name}: could not extract text; skipped ({exc})",
                          file=sys.stderr)
                    record_failure(f, exc)
                    continue
                label = route_output(f, ".txt", text)
                print(f"[done, {method}] {f.name} -> {label} ({len(text)} chars)"
                      f" | time {format_duration(time.monotonic() - file_started)}")
            manifest_entries[f] = (f.suffix.lower(), "-", len(text.split()), text[:300].replace("\n", " "), label)
            completed_sources.append(f)
            archive_input(f)
        except Exception as exc:
            record_failure(f, exc)
            continue

    # --- Office formats (.docx/.pptx): Pandoc by default, LibreOffice via --engine ---
    for f in office_files:
        try:
            file_started = time.monotonic()

            if engine_for.get(f.suffix.lower()) == "libreoffice":
                out_path = output_for(f, ".txt")
                if should_skip(out_path):
                    print(f"[skip] {f.name} already has output")
                    text = out_path.read_text(encoding="utf-8", errors="replace")
                    label = out_path.name
                else:
                    try:
                        text = libreoffice_extract(f)
                    except Exception as exc:
                        print(f"[warn] {f.name}: could not extract text; skipped ({exc})",
                              file=sys.stderr)
                        record_failure(f, exc)
                        continue
                    label = route_output(f, ".txt", text)
                    print(f"[done, LibreOffice] {f.name} -> {label} ({len(text)} chars)"
                          f" | time {format_duration(time.monotonic() - file_started)}")
                manifest_entries[f] = (f.suffix.lower(), "-", len(text.split()), text[:300].replace("\n", " "), label)
                completed_sources.append(f)
                archive_input(f)
                continue

            out_path = output_for(f, ".md")
            if should_skip(out_path):
                print(f"[skip] {f.name} already has output")
                text = out_path.read_text(encoding="utf-8", errors="replace")
                image_count = 0
                label = out_path.name
            else:
                report_path = None
                if args.ocr_report is not None:
                    report_path = (
                        args.meta_dir / f"{f.stem}_images_ocr.md"
                        if args.ocr_report == "" else Path(args.ocr_report)
                    )
                print(f"[convert] {f.name}")
                if args.concat or args.stdout:
                    # Pandoc needs a real file to convert into; use a throwaway
                    # scratch dir and just keep the resulting text.
                    with tempfile.TemporaryDirectory(prefix="batchocr-office-") as td:
                        scratch_md, image_count = process_office(
                            f, Path(td) / f"{f.stem}.md", args.pandoc_to, False,
                            not args.no_office_ocr, args.lang, report_path, tesseract, md_mode, args.pptx_text_ratio,
                        )
                        text = scratch_md.read_text(encoding="utf-8", errors="replace")
                    label = route_output(f, ".md", text)
                else:
                    out_path, image_count = process_office(
                        f, out_path, args.pandoc_to, args.save_images,
                        not args.no_office_ocr, args.lang, report_path, tesseract, md_mode, args.pptx_text_ratio,
                    )
                    text = out_path.read_text(encoding="utf-8", errors="replace")
                    label = out_path.name
                print(f"[done, Office] {f.name} -> {label}"
                      f" ({len(text)} chars, {image_count} images OCR'd)"
                      f" | time {format_duration(time.monotonic() - file_started)}")
            manifest_entries[f] = (f.suffix.lower(), "-", len(text.split()), text[:300].replace("\n", " "), label)
            completed_sources.append(f)
            archive_input(f)
        except Exception as exc:
            record_failure(f, exc)
            continue

    # --- fast, non-OCR formats first ---
    for f in direct_files + pandoc_files:
        try:
            file_started = time.monotonic()
            if md_mode and f.suffix.lower() == ".txt":
                # plain text to Markdown: structure guessed from how it is typed (batchocr_txt)
                out_path = output_for(f, ".md")
                if should_skip(out_path):
                    print(f"[skip] {f.name} already has output")
                    text = out_path.read_text(encoding="utf-8", errors="replace")
                    label = out_path.name
                else:
                    import batchocr_txt
                    source_text = remove_soft_hyphens(read_source(f))
                    result = batchocr_txt.convert(source_text, args.txt_structure)
                    text = result.markdown + ("" if args.no_provenance else f"\n{PROVENANCE_COMMENT}\n")
                    for reason in result.reasons:
                        print(f"[md] {f.name}: {reason}")
                    if result.garbled and not result.reasons:
                        print(f"[md] {f.name}: kept as paragraphs")
                    if args.stats:
                        print(f"[stats] {f.name}: {markdown_stats(text)}")
                    label = route_output(f, ".md", text)
                    print(f"[done, txt->md] {f.name} -> {label} ({len(text)} chars)"
                          f" | time {format_duration(time.monotonic() - file_started)}")
                manifest_entries[f] = (f.suffix.lower(), "-", len(text.split()), text[:300].replace("\n", " "), label)
                completed_sources.append(f)
                archive_input(f)
                continue
            out_path = output_for(f, ".txt")
            if should_skip(out_path):
                print(f"[skip] {f.name} already has output")
                text = out_path.read_text(encoding="utf-8", errors="replace")
                label = out_path.name
            else:
                text = read_source(f) if f.suffix.lower() in DIRECT_EXT else pandoc_extract(f)
                label = route_output(f, ".txt", text)
                print(f"[done] {f.name} -> {label} ({len(text)} chars)"
                      f" | time {format_duration(time.monotonic() - file_started)}")
            manifest_entries[f] = (f.suffix.lower(), "-", len(text.split()), text[:300].replace("\n", " "), label)
            completed_sources.append(f)
            archive_input(f)
        except Exception as exc:
            record_failure(f, exc)
            continue

    # --- standalone images: direct Tesseract OCR, no rasterisation needed ---
    for f in image_files:
        try:
            file_started = time.monotonic()
            out_path = output_for(f, ".txt")
            if should_skip(out_path):
                print(f"[skip] {f.name} already has output")
                text = out_path.read_text(encoding="utf-8", errors="replace")
                label = out_path.name
            else:
                text = ocr_image(f, args.lang, tesseract)
                label = route_output(f, ".txt", text)
                print(f"[done, OCR] {f.name} -> {label} ({len(text)} chars)"
                      f" | time {format_duration(time.monotonic() - file_started)}")
            manifest_entries[f] = (f.suffix.lower(), "-", len(text.split()), text[:300].replace("\n", " "), label)
            completed_sources.append(f)
            archive_input(f)
        except Exception as exc:
            record_failure(f, exc)
            continue

    # --- PDFs ---
    pdf_ext = ".md" if md_mode else ".txt"
    if md_mode and pdf_files:
        require_markdown_deps()
    pending_pdfs = []
    for pdf in pdf_files:
        out_path = output_for(pdf, pdf_ext)
        if should_skip(out_path):
            print(f"[skip] {pdf.name} already has output (use --force to redo)")
            completed_sources.append(pdf)
            archive_input(pdf)
            continue
        pending_pdfs.append(pdf)

    exported_images = set()

    def finish_pdf(pdf, page_numbers, texts, tsv, started, kind, native_pdf=None):
        """Assemble one PDF's output from its page results and send it where it belongs.
        texts: {page: text} for native pages (plain text) -- tsv: {page: Tesseract TSV} for OCR pages."""
        count = len(page_numbers)
        if md_mode:
            text, st = pages_to_markdown(
                pdf, count, tsv, None, page_numbers=page_numbers,
                page_markers=not args.no_page_markers, page_breaks=args.page_breaks,
                verbose=args.verbose, native_pdf=native_pdf, strip_edges=not args.keep_headers,
                provenance=not args.no_provenance,
            )
            if args.export_images or args.extract_images is not None:
                if args.concat or args.stdout:
                    print("[warn] image export needs a real output file; ignored with --concat/--stdout",
                          file=sys.stderr)
                else:
                    md_path = output_for(pdf, ".md")
                    assets = args.extract_images or pdf_assets_dir(md_path).resolve()
                    text = export_pdf_images(pdf, md_path, text, page_numbers, assets, exported_images)
            if st["simplified"]:
                print(f"[md] {pdf.name}: {st['simplified']} page(s) rendered without table/math "
                      "detection to keep all their text")
            if args.stats:
                print(f"[stats] {pdf.name}: {markdown_stats(text)}")
        else:
            text = assemble_pages(pdf, {**texts, **tsv},
                                  page_markers=bool(tsv) or not args.no_page_markers)
        label = route_output(pdf, pdf_ext, text)
        manifest_entries[pdf] = (".pdf", count, len(text.split()), text[:300].replace("\n", " "), label)
        print(f"[done, {kind}] {pdf.name} -> {label} ({len(text)} chars, {count} pages)"
              f" | time {format_duration(time.monotonic() - started)}")
        completed_sources.append(pdf)
        archive_input(pdf)

    tasks = []
    native_kept = {}  # pdf -> {page: native text} for pages that skip OCR
    native_src = {}   # pdf -> PDF whose text layer supplies those pages (differs under --ocr ocrmypdf)
    run_tmp_root = Path(tempfile.mkdtemp(prefix="batchocr-run-"))
    for pdf in pending_pdfs:
        try:
            page_numbers = pdf_selections.get(pdf)
            if page_numbers is None:
                page_numbers = range(1, pdf_page_count(pdf) + 1)
            if not page_numbers:
                print(f"[warn] {pdf.name}: pdfinfo reported 0 pages (encrypted or damaged?), skipping",
                      file=sys.stderr)
                record_failure(pdf, "pdfinfo reported zero pages")
                continue
            if args.preview_only:
                page_numbers = page_numbers[:3]

            file_started = time.monotonic()
            keep, src = {}, pdf
            if args.ocr == "ocrmypdf":
                try:
                    src = run_ocrmypdf(pdf, args.lang, run_tmp_root,
                                       tesseract if args.tesseract_path is not None else None,
                                       page_numbers if args.pages is not None else None)
                except RuntimeError as exc:
                    print(f"[warn] {pdf.name}: {exc}; skipped", file=sys.stderr)
                    record_failure(pdf, exc)
                    continue
                native = native_pages(src)
                keep = {pn: native[pn - 1] for pn in page_numbers if pn <= len(native)}
                print(f"[hybrid] {pdf.name}: OCRmyPDF text layer for {len(page_numbers)} pages")
            elif args.ocr == "off":
                native = native_pages(pdf, layout=args.layout)
                keep = {pn: native[pn - 1] if pn <= len(native) else "" for pn in page_numbers}
                empty = [pn for pn, t in keep.items() if page_quality(t) < args.quality_threshold]
                print(f"[hybrid] {pdf.name}: --ocr off, native text for {len(page_numbers)} pages"
                      + (f" ({len(empty)} without a usable text layer: {format_page_list(empty)})" if empty else ""))
            elif not (args.full_ocr or args.ocr == "tesseract"):
                keep, note = plan_native_pages(
                    pdf, native_pages(pdf, layout=args.layout), args.quality_threshold,
                    args.lang, run_tmp_root, crosscheck=not args.no_ocr_check, tesseract=tesseract,
                    page_numbers=page_numbers, check_confidence=args.ocr_check_confidence,
                    check_share=args.ocr_check_share,
                )
                print(f"[hybrid] {pdf.name}: {note}")
            ocr_pages = [p for p in page_numbers if p not in keep]

            if not ocr_pages:
                finish_pdf(pdf, page_numbers, keep, {}, file_started,
                           "OCRmyPDF" if args.ocr == "ocrmypdf" else "native", native_pdf=src)
            else:
                native_kept[pdf] = keep
                native_src[pdf] = src
                for p in ocr_pages:
                    tasks.append((pdf, p, page_numbers))
        except Exception as exc:
            record_failure(pdf, exc)
            continue

    if tasks:
        n_files = len({t[0] for t in tasks})
        print(f"[info] OCR queue: {len(tasks)} pages across {n_files} file(s), "
              f"{args.jobs or 'auto'} workers, {args.dpi} dpi, lang={args.lang}")

        pending_counts = {}
        pdf_pages = {}
        for pdf, p, page_numbers in tasks:
            pending_counts[pdf] = pending_counts.get(pdf, 0) + 1
            pdf_pages[pdf] = page_numbers
        page_results = {pdf: {} for pdf in pending_counts}

        total = len(tasks)
        done = 0
        batch_started = time.monotonic()
        last_progress_done = 0
        last_progress_time = batch_started
        file_started = {pdf: batch_started for pdf in pending_counts}
        ex = cf.ProcessPoolExecutor(max_workers=args.jobs)
        future_map = {
            ex.submit(ocr_one_page, pdf, p, args.dpi, args.lang, run_tmp_root, md_mode, tesseract): (pdf, p)
            for pdf, p, _ in tasks
        }
        try:
            for fut in cf.as_completed(future_map):
                pdf, p = future_map[fut]
                try:
                    text = fut.result()
                except Exception as e:
                    text = f"[OCR ERROR on page {p}: {e}]"
                    record_failure(pdf, f"page {p}: {e}")
                page_results[pdf][p] = text
                pending_counts[pdf] -= 1
                done += 1
                if (done % 20 == 0 or done == total) and not args.no_progress:
                    progress_batch_size = done - last_progress_done
                    progress_batch_time = time.monotonic() - last_progress_time
                    print(
                        f"[progress] {done}/{total} pages OCR'd"
                        f" | elapsed {format_duration(time.monotonic() - run_started)}"
                        f" | last {progress_batch_size} pages in {format_duration(progress_batch_time)}"
                    )
                    last_progress_done = done
                    last_progress_time = time.monotonic()

                if pending_counts[pdf] == 0:
                    try:
                        finish_pdf(pdf, pdf_pages[pdf], native_kept[pdf], page_results.pop(pdf),
                                   file_started[pdf], "OCR", native_pdf=native_src[pdf])
                    except Exception as exc:
                        record_failure(pdf, exc)
        except KeyboardInterrupt:
            print(
                f"\n[interrupt] stopping after {done}/{total} pages;"
                f" elapsed {format_duration(time.monotonic() - run_started)}",
                file=sys.stderr,
            )
            stop_executor(ex, future_map)
            shutil.rmtree(run_tmp_root, ignore_errors=True)
            # Everything finished before the interrupt already has its output
            # recorded -- make sure the merge/manifest reflect that too instead
            # of being silently skipped by the early exit below.
            line_ranges = write_merged_output(concat_target, args.stdout and not single_file, concat_entries, all_files)
            manifest_rows = assemble_manifest_rows(all_files, manifest_entries, line_ranges, concat_target)
            write_manifest_file(args.meta_dir, manifest_rows, args.manifest, to_stderr=args.stdout)
            raise SystemExit(130)
        else:
            ex.shutdown(wait=True)

    # Sweeps any page temp-dirs a forcibly-terminated worker didn't get to clean up itself.
    shutil.rmtree(run_tmp_root, ignore_errors=True)
    line_ranges = write_merged_output(concat_target, args.stdout and not single_file, concat_entries, all_files)
    manifest_rows = assemble_manifest_rows(all_files, manifest_entries, line_ranges, concat_target)
    write_manifest_file(args.meta_dir, manifest_rows, args.manifest, to_stderr=args.stdout)
    if failed_files:
        report_failures()
        sys.exit(1)


if __name__ == "__main__":
    main()
