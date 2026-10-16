"""Office files from odd generators: lock files are skipped, byte-order marks and absolute relationship targets are mended."""
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import batchocr as B

BOM = b"\xef\xbb\xbf"


class OfficeTests(unittest.TestCase):
    def test_lock_file_name(self):
        self.assertTrue(B.is_office_lock_file(Path("report/~$Lab 3.docx")))
        self.assertFalse(B.is_office_lock_file(Path("report/Lab 3.docx")))

    def test_repair_removes_bom_and_makes_targets_relative(self):
        with tempfile.TemporaryDirectory() as td:
            src, dst = Path(td) / "a.pptx", Path(td) / "b.pptx"
            with zipfile.ZipFile(src, "w") as z:
                z.writestr("_rels/.rels", BOM + b'<Relationships><Relationship Target="/ppt/presentation.xml" Id="r1"/></Relationships>')
                z.writestr("ppt/_rels/presentation.xml.rels", BOM + b'<Relationships><Relationship Target="/ppt/slides/slide1.xml" Id="r2"/>'
                           b'<Relationship Target="https://example.org/x" TargetMode="External" Id="r3"/></Relationships>')
                z.writestr("ppt/presentation.xml", b"<p:presentation/>")
            self.assertEqual(B.repair_office_zip(src, dst), 2)
            with zipfile.ZipFile(dst) as z:
                self.assertEqual(z.read("_rels/.rels"), b'<Relationships><Relationship Target="ppt/presentation.xml" Id="r1"/></Relationships>')
                rels = z.read("ppt/_rels/presentation.xml.rels")
                self.assertIn(b'Target="slides/slide1.xml"', rels)
                self.assertIn(b'Target="https://example.org/x"', rels)
                self.assertFalse(rels.startswith(BOM))
                self.assertEqual(z.read("ppt/presentation.xml"), b"<p:presentation/>")


if __name__ == "__main__":
    unittest.main()
