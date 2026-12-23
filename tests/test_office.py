"""Office files from odd generators: lock files are skipped, byte-order marks and absolute relationship targets are mended."""
import sys
import ntpath
import tempfile
import unittest
import zipfile
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import batchocr as B

BOM = b"\xef\xbb\xbf"


class OfficeTests(unittest.TestCase):
    def test_pptx_short_slide_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "deck.pptx"
            out = Path(td) / "deck.md"
            ns = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
            with zipfile.ZipFile(src, "w") as z:
                z.writestr("ppt/presentation.xml", '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:sldIdLst><p:sldId r:id="r2"/><p:sldId r:id="r1"/></p:sldIdLst></p:presentation>')
                z.writestr("ppt/_rels/presentation.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Target="slides/slide1.xml"/><Relationship Id="r2" Target="slides/slide2.xml"/></Relationships>')
                z.writestr("ppt/slides/slide2.xml", f'<root {ns}><a:t>First complete slide text</a:t></root>')
                z.writestr("ppt/slides/slide1.xml", f'<root {ns}><a:t>Second missing slide text here</a:t></root>')
                z.writestr("ppt/slides/_rels/slide1.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide1.xml"/></Relationships>')
                z.writestr("ppt/notesSlides/notesSlide1.xml", f'<root {ns}><a:t>Speaker notes</a:t></root>')
            markdown = "## Slide 1\n\nFirst complete slide text\n\n## Slide 2\n"
            with patch.object(B, "office_convert", return_value=(out, Path(td) / "media")):
                out.write_text(markdown)
                B.process_office(src, out, "markdown", False, False, "eng", None, None,
                                 pptx_text_ratio=0.5)
            result = out.read_text()
            self.assertIn("First complete slide text", result)
            self.assertIn("Second missing slide text here", result)
            self.assertIn("Speaker notes", result)
            self.assertLess(result.index("First complete"), result.index("Second missing"))
            self.assertEqual(result.count("First complete"), 1)
            self.assertEqual(B.pptx_fallback(src, markdown, 0), (markdown, False))
            self.assertEqual(B.pptx_fallback(src, result, 0.5), (result, False))

    def test_lock_file_name(self):
        self.assertTrue(B.is_office_lock_file(Path("report/~$Lab 3.docx")))
        self.assertFalse(B.is_office_lock_file(Path("report/Lab 3.docx")))

    def test_repair_uses_zip_separators_on_windows(self):
        """Gives batchocr alone Windows' os.path, under which zip entry names once got backslashes. Patching os.path itself
        reaches tempfile too, which then cannot make its folder on macOS or Linux."""
        with patch.object(B, "os", SimpleNamespace(path=ntpath)):
            self.test_repair_removes_bom_and_makes_targets_relative()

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
