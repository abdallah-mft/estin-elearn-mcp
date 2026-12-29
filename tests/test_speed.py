"""Connections are reused, lists are remembered briefly, and only the pages asked for are read."""

import gzip
import threading
import unittest
from functools import partial
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pypdf import PageObject, PdfWriter

from estin_elearn import client, content, transport


class Site(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.seen.append(self.client_address)
        if self.path == "/moved":
            self.send_response(302)
            self.send_header("Location", "https://evil.test/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        answer = gzip.compress(b"got " + body)
        self.send_response(200)
        self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)
        # Drop the connection without announcing it, as servers do with idle ones.
        self.close_connection = self.path == "/drop"

    def log_message(self, *_):
        pass


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        self.server.seen = []
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        port = self.server.server_address[1]
        for patcher in (patch.object(transport, "HTTPSConnection", lambda host, timeout, context: HTTPConnection("127.0.0.1", port, timeout=5)),
                        patch.object(transport, "_idle", []), patch.object(transport, "getproxies", dict)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(lambda: [c.close() for c in transport._idle])

    def test_connection_is_reused(self):
        self.assertEqual([transport.post("/", b"a"), transport.post("/", b"b")], [b"got a", b"got b"])
        self.assertEqual(len(set(self.server.seen)), 1)

    def test_dropped_connection_is_replaced(self):
        for text in (b"a", b"b", b"c"):
            self.assertEqual(transport.post("/drop", text), b"got " + text)
        self.assertEqual(len(set(self.server.seen)), 3)

    def test_redirect_is_refused(self):
        with self.assertRaises(HTTPException):
            transport.post("/moved", b"token")
        self.assertEqual(transport._idle, [])

    def test_threads_never_share_a_connection(self):
        results = []
        threads = [threading.Thread(target=lambda n=n: results.append((n, transport.post("/", b"%d" % n)))) for n in range(20)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(results), [(n, b"got %d" % n) for n in range(20)])


class RememberTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(client, "_remembered", {})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_lists_are_remembered_per_account_and_expire(self):
        with patch.object(transport, "post", return_value=b"[]") as post, patch.object(client.time, "monotonic", return_value=0.0) as clock:
            ask = partial(client._post, "core_course_get_contents")
            ask({"courseid": 1}, token="a")
            ask({"courseid": 1}, token="a")
            self.assertEqual(post.call_count, 1)
            ask({"courseid": 2}, token="a")
            ask({"courseid": 1}, token="b")
            self.assertEqual(post.call_count, 3)
            clock.return_value = 61.0
            ask({"courseid": 1}, token="a")
            self.assertEqual(post.call_count, 4)
            self.assertEqual(len(client._remembered), 1)

    def test_live_answers_and_errors_are_not_remembered(self):
        with patch.object(transport, "post", return_value=b"{}") as post:
            for function in ("mod_assign_get_submission_status", "gradereport_overview_get_course_grades"):
                client._post(function, token="a")
                client._post(function, token="a")
            self.assertEqual(post.call_count, 4)
            post.return_value = b'{"exception": "x"}'
            for _ in range(2):
                with self.assertRaises(client.ElearnError):
                    client._post("core_course_get_contents", token="a")
            self.assertEqual(post.call_count, 6)


class PdfTests(unittest.TestCase):
    def test_only_the_needed_pages_are_extracted(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "book.pdf"
            writer = PdfWriter()
            for _ in range(50):
                writer.add_blank_page(100, 100)
            writer.write(path)
            with patch.object(PageObject, "extract_text", return_value="x" * 15000) as extract:
                result = content.excerpt(path, 10)
                self.assertEqual((result["pages"], result["next_page"]), (50, 12))
                self.assertLessEqual(extract.call_count, 3)
            result = content.excerpt(path, 1)
            self.assertIn("scanned", result["text"])
            self.assertIsNone(result["next_page"])


if __name__ == "__main__":
    unittest.main()
