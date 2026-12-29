"""Read-only access to course pages, assignments, announcements and grades.

Only Moodle functions that read are called: nothing is submitted, posted or
marked as seen. Quiz questions and attempts are deliberately left out.
"""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from . import client as moodle
from .client import ElearnClient, ElearnError
from .documents import READABLE, html_text, pages

MAX_CHARS = 40000


def when(timestamp: int | None) -> str | None:
    """Local time with its offset; Moodle uses 0 for "no date"."""
    return datetime.fromtimestamp(timestamp).astimezone().isoformat(timespec="minutes") if timestamp else None


def _each(function, items: list) -> list:
    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(function, items))


def _courses(course: int | None = None) -> dict[int, str]:
    names = {c["id"]: c["name"] for c in ElearnClient().courses()}
    if course is None:
        return names
    if moodle.course_id(course) not in names:
        raise ElearnError("This is not one of your courses. Check its ID with 'courses'.")
    return {course: names[course]}


def _view(kind: str, identifier: int) -> str:
    return f"{moodle.BASE}/mod/{kind}/view.php?id={identifier}"


def _link(module: dict) -> str | None:
    """The outside address behind a "url" activity."""
    if module.get("modname") != "url":
        return None
    return next((c["fileurl"] for c in module.get("contents") or [] if c.get("fileurl")), None)


def _item(module: dict) -> dict:
    return {"id": module["id"], "type": module.get("modname", ""), "name": html_text(module.get("name")),
            "text": html_text(module.get("description")), "link": _link(module), "url": module.get("url"),
            "files": [c["filename"] for c in module.get("contents") or [] if c.get("type") == "file"
                      and module.get("modname") in moodle.FILE_MODULES],
            "dates": [f"{d.get('label', '')} {when(d.get('timestamp'))}".strip() for d in module.get("dates") or []]}


def course_page(course: int) -> list[dict]:
    _courses(course)
    return [{"section": section.get("name", ""), "text": html_text(section.get("summary")),
             "items": [_item(m) for m in section.get("modules", []) if m.get("uservisible", True)]}
            for section in moodle._post("core_course_get_contents", {"courseid": course})]


def _raw_assignments(course: int | None) -> list[tuple[str, dict]]:
    names = _courses(course)
    params = {f"courseids[{i}]": identifier for i, identifier in enumerate(names)}
    data = moodle._post("mod_assign_get_assignments", params)
    return [(names[c["id"]], a) for c in data.get("courses", []) if c["id"] in names for a in c.get("assignments", [])]


def _assignment(course: str, raw: dict) -> dict:
    status = moodle._post("mod_assign_get_submission_status", {"assignid": raw["id"]}).get("lastattempt") or {}
    attempt = status.get("submission") or status.get("teamsubmission") or {}
    return {"id": raw["cmid"], "course": course, "name": raw["name"], "due": when(raw.get("duedate")),
            "closes": when(raw.get("cutoffdate")), "submitted": attempt.get("status") == "submitted",
            "graded": bool(status.get("graded")), "url": _view("assign", raw["cmid"])}


def assignments(course: int | None = None, include_past: bool = False) -> list[dict]:
    """Soonest first, undated last."""
    now = time.time()
    raw = [(name, a) for name, a in _raw_assignments(course)
           if include_past or not a.get("duedate") or a["duedate"] >= now]
    raw.sort(key=lambda pair: pair[1].get("duedate") or float("inf"))
    return _each(lambda pair: _assignment(*pair), raw)


def deadlines() -> list[dict]:
    """Everything still to do on the Moodle calendar, including quizzes."""
    data = moodle._post("core_calendar_get_action_events_by_timesort", {"timesortfrom": int(time.time()), "limitnum": 50})
    return [{"due": when(e.get("timesort")), "course": (e.get("course") or {}).get("fullname", ""),
             "type": e.get("modulename") or "", "name": e.get("activityname") or e.get("name", ""), "url": e.get("url")}
            for e in data.get("events", [])]


def _discussions(course: str, forum: dict, limit: int) -> list[tuple[int, dict]]:
    data = moodle._post("mod_forum_get_forum_discussions", {"forumid": forum["id"], "page": 0, "perpage": limit})
    return [(d.get("created") or 0, {"course": course, "forum": forum["name"], "title": d.get("name", ""), "author": d.get("userfullname", ""),
             "date": when(d.get("created")), "text": html_text(d.get("message")), "replies": d.get("numreplies", 0),
             "url": f"{moodle.BASE}/mod/forum/discuss.php?d={d['discussion']}"}) for d in data.get("discussions", [])]


