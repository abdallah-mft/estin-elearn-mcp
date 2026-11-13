"""Moodle mobile web-service client. Tokens are never returned by public methods."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, unquote, urlencode, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

BASE = "https://elearn.estin.dz"
HOME = Path.home() / ".estin-elearn"
TOKEN_FILE = HOME / "auth.json"
MAX_PDF_BYTES = 30 * 1024 * 1024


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
    prefix = "estinelearn://token="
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
        raise ElearnError("Not signed in. Run 'estin-elearn login' in your terminal.") from exc


def _post(function: str, params: dict | None = None, *, token: str | None = None) -> dict | list:
    payload = {"wstoken": token if token is not None else _token(),
               "wsfunction": function, "moodlewsrestformat": "json", **(params or {})}
    request = Request(BASE + "/webservice/rest/server.php", data=urlencode(payload).encode(), method="POST")
    try:
        with build_opener(SameSiteRedirects).open(request, timeout=30) as response:
            data = json.load(response)
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        raise ElearnError("Moodle web service is unavailable or returned an invalid response.") from exc
    if not isinstance(data, (dict, list)):
        raise ElearnError("Moodle returned an unexpected response.")
    if isinstance(data, dict) and "exception" in data:
        raise ElearnError("Moodle rejected the request. Your session may have expired or this service may be unavailable.")
    return data


class ElearnClient:
    def courses(self) -> list[dict]:
        info = _post("core_webservice_get_site_info")
        if not isinstance(info, dict) or not isinstance(info.get("userid"), int):
            raise ElearnError("Moodle did not return your account ID.")
        data = _post("core_enrol_get_users_courses", {"userid": info["userid"]})
        if not isinstance(data, list):
            raise ElearnError("Moodle did not return a course list.")
        return [{"id": c["id"], "name": c["fullname"]} for c in data if isinstance(c, dict) and "id" in c and "fullname" in c]

    def resources(self, identifier: int) -> list[dict]:
        sections = _post("core_course_get_contents", {"courseid": course_id(identifier)})
        if not isinstance(sections, list):
            raise ElearnError("Moodle did not return course contents.")
        result = []
        for section in sections:
            for module in section.get("modules", []):
                if module.get("modname") != "resource" or not module.get("uservisible", True):
                    continue
                files = [f for f in module.get("contents", []) if f.get("type") == "file"]
                result.append({"id": module["id"], "name": module["name"], "section": section.get("name", ""),
                               "files": [{"name": f["filename"], "is_pdf": f["filename"].lower().endswith(".pdf")}
                                         for f in files]})
        return result

    def download_pdf(self, identifier: int, directory: Path) -> Path:
        identifier = resource_id(identifier)
        # Enumerate only the student's enrolled courses; do not guess other course IDs.
        matching = []
        for course in self.courses():
            sections = _post("core_course_get_contents", {"courseid": course["id"]})
            for section in sections:
                for module in section.get("modules", []):
                    if module.get("id") == identifier and module.get("modname") == "resource" and module.get("uservisible", True):
                        matching += [f for f in module.get("contents", [])
                                     if f.get("type") == "file" and f.get("filename", "").lower().endswith(".pdf")]
        if len(matching) != 1:
            raise ElearnError("Expected exactly one PDF in this resource. Check its ID and files with 'resources'.")
        file = matching[0]
        original = site_url(file["fileurl"])
        parsed = urlparse(original)
        path = parsed.path.replace("/pluginfile.php/", "/webservice/pluginfile.php/", 1)
        url = BASE + path + "?" + urlencode({"token": _token(), **{k: v[0] for k, v in parse_qs(parsed.query).items()}})
        filename = safe_filename(file["filename"])
        directory = directory.expanduser().resolve()
        destination = directory / filename
        if destination.exists():
            raise ElearnError(f"File already exists: {destination}. Move it before retrying.")
        # Refuse cross-host redirects so the Moodle token never reaches a third party.
        try:
            with build_opener(SameSiteRedirects).open(Request(url, method="GET"), timeout=60) as response:
                if urlparse(response.url).scheme != "https" or urlparse(response.url).netloc != "elearn.estin.dz":
                    raise ElearnError("File redirected outside ESTIN; download cancelled.")
                content = response.read(MAX_PDF_BYTES + 1)
        except (HTTPError, URLError, TimeoutError) as exc:
            raise ElearnError("PDF download failed. Check the resource and your login.") from exc
        if len(content) > MAX_PDF_BYTES or not content.startswith(b"%PDF-"):
            raise ElearnError("Resource is not a PDF or exceeds the 30 MB limit.")
        directory.mkdir(parents=True, exist_ok=True)
        # Exclusive create: never overwrite a file, even when two processes race.
        try:
            with destination.open("xb") as output:
                output.write(content)
        except FileExistsError as exc:
            raise ElearnError("File already exists; download cancelled.") from exc
        return destination
