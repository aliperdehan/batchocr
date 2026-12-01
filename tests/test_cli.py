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


class CliTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.work = Path(scratch.name)

    def cli(self, *args, **kwargs):
        return subprocess.run(
            [sys.executable, str(ROOT / "batchocr.py"), *map(str, args)],
            cwd=self.work, capture_output=True, text=True, **kwargs,
        )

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