def announcements(course: int | None = None, limit: int = 20) -> list[dict]:
    """The latest posts in announcement and discussion forums, newest first."""
    limit = max(1, min(limit, 100))
    names = _courses(course)
    forums = moodle._post("mod_forum_get_forums_by_courses", {f"courseids[{i}]": c for i, c in enumerate(names)})
    # Moodle reports how many discussions there are; an empty forum needs no request.
    used = [f for f in forums if f.get("course") in names and f.get("numdiscussions", 1)]
    found = [post for posts in _each(lambda f: _discussions(names[f["course"]], f, limit), used) for post in posts]
    return [post for _, post in sorted(found, key=lambda pair: pair[0], reverse=True)][:limit]


def grades(course: int | None = None) -> list[dict]:
    names = _courses(course)
    user = moodle._post("core_webservice_get_site_info")["userid"]
    if course is None:
        data = moodle._post("gradereport_overview_get_course_grades", {"userid": user})
        return [{"course": names[g["courseid"]], "item": "Course total", "grade": g.get("grade") or "-", "feedback": ""}
                for g in data.get("grades", []) if g["courseid"] in names]
    data = moodle._post("gradereport_user_get_grade_items", {"courseid": course, "userid": user})
    return [{"course": names[course], "item": html_text(i.get("itemname")) or "Course total",
             "grade": html_text(i.get("gradeformatted")) or "-", "feedback": html_text(i.get("feedback"))}
            for report in data.get("usergrades", []) for i in report.get("gradeitems", [])]


def _read_file(module: dict, directory: Path, file_name: str | None, first_page: int) -> dict:
    names = [c["filename"] for c in module.get("contents") or [] if c.get("type") == "file"]
    if file_name is None and len(names) != 1:
        return {"text": "This has several files. Read one by giving its file name." if names else "This is empty."}
    wanted = file_name or names[0]
    if wanted not in names:
        raise ElearnError("No such file here. Files: " + ", ".join(names))
    if not wanted.lower().endswith(READABLE):
        raise ElearnError(f"{wanted} cannot be read as text. Download it instead.")
    return {"file": wanted, **excerpt(ElearnClient().download(module["id"], directory, wanted)[0], first_page)}


def excerpt(path: Path, first_page: int) -> dict:
    """As many whole pages as fit in one answer, starting from first_page."""
    content = pages(path)
    if not 1 <= first_page <= max(1, len(content)):
        raise ElearnError(f"This file has {len(content)} pages.")
    text, page, found = "", first_page, False
    while page <= len(content):
        words = content[page - 1]
        if page > first_page and len(text) + len(words) > MAX_CHARS:
            break
        text += f"[page {page}]\n{words[:MAX_CHARS]}\n\n"
        found = found or bool(words)
        page += 1
    if not found:
        text = "No text found: the pages are probably scanned images. Download the file and look at it instead."
    return {"text": text.strip(), "pages": len(content),
            "next_page": page if page <= len(content) else None}


def read(identifier: int, directory: Path, file_name: str | None = None, first_page: int = 1) -> dict:
    """The text of any one item on a course page."""
    info = moodle._post("core_course_get_course_module", {"cmid": moodle.resource_id(identifier)}).get("cm") or {}
    course = info.get("course")
    names = _courses()
    if course not in names:
        raise ElearnError("This is not in one of your courses.")
    module = next((m for section in moodle._post("core_course_get_contents", {"courseid": course})
                   for m in section.get("modules", []) if m["id"] == identifier and m.get("uservisible", True)), None)
    if module is None:
        raise ElearnError("This item is hidden or no longer exists.")
    result = {"course": names[course], **_item(module)}
    kind = result["type"]
    if kind in moodle.FILE_MODULES:
        result.update(_read_file(module, directory, file_name, first_page))
    elif kind == "page":
        found = moodle._post("mod_page_get_pages_by_courses", {"courseids[0]": course}).get("pages", [])
        page = next((p for p in found if p["coursemodule"] == identifier), {})
        result["text"] = "\n\n".join(filter(None, [result["text"], html_text(page.get("content"))]))
    elif kind == "assign":
        raw = next((a for _, a in _raw_assignments(course) if a["cmid"] == identifier), None)
        if raw:
            result.update(_assignment(names[course], raw))
            result["text"] = "\n\n".join(filter(None, [html_text(raw.get("intro")), html_text(raw.get("activity"))]))
            result["files"] = [f["filename"] for f in raw.get("introattachments", [])]
    return result
