import base64
import hashlib
import json
import subprocess
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from urllib.parse import parse_qs, urlparse

from estin_elearn.client import BASE, ElearnClient, ElearnError, decode_handoff, safe_filename, site_url
from estin_elearn import handoff


class FakeResponse:
    url = BASE + "/webservice/pluginfile.php/99/mod_resource/content/0/test.pdf"

    def __init__(self, contents):
        self.contents = contents

    def read(self, maximum):
        return self.contents[:maximum]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass


class FakeOpener:
    def __init__(self, contents):
        self.contents = contents

    def open(self, request, timeout):
        return FakeResponse(self.contents)


def moodle(function, params=None):
    if function == "core_webservice_get_site_info":
        return {"userid": 12}
    if function == "core_enrol_get_users_courses":
        return [{"id": 480, "fullname": "Cloud Computing"}]
    if function == "core_course_get_contents":
        return [{"name": "Lecture", "modules": [{"id": 23, "name": "Chapter 1", "modname": "resource",
                 "contents": [{"type": "file", "filename": "Chapter 1.pdf",
                               "fileurl": BASE + "/pluginfile.php/99/mod_resource/content/0/test.pdf"}]}]}]
    raise AssertionError(function)


def callback_for(passport, token="abc123"):
    raw = hashlib.md5((BASE + passport).encode()).hexdigest() + ":::" + token
    return "estinelearn://token=" + base64.b64encode(raw.encode()).decode()


