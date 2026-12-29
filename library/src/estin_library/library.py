"""Student-run libraries: public Google Drive folders, read without an account or an API key."""

import html
import json
import re
from concurrent.futures import ThreadPoolExecutor
from email.message import Message
from functools import lru_cache
from http.client import HTTPException
from importlib.resources import files
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from estin_elearn.client import MAX_FILE_BYTES, ElearnError, _plain, _same_file, full_path, safe_filename, save
from estin_elearn.content import excerpt
from estin_elearn.transport import https

MAX_FILES = 200
# Google's own formats have no file to download, so they are exported.
EXPORTS = {"document": ("document/d/{}/export", {"format": "docx"}),
           "presentation": ("presentation/d/{}/export/pptx", {}),
           "spreadsheets": ("spreadsheets/d/{}/export", {"format": "xlsx"})}
_ID = re.compile(r"(?:(document|presentation|spreadsheets):)?([\w-]{15,100})(?:~([\w-]{5,100}))?")
_ENTRY = re.compile(r'<div class="flip-entry" id="entry-[^"]+".*?<a href="([^"]+)".*?<div class="flip-entry-title">(.*?)</div>', re.S)


class _GoogleOnly(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        _check(newurl)
        return super().redirect_request(request, fp, code, msg, headers, newurl)


def _check(url: str) -> None:
    parsed = urlparse(url)
    host = parsed.hostname or ""
    if host == "accounts.google.com":
        raise ElearnError("This item is private: its owner has not shared it publicly.")
    if parsed.scheme != "https" or not host.endswith((".google.com", ".googleusercontent.com")):
        raise ElearnError("Google Drive redirected somewhere unexpected; cancelled.")


def _open(url: str, timeout: int = 30):
    try:
        return build_opener(https(), _GoogleOnly).open(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout)
    except HTTPError as exc:
        if exc.code == 429:
            raise ElearnError("Google Drive is limiting requests from this network. Wait a few minutes, then retry.") from exc
        if exc.code in (401, 403, 404):
            raise ElearnError("This item is private, deleted, or over Google's download limit. Try another library.") from exc
        raise ElearnError("Google Drive is unavailable. Retry later.") from exc
    except (URLError, TimeoutError, ConnectionError, HTTPException) as exc:
        raise ElearnError("Could not reach Google Drive.") from exc


def _parse(identifier: str) -> tuple[str | None, str, str | None]:
    match = _ID.fullmatch(identifier.strip())
    if not match:
        raise ElearnError("Not a library ID. Use an id from search_library or list_library_folder.")
    return match[1], match[2], match[3]


def folder_url(identifier: str) -> str:
    _, folder, key = _parse(identifier)
    return f"https://drive.google.com/drive/folders/{folder}" + (f"?resourcekey={key}" if key else "")


@lru_cache(1)
def _catalog() -> list[dict]:
    return json.loads(files(__package__).joinpath("libraries.json").read_text(encoding="utf-8"))


def search(query: str = "", year: str | None = None) -> list[dict]:
    """Module folders whose names contain all the words. This list ships with the tool, so it needs no network."""
    words = _plain(query).split()
    return [{**entry, "url": folder_url(entry["id"])} for entry in _catalog()
            if (not year or _plain(entry["year"]) == _plain(year.strip()))
            and all(word in _plain(" ".join(entry[k] for k in ("library", "year", "group", "name"))) for word in words)]


def _item(link: str, name: str) -> dict | None:
    link = html.unescape(link)
    match = re.search(r"/(folders|file/d|document/d|presentation/d|spreadsheets/d)/([\w-]+)", urlparse(link).path)
    if not match:
        return None  # Forms, maps and other things that are not files.
    kind = match[1].removesuffix("/d")
    key = parse_qs(urlparse(link).query).get("resourcekey", [None])[0]
    return {"id": (f"{kind}:" if kind in EXPORTS else "") + match[2] + (f"~{key}" if key else ""),
            "type": "folder" if kind == "folders" else "file",
            "name": html.unescape(re.sub(r"<[^>]+>", "", name)).strip(), "url": link}


def _folder(identifier: str) -> tuple[str, list[dict]]:
    kind, folder, key = _parse(identifier)
    if kind:
        raise ElearnError("This is a file, not a folder.")
    url = "https://drive.google.com/embeddedfolderview?" + urlencode({"id": folder, **({"resourcekey": key} if key else {})})
    try:
        with _open(url) as response:
            page = response.read(20 * 1024 * 1024).decode("utf-8", "replace")
    except (TimeoutError, ConnectionError, HTTPException) as exc:
        raise ElearnError("Could not reach Google Drive.") from exc
    title = re.search(r"<title>(.*?)</title>", page, re.S)
    if not title or "flip-" not in page:
        raise ElearnError("Google Drive did not return this folder. Open its url in a browser instead.")
    items = [_item(*entry) for entry in _ENTRY.findall(page)]
    return html.unescape(title[1]).strip(), [i for i in items if i and not i["name"].startswith(".")]


def folder(identifier: str) -> list[dict]:
    return _folder(identifier)[1]


def _file_name(header: str | None) -> str | None:
    if not header:
        return None
    message = Message()
    message["Content-Disposition"] = header
    name = message.get_filename()
    try:
        return name and name.encode("latin-1").decode("utf-8")  # Google sends raw UTF-8 in a Latin-1 header.
    except UnicodeError:
        return name


def download_file(identifier: str, directory: Path) -> Path:
    kind, file, key = _parse(identifier)
    if kind:
        path, query = EXPORTS[kind]
        url = "https://docs.google.com/" + path.format(file)
    else:
        url, query = "https://drive.usercontent.google.com/download", {"id": file, "export": "download", "confirm": "t"}
    query = {**query, **({"resourcekey": key} if key else {})}
    directory = full_path(directory)
    with _open(url + ("?" + urlencode(query) if query else ""), 60) as response:
        original = _file_name(response.headers.get("Content-Disposition"))
        if not original:  # Google explains problems in a web page instead of an error code.
            raise ElearnError("Google Drive did not return this file: it is a folder, private, deleted, or downloaded too often today.")
        size = response.headers.get("Content-Length")
        size = int(size) if size and size.isdigit() else None
        if size and size > MAX_FILE_BYTES:
            raise ElearnError("File exceeds the 2 GB limit.")
        name = Path(safe_filename(original))
        name = name.with_name(name.stem[:100].strip(" .") + name.suffix)
        candidates = [directory / name, directory / f"{name.stem} ({file[-8:]}){name.suffix}"]
        for destination in candidates:
            if _same_file(destination, size):
                return destination
        try:
            return save(response, candidates, size)
        except (TimeoutError, ConnectionError, HTTPException) as exc:
            raise ElearnError(f"Download interrupted: {name}. Retry.") from exc


def download_folder(identifier: str, directory: Path) -> tuple[list[Path], list[str]]:
    """Download a folder and its subfolders. One bad file does not stop the others."""
    def inside(parent: Path, name: str) -> Path:
        return parent / (safe_filename(name)[:60].strip(" .") or "folder")

    def look(entry: tuple[Path, dict]) -> tuple[Path, list[dict]] | str:
        place, item = entry
        try:
            return place, folder(item["id"])
        except ElearnError as exc:
            return f"{item['name']}: {exc}"

    title, items = _folder(identifier)
    level, seen, found, errors = [(inside(full_path(directory), title), items)], {_parse(identifier)[1]}, [], []
    with ThreadPoolExecutor(4) as pool:
        while level:  # One level of subfolders at a time, a few folders together.
            subfolders = []
            for place, items in level:
                for item in items:
                    if item["type"] == "file":
                        found.append((item, place))
                    elif _parse(item["id"])[1] not in seen:
                        seen.add(_parse(item["id"])[1])
                        subfolders.append((inside(place, item["name"]), item))
            if len(found) > MAX_FILES or len(seen) > MAX_FILES:
                raise ElearnError(f"This folder holds more than {MAX_FILES} files or subfolders. Download its subfolders one at a time.")
            results = list(pool.map(look, subfolders))
            errors += [r for r in results if isinstance(r, str)]
            level = [r for r in results if not isinstance(r, str)]

    def fetch(entry):
        item, place = entry
        try:
            return download_file(item["id"], place)
        except ElearnError as exc:
            return f"{item['name']}: {exc}"

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(fetch, found))
    return [r for r in results if isinstance(r, Path)], errors + [r for r in results if isinstance(r, str)]


_read: dict[tuple[str, Path], Path] = {}


def read(identifier: str, directory: Path, first_page: int = 1) -> dict:
    # Later pages of the same file need no new request to Google.
    path = _read.get((identifier, directory))
    if path is None or not path.is_file():
        path = _read[identifier, directory] = download_file(identifier, directory)
    return {"path": str(path), **excerpt(path, first_page)}
