import io
import os
import subprocess
import unittest
from email.message import Message
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from estin_elearn import setup_agents, update
from estin_elearn.client import ElearnError
from estin_library import library

ROOT, SUB, PDF, DOC = "R" * 33, "S" * 33, "P" * 33, "D" * 44


def entry(link, name):
    return (f'<div class="flip-entry" id="entry-x" tabindex="0"><div class="flip-entry-info"><a href="{link}" target="_blank">'
            f'<div class="flip-entry-title">{name}</div></a></div></div>')


PAGES = {
    ROOT: "<title>R&amp;D</title><div class='flip-entries'>" + entry(f"https://drive.google.com/drive/folders/{SUB}?resourcekey=0-abcdef", "Examens")
    + entry(f"https://docs.google.com/document/d/{DOC}/edit", "Notes") + entry("https://docs.google.com/forms/d/e/abc/viewform", "Form")
    + entry(f"https://drive.google.com/file/d/{'H' * 33}/view", ".DS_Store") + "</div>",
    # A folder that contains its own parent must not loop for ever.
    SUB: "<title>Examens</title><div class='flip-entries'>" + entry(f"https://drive.google.com/file/d/{PDF}/view?usp=x", "a: 1.txt")
    + entry(f"https://drive.google.com/drive/folders/{ROOT}", "Loop") + "</div>"}


def response(body, disposition=None):
    headers = Message()
    if disposition:
        headers["Content-Disposition"] = disposition
        headers["Content-Length"] = str(len(body))
    stream = io.BytesIO(body)
    stream.headers = headers
    return stream


def drive(url, timeout=30):
    if "embeddedfolderview" in url:
        assert SUB not in url or "resourcekey=0-abcdef" in url
        return response(next(page for key, page in PAGES.items() if key in url).encode())
    if DOC in url:
        assert url == f"https://docs.google.com/document/d/{DOC}/export?format=docx"
        return response(b"doc", 'attachment; filename="Notes.docx"')
    if PDF in url:
        return response(b"hello", 'attachment; filename="R\u00c3\u00a9seau: 1.txt"')
    return response(b"<html>Quota exceeded</html>")


class LibraryTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("estin_library.library._open", side_effect=drive)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_catalog_is_complete_and_searchable(self):
        self.assertEqual({e["library"] for e in library.search()}, {"ESTIN Bib", "ESTIN Student", "Tresor ESI", "Octolib ESI-SBA"})
        for item in library.search():
            library._parse(item["id"])
        found = library.search("RESEAUX", "1cs")
        self.assertTrue(found)
        self.assertTrue(all(e["year"] == "1CS" and "seaux" in e["name"] for e in found))

    def test_folder_lists_files_and_skips_the_rest(self):
        items = library.folder(ROOT)
        self.assertEqual([(i["type"], i["id"]) for i in items], [("folder", SUB + "~0-abcdef"), ("file", "document:" + DOC)])

    def test_folder_download_keeps_structure_and_resumes(self):
        with TemporaryDirectory() as temp:
            for _ in range(2):
                paths, errors = library.download_folder(ROOT, Path(temp))
                self.assertEqual(errors, [])
                self.assertEqual(sorted(str(p.relative_to(os.path.abspath(temp)).as_posix()) for p in paths),
                                 ["R&D/Examens/R\u00e9seau_ 1.txt", "R&D/Notes.docx"])
            self.assertEqual(len([p for p in Path(temp).rglob("*") if p.is_file()]), 2)
            self.assertIn("hello", library.read(PDF, Path(temp))["text"])

    def test_large_folder_is_refused_before_downloading(self):
        with TemporaryDirectory() as temp, patch.object(library, "MAX_FILES", 1):
            with self.assertRaisesRegex(ElearnError, "more than 1"):
                library.download_folder(ROOT, Path(temp))
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_web_page_instead_of_file_is_an_error(self):
        with TemporaryDirectory() as temp, self.assertRaisesRegex(ElearnError, "too often"):
            library.download_file("X" * 33, Path(temp))

    def test_bad_ids_and_redirects(self):
        for bad in ("", "../secret", "https://evil.test/folders/" + ROOT, ROOT + "&x=1"):
            with self.assertRaises(ElearnError):
                library.folder(bad)
        library._check("https://doc-0.googleusercontent.com/x")
        for bad in ("http://drive.google.com/", "https://google.com.evil.test/", "https://evilgoogle.com/"):
            with self.assertRaisesRegex(ElearnError, "unexpected"):
                library._check(bad)
        with self.assertRaisesRegex(ElearnError, "private"):
            library._check("https://accounts.google.com/signin")


class UpdateTests(unittest.TestCase):
    def test_no_update_when_current_or_newer(self):
        with patch.object(update, "version", return_value="0.10.0"), patch.object(update, "latest", return_value="0.9.0"), \
                patch.object(subprocess, "run") as run:
            self.assertIn("up to date", update.update())
            run.assert_not_called()

    def test_update_installs_the_exact_release_and_reports_failure(self):
        with patch.object(update, "version", return_value="0.9.0"), patch.object(update, "latest", return_value="0.10.0"), \
                patch.object(update, "_editable", return_value=False), patch.object(update, "_check_not_in_use"), \
                patch.object(update, "_installer", return_value=["installer"]), patch.object(subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "", "")
            self.assertIn("0.10.0", update.update())
            self.assertEqual(run.call_args[0][0][1], f"estin-elearn @ {update.REPOSITORY}/releases/download/v0.10.0/estin-elearn.tar.gz")
            update.update("estin-library")
            self.assertTrue(run.call_args[0][0][1].startswith("estin-library @ "))
            self.assertTrue(run.call_args[0][0][1].endswith("/v0.10.0/estin-library.tar.gz"))
            run.return_value = subprocess.CompletedProcess([], 1, "", "boom")
            with self.assertRaisesRegex(ElearnError, "boom"):
                update.update()

    def test_source_copy_is_not_replaced(self):
        with patch.object(update, "version", return_value="0.1.0"), patch.object(update, "latest", return_value="0.2.0"), \
                patch.object(update, "_editable", return_value=True), self.assertRaisesRegex(ElearnError, "git pull"):
            update.update()


class SetupTests(unittest.TestCase):
    def test_library_is_registered_next_to_elearn(self):
        done = subprocess.CompletedProcess([], 0, "", "")
        with patch.object(setup_agents, "server_command", side_effect=lambda name="estin-elearn": f"/bin/{name}-mcp"), \
                patch.object(setup_agents.shutil, "which", return_value="/bin/x"), \
                patch.object(setup_agents.subprocess, "run", return_value=done) as run:
            for name in ("estin-elearn", "estin-library"):
                setup_agents.setup("opencode", name)
                self.assertEqual(run.call_args[0][0][1:], ["mcp", "add", name, "--global", "--", f"/bin/{name}-mcp"])
            self.assertIn('"estin-library"', setup_agents.generic_config("estin-library"))


if __name__ == "__main__":
    unittest.main()
