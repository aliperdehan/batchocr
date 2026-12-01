"""Command-line regressions using fixtures generated in scratch space."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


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
