import time
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from estin_elearn import content
from estin_elearn.client import BASE, ElearnClient, ElearnError
from estin_elearn.documents import html_text, pages

SOON, PAST = int(time.time()) + 90000, 1000000000


def moodle(function, params=None):
    assert "_get_" in function, function + " is not a read"
    params = params or {}
    if function == "core_webservice_get_site_info":
        return {"userid": 12}
    if function == "core_enrol_get_users_courses":
        return [{"id": 480, "fullname": "Cloud"}]
    if function == "core_course_get_course_module":
        return {"cm": {"id": params["cmid"], "course": 999 if params["cmid"] == 66 else 480,
                       "modname": "assign" if params["cmid"] == 3 else "page"}}
    if function == "core_course_get_contents":
        return [{"name": "Week 1", "summary": "<p>Bring a laptop</p>", "modules": [
            {"id": 1, "name": "Docs", "modname": "url", "url": BASE + "/mod/url/view.php?id=1",
             "contents": [{"type": "url", "filename": "Docs", "fileurl": "https://example.test/docs"}]},
            {"id": 2, "name": "Rules", "modname": "page"},
            {"id": 3, "name": "TP 1", "modname": "assign", "dates": [{"label": "Due:", "timestamp": SOON}]},
            {"id": 4, "name": "Secret", "modname": "page", "uservisible": False}]}]
    if function == "mod_page_get_pages_by_courses":
        return {"pages": [{"coursemodule": 2, "content": "<h2>Be</h2><p>kind</p>"}]}
    if function == "mod_assign_get_assignments":
        base = {"intro": "<p>Write a report</p>", "introattachments": [
            {"filename": "tp.zip", "filesize": 4, "fileurl": BASE + "/webservice/pluginfile.php/1/tp.zip"}]}
        return {"courses": [{"id": 480, "assignments": [
            {"id": 30, "cmid": 5, "name": "No date", "duedate": 0, **base},
            {"id": 31, "cmid": 3, "name": "TP 1", "duedate": SOON, **base},
            {"id": 32, "cmid": 6, "name": "Old", "duedate": PAST, **base}]}]}
    if function == "mod_assign_get_submission_status":
        return {"lastattempt": {"graded": False, "submission": {"status": "submitted"}}} if params["assignid"] == 31 else {}
    if function == "mod_forum_get_forums_by_courses":
        return [{"id": 7, "course": 480, "name": "News", "numdiscussions": 2}, {"id": 8, "course": 480, "name": "Empty", "numdiscussions": 0}]
    if function == "mod_forum_get_forum_discussions":
        assert params["forumid"] == 7
        return {"discussions": [{"discussion": n, "name": f"Post {n}", "userfullname": "Teacher", "created": PAST + n,
                                 "message": "<b>Hi</b>", "numreplies": 0} for n in (1, 2)]}
    if function == "gradereport_user_get_grade_items":
        return {"usergrades": [{"gradeitems": [{"itemname": "TP 1", "gradeformatted": "15,00", "feedback": "<p>Good</p>"},
                                               {"itemname": None, "gradeformatted": "-"}]}]}
    raise AssertionError(function)


class ContentTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("estin_elearn.client._post", side_effect=moodle)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_course_page(self):
        [section] = content.course_page(480)
        self.assertEqual(section["text"], "Bring a laptop")
        self.assertEqual([i["name"] for i in section["items"]], ["Docs", "Rules", "TP 1"])
        self.assertEqual(section["items"][0]["link"], "https://example.test/docs")
        with self.assertRaises(ElearnError):
            content.course_page(999)

    def test_assignments_order_and_status(self):
        found = content.assignments()
        self.assertEqual([(a["name"], a["submitted"]) for a in found], [("TP 1", True), ("No date", False)])
        self.assertEqual(len(content.assignments(include_past=True)), 3)

    def test_read_page_and_assignment(self):
        self.assertEqual(content.read(2, Path("unused"))["text"], "Be\n\nkind")
        item = content.read(3, Path("unused"))
        self.assertEqual((item["text"], item["files"], item["submitted"]), ("Write a report", ["tp.zip"], True))
        for hidden in (4, 66):
            with self.assertRaises(ElearnError):
                content.read(hidden, Path("unused"))

    def test_assignment_attachments_download(self):
        with patch.object(ElearnClient, "_download_file", side_effect=lambda file, *_: Path(file["filename"])):
            self.assertEqual(ElearnClient().download(3, Path("unused")), [Path("tp.zip")])

    def test_announcements_newest_first(self):
        self.assertEqual([p["title"] for p in content.announcements()], ["Post 2", "Post 1"])
        self.assertEqual(len(content.announcements(limit=1)), 1)

    def test_grades(self):
        self.assertEqual([(g["item"], g["grade"], g["feedback"]) for g in content.grades(480)],
                         [("TP 1", "15,00", "Good"), ("Course total", "-", "")])


class DocumentTests(unittest.TestCase):
    def test_html(self):
        html = '<style>x</style><p>A&nbsp;b <a href="https://e.test/1">link</a></p><ul><li>one</li></ul><script>bad()</script>'
        self.assertEqual(html_text(html), "A b link (https://e.test/1)\n\n- one")
        self.assertEqual(html_text(None), "")

    def test_office_and_damaged_files(self):
        with TemporaryDirectory() as root:
            deck = Path(root) / "a.pptx"
            with zipfile.ZipFile(deck, "w") as archive:
                for number in (10, 2):
                    archive.writestr(f"ppt/slides/slide{number}.xml", f'<s xmlns:a="u"><a:p><a:r><a:t>Slide {number}</a:t></a:r></a:p></s>')
            self.assertEqual(pages(deck), ["Slide 2", "Slide 10"])
            for name in ("bad.pdf", "bad.docx", "film.mp4"):
                (Path(root) / name).write_bytes(b"broken")
                with self.assertRaises(ElearnError):
                    pages(Path(root) / name)


if __name__ == "__main__":
    unittest.main()
