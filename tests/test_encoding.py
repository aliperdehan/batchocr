"""Non-ASCII text must survive on systems whose default encoding is not UTF-8."""
import ast
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import batchocr as B

TEXT = "Концентрация, ерітінді, Café"


class EncodingTests(unittest.TestCase):
    def test_every_text_call_names_its_encoding(self):
        """Reads the source, so the mistake is caught on a UTF-8 system too."""
        tree = ast.parse((ROOT / "batchocr.py").read_text(encoding="utf-8"))
        bad = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            keywords = {k.arg for k in node.keywords}
            name = getattr(node.func, "attr", getattr(node.func, "id", ""))
            as_text = any(k.arg == "text" and getattr(k.value, "value", None) is True for k in node.keywords)
            needs = as_text or name in ("read_text", "write_text")
            if needs and "encoding" not in keywords:
                bad.append(node.lineno)
        self.assertEqual(bad, [])

    def test_program_output_is_read_as_utf8(self):
        code = "import sys; sys.stdout.buffer.write(bytes.fromhex(sys.argv[1]))"
        result = B.run_text([sys.executable, "-c", code, TEXT.encode("utf-8").hex()])
        self.assertEqual(result.stdout, TEXT)

    def test_libreoffice_is_asked_for_utf8(self):
        def fake(command, **kwargs):
            self.assertIn("txt:Text (encoded):UTF8", command)
            out = Path(command[command.index("--outdir") + 1])
            (out / "a.txt").write_bytes(TEXT.encode("utf-8-sig"))
            return subprocess.CompletedProcess(command, 0, "", "")

        with mock.patch.object(B, "find_tool", return_value="soffice"), mock.patch.object(B, "run_text", fake):
            self.assertEqual(B.libreoffice_extract(Path("a.doc")), TEXT)

    def test_source_files_are_read_as_utf8(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "a.txt"
            path.write_bytes(TEXT.encode("utf-8"))
            self.assertEqual(B.read_source(path), TEXT)

    def test_standard_streams_are_utf8(self):
        """PYTHONIOENCODING gives any system the narrow streams of a redirected Windows console."""
        with tempfile.TemporaryDirectory() as td:
            result = subprocess.run(
                [sys.executable, str(ROOT / "batchocr.py"), "-", "--log", str(Path(td) / "a.log")],
                input=TEXT.encode("utf-8"), capture_output=True, cwd=td,
                env=dict(os.environ, PYTHONIOENCODING="ascii"),
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.decode("utf-8"), TEXT)


if __name__ == "__main__":
    unittest.main()
