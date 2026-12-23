"""Command-line regressions using fixtures generated in scratch space."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

try:
    import pymupdf
except ImportError:
    pymupdf = None

PDF_TOOLS = pymupdf and all(shutil.which(tool) for tool in
                            ("pdfinfo", "pdftoppm", "pdftotext", "tesseract"))


def add_figure(page):
    pixels = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 12, 12), False)
    pixels.clear_with(128)
    page.insert_image(pymupdf.Rect(60, 90, 180, 210), pixmap=pixels)


class CliFixture(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.work = Path(scratch.name)

    def cli(self, *args, **kwargs):
        return self.cli_bytes(*args, text=True, encoding="utf-8", **kwargs)

    def cli_bytes(self, *args, **kwargs):
        return subprocess.run(
            [sys.executable, str(ROOT / "batchocr.py"), *map(str, args)],
            cwd=self.work, capture_output=True, **kwargs,
        )


class CliTests(CliFixture):
    @unittest.skipUnless(shutil.which("pandoc"), "needs Pandoc")
    def test_failed_office_files_do_not_stop_batch(self):
        bad_one = self.work / "bad-one.pptx"
        bad_two = self.work / "bad-two.docx"
        good = self.work / "good.md"
        for source in (bad_one, bad_two):
            source.write_text("invalid Office archive", encoding="utf-8")
        good.write_text("Synthetic document content.\n", encoding="utf-8")
        out = self.work / "out"
        result = self.cli(bad_one, bad_two, good, "-o", out, "--no-office-ocr")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((out / "good.txt").read_text(), "Synthetic document content.\n")
        self.assertIn("2 file(s) failed", result.stderr)
        self.assertIn("bad-one.pptx: Pandoc failed", result.stderr)
        self.assertIn("bad-two.docx: Pandoc failed", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    @unittest.skipIf(os.name == "nt", "needs a POSIX executable script")
    def test_tesseract_path(self):
        custom = self.work / "custom tess"
        custom.write_text(
            '#!/bin/sh\n'
            'if [ "$1" = "--list-langs" ]; then\n'
            '  printf "Available languages\\nfixturelang\\n"\n'
            'else\n'
            '  printf "Text from the selected executable.\\n"\n'
            'fi\n',
            encoding="utf-8",
        )
        if shutil.which("shellcheck"):
            subprocess.run(["shellcheck", str(custom)], check=True)
        custom.chmod(0o700)
        image = self.work / "scan.png"
        image.touch()
        result = self.cli(image, "--stdout", "--lang", "fixturelang",
                          "--tesseract-path", custom.name)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Text from the selected executable.\n")
        for executable in ("missing", "scan.png"):
            with self.subTest(executable=executable):
                result = self.cli(image, "--tesseract-path", executable)
                self.assertEqual(result.returncode, 2)
                self.assertIn(executable, result.stderr)
                self.assertIn("executable", result.stderr)

    @unittest.skipUnless(PDF_TOOLS, "needs PyMuPDF, Poppler and Tesseract")
    def test_extract_images(self):
        pdf = self.work / "figure.pdf"
        with pymupdf.open() as document:
            add_figure(document.new_page())
            document.save(pdf)
        output = self.work / "out" / "renamed.md"
        custom = self.work / "custom assets"
        args = (pdf, "--to", "md", "--ocr", "off", "-o", output)
        result = self.cli(*args, "--extract-images", custom.name)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((custom / "img_001_01.png").is_file())
        self.assertIn("../custom%20assets/img_001_01.png",
                      output.read_text(encoding="utf-8"))
        default = output.with_name("renamed_assets")
        self.assertFalse(default.exists())
        result = self.cli(*args, "--export-images", "--extract-images", custom)
        self.assertEqual(result.returncode, 2)
        self.assertIn("renamed_assets", result.stderr)
        result = self.cli(*args, "--export-images", "--extract-images", default)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((default / "img_001_01.png").is_file())

    @unittest.skipUnless(PDF_TOOLS, "needs PyMuPDF, Poppler and Tesseract")
    def test_pdf_page_selection(self):
        pdf = self.work / "pages.pdf"
        short = self.work / "short.pdf"
        with pymupdf.open() as document:
            for number in range(1, 7):
                page = document.new_page()
                page.insert_text((60, 60), f"Distinct fixture text on page {number}")
                add_figure(page)
                if number == 2:
                    document.save(short)
            document.save(pdf)
        for mode, marker in (("txt", "--- Page {} ---"), ("md", "<!-- Page {} -->")):
            with self.subTest(mode=mode):
                result = self.cli(pdf, "--stdout", "--to", mode, "--ocr", "off",
                                  "--pages", "5-,1,3-4,3")
                self.assertEqual(result.returncode, 0, result.stderr)
                positions = [result.stdout.index(marker.format(p)) for p in (1, 3, 4, 5, 6)]
                self.assertEqual(positions, sorted(positions))
                self.assertNotIn(marker.format(2), result.stdout)
                self.assertNotIn("fixture text on page 2", result.stdout)
        result = self.cli(pdf, "--to", "md", "--ocr", "off", "--pages", "3",
                          "--export-images")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([p.name for p in (self.work / "pages_assets").iterdir()],
                         ["img_003_01.png"])
        self.assertIn("Images from page 3", pdf.with_suffix(".md").read_text(encoding="utf-8"))

        out = self.work / "out"
        result = self.cli(pdf, short, "--pages", "3", "-o", out)
        self.assertEqual(result.returncode, 2)
        self.assertIn("short.pdf", result.stderr)
        self.assertIn("2 pages", result.stderr)
        self.assertFalse(out.exists() and any(out.iterdir()))
        text = self.work / "plain.txt"
        text.write_text("Ordinary text.", encoding="utf-8")
        result = self.cli(pdf, text, "--pages", "1", "-o", out)
        self.assertEqual(result.returncode, 2)
        self.assertIn("plain.txt", result.stderr)
        self.assertFalse(out.exists() and any(out.iterdir()))

    @unittest.skipUnless(PDF_TOOLS, "needs PyMuPDF, Poppler and Tesseract")
    def test_directory_output(self):
        inbox = self.work / "inbox"
        nested = inbox / "nested"
        nested.mkdir(parents=True)
        (nested / "nested.txt").write_text("Nested text.", encoding="utf-8")
        (inbox / "plain.txt").write_text("Top-level text.", encoding="utf-8")
        pdf = inbox / "report.pdf"
        with pymupdf.open() as document:
            document.new_page().insert_text((60, 60), "A separate PDF document.")
            document.save(pdf)
        for mode in ("txt", "md"):
            out = self.work / mode
            args = (inbox, "--to", mode, "--ocr", "off")
            result = self.cli(*args)
            self.assertEqual(result.returncode, 0, result.stderr)
            merged = inbox.with_suffix("." + mode).read_text(encoding="utf-8")
            self.assertIn("Top-level text.", merged)
            self.assertIn("A separate PDF document.", merged)
            self.assertNotIn("Nested text.", merged)
            result = self.cli(*args, "-o", out)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual({p.name for p in out.iterdir()},
                             {f"plain.{mode}", f"report.{mode}"})

            collision = inbox / "report.txt"
            collision.write_text("This output would collide.", encoding="utf-8")
            self.addCleanup(collision.unlink, missing_ok=True)
            prior = (out / f"report.{mode}").read_bytes()
            result = self.cli(*args, "-o", out, "--force")
            self.assertEqual(result.returncode, 2)
            self.assertIn("report.pdf", result.stderr)
            self.assertIn("report.txt", result.stderr)
            self.assertEqual((out / f"report.{mode}").read_bytes(), prior)
            collision.unlink()

    def test_stdin_text(self):
        text = "Café through standard input.\n"
        result = self.cli("-", input=text)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, text)
        self.assertIn("[done]", result.stderr)
        self.assertEqual(list(self.work.iterdir()), [])
        local = self.work / "notes.txt"
        local.write_text(text, encoding="utf-8")
        for args in (("-", local), (local, "-"), ("-", "-o", self.work / "out")):
            result = self.cli(*args, input=text)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn("stdin", result.stderr)

    @unittest.skipUnless(PDF_TOOLS, "needs PyMuPDF, Poppler and Tesseract")
    def test_stdin_pdf_and_override(self):
        with pymupdf.open() as document:
            document.new_page().insert_text((60, 60), "Text in a streamed PDF.")
            pdf = document.tobytes()
        result = self.cli_bytes("-", "--to", "md", "--ocr", "off", input=pdf)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"Text in a streamed PDF.", result.stdout)
        self.assertIn(b"<!-- Page 1 -->", result.stdout)
        self.assertIn(b"[hybrid]", result.stderr)
        result = self.cli("-", "--from", "txt", input="%PDF but this is only text")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "%PDF but this is only text")

    @unittest.skipUnless(shutil.which("pandoc"), "needs Pandoc")
    def test_stdin_office_zip(self):
        for suffix in ("docx", "pptx"):
            with self.subTest(suffix=suffix):
                office = self.work / f"fixture.{suffix}"
                subprocess.run(
                    ["pandoc", "-f", "markdown", "-o", str(office)],
                    input="# A streamed Office fixture\n\nOffice body text.\n", text=True, check=True,
                )
                result = self.cli_bytes("-", "--no-office-ocr", input=office.read_bytes())
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(b"Office body text.", result.stdout)
                self.assertIn(b"[done, Office]", result.stderr)

    @unittest.skipUnless(PDF_TOOLS, "needs PyMuPDF, Poppler and Tesseract")
    def test_figure_caption_in_page_order(self):
        pdf = self.work / "caption.pdf"
        before = "Body paragraph before the illustration."
        after = "Body paragraph after the illustration."
        caption = "Figure 1. Overview of the observation."
        right = "The right column comes after the full left column."
        with pymupdf.open() as document:
            page = document.new_page()
            page.insert_text((60, 60), before, fontsize=12)
            page.insert_text((60, 300), after, fontsize=12)
            page.insert_text((310, 60), right, fontsize=11)
            add_figure(page)
            page.insert_text((60, 230), caption, fontsize=10)
            document.save(pdf)
        result = self.cli(pdf, "--to", "md", "--ocr", "off", "--stdout")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(result.stdout.index(before), result.stdout.index(caption))
        self.assertLess(result.stdout.index(caption), result.stdout.index(after))
        self.assertLess(result.stdout.index(after), result.stdout.index(right))

    @unittest.skipUnless(PDF_TOOLS, "needs PyMuPDF, Poppler and Tesseract")
    def test_wrapped_figure_caption_is_one_paragraph(self):
        pdf = self.work / "wrapped.pdf"
        title = "FIGURE 1. A diagram of the observation"
        continuation = "with the remaining experimental details."
        last_line = "Labels identify each measurement."
        after = "A separate body paragraph after the figure."
        with pymupdf.open() as document:
            page = document.new_page()
            page.insert_text((60, 60), "A body paragraph before the figure.", fontsize=10)
            page.insert_text((60, 320), after, fontsize=10)
            add_figure(page)
            page.insert_text((60, 230), title, fontsize=12)
            page.insert_text((60, 250), continuation, fontsize=12)
            page.insert_text((60, 270), last_line, fontsize=12)
            document.save(pdf)
        result = self.cli(pdf, "--to", "md", "--ocr", "off", "--stdout")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"\n\n{title} {continuation} {last_line}\n\n{after}", result.stdout)

    @unittest.skipUnless(PDF_TOOLS, "needs PyMuPDF, Poppler and Tesseract")
    def test_pdf_markdown_soft_hyphens(self):
        pdf = self.work / "soft.pdf"
        with pymupdf.open() as document:
            page = document.new_page()
            # Embed the built-in font to preserve U+00AD in the PDF's ToUnicode map.
            page.insert_font(fontname="FixtureFont", fontbuffer=pymupdf.Font("helv").buffer)
            page.insert_text((60, 60), "A discre\u00adtionary mark and a well-known term.",
                             fontname="FixtureFont", fontsize=12)
            page.insert_text((60, 120), "An inter\u00ad", fontname="FixtureFont", fontsize=12)
            page.insert_text((60, 140), "national example.", fontname="hebi", fontsize=12)
            document.save(pdf)
        result = self.cli(pdf, "--to", "md", "--ocr", "off", "--stdout")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("\u00ad", result.stdout)
        self.assertIn("A discretionary mark and a well-known term.", result.stdout)
        self.assertIn("An international", result.stdout)
        result = self.cli(pdf, "--ocr", "off", "--stdout")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("discre\u00adtionary", result.stdout)
        self.assertIn("inter\u00ad", result.stdout)

    def test_text_markdown_soft_hyphens(self):
        text = self.work / "soft.txt"
        source = "A discre\u00adtionary mark and an inter\u00ad\nnational example.\n"
        text.write_text(source, encoding="utf-8")
        result = self.cli(text, "--to", "md", "--stdout", "--no-provenance")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "A discretionary mark and an international example.\n")
        result = self.cli(text, "--stdout")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, source)
