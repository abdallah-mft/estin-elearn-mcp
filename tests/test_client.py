import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from estin_elearn.client import ElearnClient, ElearnError, course_id, is_login_page, safe_filename, site_url


class FakeResponse:
    ok = True
    status = 200
    url = "https://elearn.estin.dz/pluginfile.php/14907/mod_resource/content/5/Chapter%201.pdf"

    def __init__(self, data):
        self.data = data

    def body(self):
        return self.data


class FakeRequest:
    def __init__(self, response):
        self.response = response

    def get(self, url, timeout):
        return self.response


class FakeContext:
    def __init__(self, response):
        self.request = FakeRequest(response)


class ClientValidationTests(unittest.TestCase):
    def test_ids(self):
        self.assertEqual(course_id("480"), 480)
        for bad in ("x", 0, -1, None):
            with self.subTest(bad=bad), self.assertRaises(ElearnError):
                course_id(bad)

    def test_origin_is_pinned(self):
        self.assertEqual(site_url("/course/view.php?id=480"), "https://elearn.estin.dz/course/view.php?id=480")
        for bad in ("http://elearn.estin.dz/", "https://evil.test/", "//evil.test/"):
            with self.subTest(bad=bad), self.assertRaises(ElearnError):
                site_url(bad)

    def test_login_detection(self):
        self.assertTrue(is_login_page("https://elearn.estin.dz/login/index.php"))
        self.assertFalse(is_login_page("https://elearn.estin.dz/my/courses.php"))

    def test_sanitize_filename(self):
        self.assertEqual(safe_filename('../a:chapter?.pdf'), "_a_chapter_.pdf")
        self.assertNotIn("/", safe_filename(Path("x.pdf").name))

    def test_download_pdf_and_no_overwrite(self):
        client = ElearnClient(FakeContext(FakeResponse(b"%PDF-1.7\nexample")))
        with TemporaryDirectory() as root:
            path = client.download_pdf(15, Path(root))
            self.assertEqual(path.name, "Chapter 1.pdf")
            self.assertEqual(path.read_bytes(), b"%PDF-1.7\nexample")
            with self.assertRaises(ElearnError):
                client.download_pdf(15, Path(root))

    def test_reject_non_pdf_and_external_redirect(self):
        with TemporaryDirectory() as root:
            client = ElearnClient(FakeContext(FakeResponse(b"<html>login</html>")))
            with self.assertRaises(ElearnError):
                client.download_pdf(15, Path(root))
            response = FakeResponse(b"%PDF-1.7\nexample")
            response.url = "https://evil.test/file.pdf"
            with self.assertRaises(ElearnError):
                ElearnClient(FakeContext(response)).download_pdf(15, Path(root))


if __name__ == "__main__":
    unittest.main()
