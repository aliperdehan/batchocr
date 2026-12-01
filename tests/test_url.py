"""HTTP input tests with synthetic responses and a loopback-only server."""
import http.server
import io
import os
import sys
import threading
from contextlib import redirect_stdout
from unittest.mock import patch

import test_cli

import batchocr


class UrlTests(test_cli.CliFixture):
    def test_url_rejection(self):
        result = self.cli("http://user:secret@127.0.0.1:9/notes.txt")
        self.assertEqual(result.returncode, 1)
        self.assertIn("credentials", result.stderr)
        self.assertNotIn("secret", result.stderr)
        result = self.cli("file:///notes.txt")
        self.assertEqual(result.returncode, 1)
        self.assertIn("only HTTP and HTTPS", result.stderr)
        for option, value in (("--max-download-mb", "0"), ("--download-timeout", "nan")):
            result = self.cli("http://127.0.0.1:9/notes", option, value)
            self.assertEqual(result.returncode, 2)
            self.assertIn("positive", result.stderr)

    def test_url_bounded_copy(self):
        class Response(io.BytesIO):
            headers = {}

        target = self.work / "body"
        with patch("urllib.request.OpenerDirector.open", return_value=Response(b"abc")) as request:
            batchocr.download_url("https://example.test/notes", target, 3, 1)
            request.assert_called_once_with("https://example.test/notes", timeout=1)
        self.assertEqual(target.read_bytes(), b"abc")
        with patch("urllib.request.OpenerDirector.open", return_value=Response(b"abcd")):
            with self.assertRaisesRegex(ValueError, "download exceeds"):
                batchocr.download_url("https://example.test/notes", target, 3, 1)
        redirect = batchocr.HttpOnlyRedirect()
        for destination in ("ftp://example.test/payload", "https://user@other.test/notes"):
            with self.assertRaises(ValueError):
                redirect.redirect_request(None, None, 302, "", {}, destination)

    def test_url_routes_downloads_and_cleans_up(self):
        class Response(io.BytesIO):
            headers = {"Content-Type": "application/pdf"}

        url = "https://example.test/notes%20from%20web.zip"
        target_dir = self.work / "output"
        scratch = self.work / "downloads"
        scratch.mkdir()
        args = ["batchocr", url, "-o", str(target_dir)]
        with (patch.object(sys, "argv", args),
              patch("tempfile.tempdir", str(scratch)),
              patch("urllib.request.OpenerDirector.open", return_value=Response(b"Remote text.")),
              redirect_stdout(io.StringIO())):
            batchocr.main()
        self.assertEqual((target_dir / "notes from web.txt").read_text(encoding="utf-8"),
                         "Remote text.")
        self.assertEqual(list(scratch.iterdir()), [])

    def test_url_loopback(self):
        if test_cli.PDF_TOOLS:
            with test_cli.pymupdf.open() as document:
                document.new_page().insert_text((60, 60), "Text in a downloaded PDF.")
                pdf = document.tobytes()
        else:
            pdf = None

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path in ("/redirect", "/refused"):
                    self.send_response(302)
                    location = "/notes%20here.bin" if self.path == "/redirect" else "ftp://127.0.0.1/file"
                    self.send_header("Location", location)
                    self.end_headers()
                    return
                bodies = {"/notes%20here.bin": b"Downloaded text.\n",
                          "/large": b"A" * (1024 * 1024 + 1), "/": b"Home.\n"}
                if pdf is not None:
                    bodies["/document.txt"] = pdf
                if self.path not in bodies:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.end_headers()
                try:
                    self.wfile.write(bodies[self.path])
                except (BrokenPipeError, ConnectionResetError):
                    pass  # the client may close once the size limit is exceeded

        try:
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        except OSError as exc:
            self.skipTest(f"cannot bind a loopback HTTP server: {exc}")
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"
        scratch = self.work / "downloads"
        scratch.mkdir()
        env = {**os.environ, "TMPDIR": str(scratch), "TEMP": str(scratch),
               "TMP": str(scratch), "no_proxy": "127.0.0.1"}
        result = self.cli(base + "/notes%20here.bin", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.work / "notes here.txt").read_text(encoding="utf-8"),
                         "Downloaded text.\n")
        result = self.cli(base + "/redirect", base + "/", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.work / "redirect.txt").read_text(encoding="utf-8"),
                         "Downloaded text.\n")
        self.assertTrue((self.work / "download.txt").is_file())
        if pdf is not None:
            result = self.cli(base + "/document.txt", "--ocr", "off", "-t", "md", env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Text in a downloaded PDF.",
                          (self.work / "document.md").read_text(encoding="utf-8"))
        result = self.cli(base + "/missing", base + "/", "--stdout", env=env)
        self.assertEqual(result.returncode, 1)
        self.assertIn("404", result.stderr)
        self.assertIn("Home.", result.stdout)
        result = self.cli(base + "/large", "--max-download-mb", "1", env=env)
        self.assertEqual(result.returncode, 1)
        self.assertIn("download exceeds", result.stderr)
        result = self.cli(base + "/refused", env=env)
        self.assertEqual(result.returncode, 1)
        self.assertIn("only HTTP and HTTPS", result.stderr)
        self.assertEqual(list(scratch.iterdir()), [])
