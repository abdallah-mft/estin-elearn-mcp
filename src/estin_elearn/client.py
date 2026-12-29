"""Moodle mobile web-service client. Tokens are never returned by public methods."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import tempfile
import time
import unicodedata
import zlib
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, unquote, urlencode, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import transport

BASE = "https://elearn.estin.dz"
HOME = Path.home() / ".estin-elearn"
TOKEN_FILE = HOME / "auth.json"
MAX_FILE_BYTES = 2 * 1024 * 1024 * 1024
FILE_MODULES = ("resource", "folder")
# One question often needs the same lists several times. Remember them for this many seconds,
# in memory only. Submissions, deadlines, posts and grades are always asked again.
REMEMBER = {"core_webservice_get_site_info": 3600, "core_enrol_get_users_courses": 300,
            "core_course_get_course_module": 60, "core_course_get_contents": 60}
_remembered: dict[tuple, tuple[float, dict | list]] = {}


class ElearnError(Exception):
    """A user-facing exception that does not expose URLs with tokens or response data."""


def course_id(value: int | str) -> int:
    try:
        number = int(value)
    except (ValueError, TypeError) as exc:
        raise ElearnError("ID must be a positive number.") from exc
    if number <= 0:
        raise ElearnError("ID must be a positive number.")
    return number


resource_id = course_id


def site_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc != "elearn.estin.dz" or parsed.username or parsed.password:
        raise ElearnError("Unexpected external file URL; download cancelled.")
    query = parse_qs(parsed.query)
    if parsed.fragment or any(key != "forcedownload" for key in query):
        # Moodle file paths may carry forcedownload=1, but never accept a token from the server.
        raise ElearnError("Unexpected file URL parameters; download cancelled.")
    if not parsed.path.startswith(("/webservice/pluginfile.php/", "/pluginfile.php/")):
        raise ElearnError("Unexpected Moodle file endpoint; download cancelled.")
    return url


class SameSiteRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        if urlparse(newurl).scheme != "https" or urlparse(newurl).netloc != "elearn.estin.dz":
            raise ElearnError("File redirected outside ESTIN; download cancelled.")
        return super().redirect_request(request, fp, code, msg, headers, newurl)


def safe_filename(name: str) -> str:
    return (re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")[:180] or "document.pdf")


def decode_handoff(url: str, passport: str) -> str:
    """Verify Moodle's passport binding before accepting the returned mobile token."""
    prefix = "moodlemobile://token="
    value = url.strip()
    # Chat clients and shells sometimes wrap a copied address in angle brackets.
    if value.startswith("<") and value.endswith(">"):
        value = value[1:-1].strip()
    value = value.split()[0] if value.split() else ""
    if value[:len(prefix)].lower() != prefix:
        raise ElearnError("Unexpected sign-in redirect; no token was saved.")
    expected = hashlib.md5((BASE + passport).encode()).hexdigest()
    payload = value[len(prefix):].split("&", 1)[0]
    # A copied address may be percent-encoded, and Windows may append a slash when
    # activating a custom URL without a path. Try each form; '/' can also be base64.
    decoded = {payload, unquote(payload)}
    candidates = [candidate for item in decoded for candidate in (item, item[:-1] if item.endswith("/") else item)]
    for candidate in candidates:
        try:
            raw = base64.b64decode(candidate, validate=True).decode("utf-8")
            site_hash, token, *_ = raw.split(":::")
        except (ValueError, UnicodeError):
            continue
        if site_hash == expected and re.fullmatch(r"[A-Za-z0-9]+", token):
            return token
    raise ElearnError("Invalid sign-in redirect or it did not match this request; no token was saved.")


def save_token(token: str) -> None:
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = HOME / "auth.json.tmp"
    try:
        with open(temp, "w", encoding="utf-8", opener=lambda path, flags: os.open(path, flags, 0o600)) as handle:
            json.dump({"token": token}, handle)
        temp.replace(TOKEN_FILE)
    finally:
        temp.unlink(missing_ok=True)


def _token() -> str:
    try:
        data = json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
        token = data["token"]
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9]+", token):
            raise ValueError()
        return token
    except (OSError, ValueError, KeyError) as exc:
        raise ElearnError("Not signed in. Agents: call start_login. Terminal: run 'estin-elearn login'.") from exc


def _post(function: str, params: dict | None = None, *, token: str | None = None) -> dict | list:
    token = token if token is not None else _token()
    # The token is part of the key, so signing in to another account never shows old answers.
    key = (token, function, *sorted((params or {}).items()))
    seconds, now = REMEMBER.get(function), time.monotonic()
    if seconds and key in _remembered and _remembered[key][0] > now:
        return _remembered[key][1]
    data = _ask(token, function, params or {})
    if seconds:
        for old in [k for k, (expiry, _) in list(_remembered.items()) if expiry <= now]:
            _remembered.pop(old, None)
        _remembered[key] = (now + seconds, data)
    return data