class ClientTests(unittest.TestCase):
    def test_linux_default_browser_handler(self):
        with TemporaryDirectory() as root:
            def xdg(args, **kwargs):
                if args[1:3] == ["query", "default"]:
                    return subprocess.CompletedProcess(args, 0, "" if xdg.calls == 0 else "estin-elearn-auth.desktop\n")
                return subprocess.CompletedProcess(args, 0, "")

            xdg.calls = 0

            def run(args, **kwargs):
                result = xdg(args, **kwargs)
                xdg.calls += 1
                return result

            with patch.dict("os.environ", {"XDG_DATA_HOME": root}), patch(
                    "estin_elearn.handoff.shutil.which", return_value="/usr/bin/xdg-mime"), patch(
                    "estin_elearn.handoff.subprocess.run", side_effect=run):
                handoff.register_linux_handler()
                entry = (Path(root) / "applications" / "estin-elearn-auth.desktop").read_text()
                self.assertIn("MimeType=x-scheme-handler/estinelearn;", entry)
                self.assertIn(" -m estin_elearn.handoff %u", entry)

    def test_linux_refuses_existing_handler(self):
        other = subprocess.CompletedProcess(["xdg-mime"], 0, "another.desktop\n")
        with patch("estin_elearn.handoff.shutil.which", return_value="/usr/bin/xdg-mime"), patch(
                "estin_elearn.handoff.subprocess.run", return_value=other), self.assertRaises(ElearnError):
            handoff.register_linux_handler()

    def test_local_default_browser_handoff(self):
        with TemporaryDirectory() as root:
            home = Path(root)
            pending = home / "handoff.json"

            def open_browser(url):
                passport = parse_qs(urlparse(url).query)["passport"][0]
                raw = hashlib.md5((BASE + passport).encode()).hexdigest() + ":::abc123"
                callback_url = "estinelearn://token=" + base64.b64encode(raw.encode()).decode()
                thread = threading.Thread(target=handoff.receive_callback, args=(callback_url,))
                thread.start()
                return True

            with patch.object(handoff, "HOME", home), patch.object(handoff, "PENDING", pending), patch(
                    "estin_elearn.client.HOME", home), patch("estin_elearn.client.TOKEN_FILE", home / "auth.json"), patch(
                    "estin_elearn.handoff.register_windows_handler"), patch("estin_elearn.handoff._post", return_value={"userid": 12}), patch(
                    "estin_elearn.handoff.webbrowser.open", side_effect=open_browser):
                handoff.login_default_browser()
                self.assertEqual(json.loads((home / "auth.json").read_text())["token"], "abc123")
                self.assertFalse(pending.exists())

    def test_rejected_login_preserves_existing_token(self):
        with TemporaryDirectory() as root:
            home = Path(root)
            (home / "auth.json").write_text(json.dumps({"token": "previous"}))

            def open_browser(url):
                passport = parse_qs(urlparse(url).query)["passport"][0]
                raw = hashlib.md5((BASE + passport).encode()).hexdigest() + ":::new123"
                callback_url = "estinelearn://token=" + base64.b64encode(raw.encode()).decode()
                threading.Thread(target=handoff.receive_callback, args=(callback_url,)).start()
                return True

            with patch.object(handoff, "HOME", home), patch.object(handoff, "PENDING", home / "handoff.json"), patch(
                    "estin_elearn.handoff.register_default_handler"), patch(
                    "estin_elearn.handoff._post", side_effect=ElearnError("Moodle rejected the request.")) as post, patch(
                    "estin_elearn.handoff.webbrowser.open", side_effect=open_browser), self.assertRaises(ElearnError):
                handoff.login_default_browser()
            post.assert_called_once_with("core_webservice_get_site_info", token="new123")
            self.assertEqual(json.loads((home / "auth.json").read_text())["token"], "previous")
            self.assertFalse((home / "handoff.json").exists())

    def test_cancelled_login_cleans_pending_handoff(self):
        with TemporaryDirectory() as root:
            home = Path(root)
            with patch.object(handoff, "HOME", home), patch.object(handoff, "PENDING", home / "handoff.json"), patch(
                    "estin_elearn.handoff.register_default_handler"), patch(
                    "estin_elearn.handoff.webbrowser.open", return_value=True), patch(
                    "estin_elearn.handoff.select.select", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                handoff.login_default_browser()
            self.assertFalse((home / "handoff.json").exists())

    def test_manual_login_accepts_pasted_callback(self):
        with TemporaryDirectory() as root:
            home = Path(root)
            prefix, _, payload = callback_for("passportvalue").partition("token=")
            encoded = prefix + "token=" + payload.replace("+", "%2B").replace("/", "%2F").replace("=", "%3D")
            with patch.object(handoff, "HOME", home), patch.object(handoff, "PENDING", home / "handoff.json"), patch.object(
                    handoff, "FALLBACK", home / "callback.json"), patch("estin_elearn.client.HOME", home), patch(
                    "estin_elearn.client.TOKEN_FILE", home / "auth.json"), patch(
                    "estin_elearn.handoff.secrets.token_urlsafe", side_effect=["passportvalue", "noncevalue"]), patch(
                    "estin_elearn.handoff.getpass.getpass", return_value="  <" + encoded + ">  "), patch(
                    "estin_elearn.handoff._post", return_value={"userid": 12}) as post:
                handoff.login_manual()
            post.assert_called_once_with("core_webservice_get_site_info", token="abc123")
            self.assertEqual(json.loads((home / "auth.json").read_text())["token"], "abc123")
            self.assertFalse((home / "handoff.json").exists())
            self.assertFalse((home / "callback.json").exists())

    def test_manual_login_collects_browser_callback(self):
        with TemporaryDirectory() as root:
            home = Path(root)
            fallback = home / "callback.json"

            def launch(passport):
                fallback.write_text(json.dumps({"passport": passport, "url": callback_for(passport, "stored1")}))
                return BASE + "/admin/tool/mobile/launch.php"

            with patch.object(handoff, "HOME", home), patch.object(handoff, "PENDING", home / "handoff.json"), patch.object(
                    handoff, "FALLBACK", fallback), patch("estin_elearn.client.HOME", home), patch(
                    "estin_elearn.client.TOKEN_FILE", home / "auth.json"), patch(
                    "estin_elearn.handoff.launch_url", side_effect=launch), patch(
                    "estin_elearn.handoff.getpass.getpass", return_value=""), patch(
                    "estin_elearn.handoff._post", return_value={"userid": 12}):
                handoff.login_manual()
            self.assertEqual(json.loads((home / "auth.json").read_text())["token"], "stored1")
            self.assertFalse(fallback.exists())

    def test_receive_callback_stores_when_no_cli_is_waiting(self):
        with TemporaryDirectory() as root:
            home = Path(root)
            pending = home / "handoff.json"
            fallback = home / "callback.json"
            pending.write_text(json.dumps({"passport": "bound", "nonce": "n", "port": 1}))
            with patch.object(handoff, "PENDING", pending), patch.object(handoff, "FALLBACK", fallback):
                handoff.receive_callback(callback_for("bound"))
            stored = json.loads(fallback.read_text())
            self.assertEqual(stored["passport"], "bound")
            self.assertEqual(stored["url"], callback_for("bound"))

    def test_receive_callback_ignores_other_schemes(self):
        with TemporaryDirectory() as root:
            home = Path(root)
            pending = home / "handoff.json"
            pending.write_text(json.dumps({"passport": "bound", "nonce": "n", "port": 1}))
            with patch.object(handoff, "PENDING", pending), patch.object(handoff, "FALLBACK", home / "callback.json"):
                handoff.receive_callback("https://example.test/")
            self.assertFalse((home / "callback.json").exists())

    def test_handoff_passport(self):
        passport = "random-value"
        raw = hashlib.md5((BASE + passport).encode()).hexdigest() + ":::abc123"
        url = "estinelearn://token=" + base64.b64encode(raw.encode()).decode()
        self.assertEqual(decode_handoff(url, passport), "abc123")
        self.assertEqual(decode_handoff(url + "/", passport), "abc123")
        with self.assertRaises(ElearnError):
            decode_handoff(url, "another-passport")
        with self.assertRaises(ElearnError):
            decode_handoff(url + "/", "another-passport")

    def test_file_origin_and_path(self):
        self.assertEqual(site_url(BASE + "/pluginfile.php/12/file.pdf?forcedownload=1"),
                         BASE + "/pluginfile.php/12/file.pdf?forcedownload=1")
        for bad in ("https://other.test/pluginfile.php/1", "http://elearn.estin.dz/pluginfile.php/1",
                    BASE + "/pluginfile.php/1?token=secret"):
            with self.subTest(bad=bad), self.assertRaises(ElearnError):
                site_url(bad)

    def test_list_and_download(self):
        with patch("estin_elearn.client._post", side_effect=moodle):
            client = ElearnClient()
            self.assertEqual(client.courses(), [{"id": 480, "name": "Cloud Computing"}])
            self.assertEqual(client.resources(480)[0]["files"], [{"name": "Chapter 1.pdf", "is_pdf": True}])
            with patch("estin_elearn.client._token", return_value="abc123"), patch(
                    "estin_elearn.client.build_opener", return_value=FakeOpener(b"%PDF-1.7\nexample")):
                with TemporaryDirectory() as root:
                    destination = client.download_pdf(23, Path(root))
                    self.assertEqual(destination.name, "Chapter 1.pdf")
                    self.assertTrue(destination.read_bytes().startswith(b"%PDF-"))
                    with self.assertRaises(ElearnError):
                        client.download_pdf(23, Path(root))

    def test_non_pdf_rejected(self):
        with patch("estin_elearn.client._post", side_effect=moodle), patch(
                "estin_elearn.client._token", return_value="abc123"), patch(
                "estin_elearn.client.build_opener", return_value=FakeOpener(b"<html>login</html>")):
            with TemporaryDirectory() as root, self.assertRaises(ElearnError):
                ElearnClient().download_pdf(23, Path(root))

    def test_safe_filename(self):
        self.assertEqual(safe_filename("../chapter?.pdf"), "_chapter_.pdf")


if __name__ == "__main__":
    unittest.main()