def _ask(token: str, function: str, params: dict) -> dict | list:
    payload = {"wstoken": token, "wsfunction": function, "moodlewsrestformat": "json", **params}
    try:
        data = json.loads(transport.post("/webservice/rest/server.php", urlencode(payload).encode()))
    except (OSError, HTTPException, EOFError, zlib.error, ValueError) as exc:
        raise ElearnError("Moodle web service is unavailable or returned an invalid response.") from exc
    if not isinstance(data, (dict, list)):
        raise ElearnError("Moodle returned an unexpected response.")
    if isinstance(data, dict) and data.get("errorcode") == "invalidtoken":
        raise ElearnError("Your ESTIN login has expired. Agents: call start_login. Terminal: run 'estin-elearn login'.")
    if isinstance(data, dict) and "exception" in data:
        raise ElearnError("Moodle rejected the request. The ID may be wrong or not accessible to your account.")
    return data


def full_path(directory: Path) -> Path:
    """Not Path.resolve(): on Windows it can return a \\\\?\\ path while another download changes the folder."""
    return Path(os.path.abspath(directory.expanduser()))


def _same_file(path: Path, size: int | None) -> bool:
    return size is not None and path.is_file() and path.stat().st_size == size


def _place(partial: Path, destination: Path) -> bool:
    """Move a finished download into place atomically, without ever overwriting."""
    try:
        os.link(partial, destination)
        return True
    except FileExistsError:
        return False
    except OSError:  # The filesystem has no hard links (exFAT, some network drives).
        if destination.exists():
            return False
        partial.rename(destination)
        return True


def save(response, candidates: list[Path], size: int | None, *, pdf: bool = False) -> Path:
    """Write a download to the first free name. Never overwrites, and never leaves half a file."""
    directory, name = candidates[0].parent, candidates[0].name
    directory.mkdir(parents=True, exist_ok=True)
    # A unique temporary name, because several agents may fetch the same file at once.
    descriptor, partial_name = tempfile.mkstemp(suffix=".part", dir=directory)
    partial = Path(partial_name)
    try:
        written, head = 0, b""
        with os.fdopen(descriptor, "wb") as output:
            while chunk := response.read(1024 * 1024):
                head = head or chunk[:5]
                written += len(chunk)
                if written > MAX_FILE_BYTES:
                    raise ElearnError("File exceeds the 2 GB limit.")
                output.write(chunk)
        # A site can answer 200 with an error page, so check what arrived.
        if size is not None and written != size:
            raise ElearnError(f"Incomplete or unexpected download: {name}. Retry.")
        if pdf and head != b"%PDF-":
            raise ElearnError(f"Moodle did not return a valid PDF: {name}.")
        for destination in candidates:
            if _place(partial, destination) or _same_file(destination, written):
                return destination
        raise ElearnError(f"A different file already exists: {candidates[-1]}. Move it before retrying.")
    finally:
        partial.unlink(missing_ok=True)


def course_url(identifier: int) -> str:
    return f"{BASE}/course/view.php?id={course_id(identifier)}"


def _plain(text: str) -> str:
    """Lower case without accents, so 'reseaux' finds 'Réseaux'."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


class ElearnClient:
    def courses(self) -> list[dict]:
        info = _post("core_webservice_get_site_info")
        if not isinstance(info, dict) or not isinstance(info.get("userid"), int):
            raise ElearnError("Moodle did not return your account ID.")
        data = _post("core_enrol_get_users_courses", {"userid": info["userid"]})
        if not isinstance(data, list):
            raise ElearnError("Moodle did not return a course list.")
        return [{"id": c["id"], "name": c["fullname"], "url": course_url(c["id"])} for c in data if isinstance(c, dict) and "id" in c and "fullname" in c]

    def resources(self, identifier: int) -> list[dict]:
        sections = _post("core_course_get_contents", {"courseid": course_id(identifier)})
        if not isinstance(sections, list):
            raise ElearnError("Moodle did not return course contents.")
        result = []
        for section in sections:
            for module in section.get("modules", []):
                if module.get("modname") not in FILE_MODULES or not module.get("uservisible", True):
                    continue
                files = [f for f in (module.get("contents") or []) if f.get("type") == "file"]
                result.append({"id": module["id"], "name": module["name"], "section": section.get("name", ""),
                               "url": f"{BASE}/mod/{module['modname']}/view.php?id={module['id']}",
                               "files": [{"name": f["filename"], "size": f.get("filesize")}
                                         for f in files]})
        return result

    def search(self, query: str) -> list[dict]:
        """Find resources in every enrolled course whose names contain all the words."""
        words = _plain(query).split()
        if not words:
            raise ElearnError("Give at least one word to search for.")
        courses = self.courses()
        # A few at a time: quick for the student, gentle on the school's server.
        with ThreadPoolExecutor(4) as pool:
            contents = list(pool.map(lambda course: self.resources(course["id"]), courses))
        found = []
        for course, resources in zip(courses, contents):
            for item in resources:
                text = _plain(" ".join([course["name"], item["section"], item["name"], *(f["name"] for f in item["files"])]))
                if all(word in text for word in words):
                    found.append({"course": course["name"], **item})
        return found

    def resource_url(self, identifier: int) -> str:
        info = _post("core_course_get_course_module", {"cmid": resource_id(identifier)})
        kind = info.get("cm", {}).get("modname") if isinstance(info, dict) else None
        if not isinstance(kind, str) or not re.fullmatch(r"[a-z0-9_]+", kind):
            raise ElearnError("Moodle did not return this resource.")
        return f"{BASE}/mod/{kind}/view.php?id={identifier}"

    def download_course(self, identifier: int, directory: Path) -> tuple[list[Path], list[str]]:
        """Download every file of a course. One bad file does not stop the others."""
        identifier = course_id(identifier)
        names = {c["id"]: c["name"] for c in self.courses()}
        if identifier not in names:
            raise ElearnError("This is not one of your courses. Check its ID with 'courses'.")
        directory = self._course_directory(directory, names[identifier])

        def fetch(entry: tuple[int, dict]) -> Path | str:
            module, file = entry
            try:
                return self._download_file(file, directory, module)
            except ElearnError as exc:
                return f"{file.get('filename', 'file')}: {exc}"

        with ThreadPoolExecutor(3) as pool:
            results = list(pool.map(fetch, self._files(identifier)))
        return [r for r in results if isinstance(r, Path)], [r for r in results if isinstance(r, str)]

    @staticmethod
    def _course_directory(directory: Path, name: str) -> Path:
        return full_path(directory) / safe_filename(name)[:60].strip(" .")

    @staticmethod
    def _files(course: int) -> list[tuple[int, dict]]:
        """(activity ID, file) for every visible file of a course."""
        return [(module["id"], file)
                for section in _post("core_course_get_contents", {"courseid": course})
                for module in section.get("modules", [])
                if module.get("modname") in FILE_MODULES and module.get("uservisible", True)
                for file in (module.get("contents") or []) if file.get("type") == "file"]

    def download(self, identifier: int, directory: Path, only: str | None = None) -> list[Path]:
        """Download the files of one resource, folder or assignment, or only the named one."""
        identifier = resource_id(identifier)
        info = _post("core_course_get_course_module", {"cmid": identifier})
        module = info.get("cm", {}) if isinstance(info, dict) else {}
        course = module.get("course")
        # Only the student's enrolled courses; do not follow other course IDs.
        names = {c["id"]: c["name"] for c in self.courses()}
        if course not in names:
            raise ElearnError("This resource is not in one of your courses.")
        if module.get("modname") == "assign":  # Files the teacher attached to the instructions.
            data = _post("mod_assign_get_assignments", {"courseids[0]": course})
            files = [file for c in data.get("courses", []) for a in c.get("assignments", [])
                     if a.get("cmid") == identifier for file in a.get("introattachments", [])]
        else:
            files = [file for activity, file in self._files(course) if activity == identifier]
        if only is not None:
            files = [file for file in files if file.get("filename") == only][:1]
        if not files:
            raise ElearnError("No downloadable files in this resource. Check its ID with 'resources'.")
        directory = self._course_directory(directory, names[course])
        return [self._download_file(file, directory, identifier) for file in files]

    def _download_file(self, file: dict, directory: Path, identifier: int) -> Path:
        original = site_url(file["fileurl"])
        parsed = urlparse(original)
        path = parsed.path
        if not path.startswith("/webservice/"):
            path = "/webservice" + path
        url = BASE + path + "?" + urlencode({"token": _token(), **{k: v[0] for k, v in parse_qs(parsed.query).items()}})
        # Folder activities can hold subfolders; safe_filename strips separators and "..".
        for part in (file.get("filepath") or "/").split("/"):
            if part:
                directory = directory / safe_filename(part)[:60].strip(" .")
        name = Path(safe_filename(file["filename"]))
        name = name.with_name(name.stem[:100].strip(" .") + name.suffix)
        # Teachers reuse names such as "Chapitre 1.pdf", so a clash falls back to a
        # name carrying the activity ID. Never overwrite either one.
        candidates = [directory / name, directory / f"{name.stem} ({identifier}){name.suffix}"]
        size = file.get("filesize")
        for destination in candidates:
            if _same_file(destination, size):
                return destination  # Already downloaded; lets a partly finished folder resume.
        if all(destination.exists() for destination in candidates):
            raise ElearnError(f"A different file already exists: {candidates[-1]}. Move it before retrying.")
        try:
            # Refuse cross-host redirects so the Moodle token never reaches a third party.
            with build_opener(transport.https(), SameSiteRedirects).open(Request(url, method="GET"), timeout=60) as response:
                if urlparse(response.url).scheme != "https" or urlparse(response.url).netloc != "elearn.estin.dz":
                    raise ElearnError("File redirected outside ESTIN; download cancelled.")
                return save(response, candidates, size, pdf=name.suffix.lower() == ".pdf")
        except (HTTPError, URLError, TimeoutError, ConnectionError, HTTPException) as exc:
            raise ElearnError("Download failed. Check the resource and your login.") from exc
