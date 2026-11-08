"""Read-only browser-backed Moodle client; no Google credentials or tokens are extracted."""

from __future__ import annotations

import os
import re
import threading
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlparse

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

BASE = "https://elearn.estin.dz"
PROFILE = Path(os.environ.get("ESTIN_ELEARN_HOME", Path.home() / ".estin-elearn")) / "browser-profile"
MAX_PDF_BYTES = 30 * 1024 * 1024
_browser_lock = threading.Lock()


class ElearnError(Exception):
    """A safe, user-facing error (never includes credentials or response bodies)."""


def course_id(value: int | str) -> int:
    try:
        number = int(value)
    except (ValueError, TypeError) as exc:
        raise ElearnError("Course ID must be a positive number.") from exc
    if number <= 0:
        raise ElearnError("Course ID must be a positive number.")
    return number


def resource_id(value: int | str) -> int:
    return course_id(value)


def site_url(url: str) -> str:
    """Never send browser cookies to links on other sites or arbitrary Moodle URLs."""
    absolute = urljoin(BASE + "/", url)
    parsed = urlparse(absolute)
    if parsed.scheme != "https" or parsed.netloc != "elearn.estin.dz" or parsed.username or parsed.password:
        raise ElearnError("External resource URLs are not supported.")
    return absolute


def safe_filename(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return name[:180] or "document.pdf"


def is_login_page(url: str) -> bool:
    return urlparse(url).path.startswith("/login/")


class ElearnClient:
    def __init__(self, context):
        self.context = context

    def _page(self, url: str):
        page = self.context.new_page()
        try:
            page.goto(site_url(url), wait_until="domcontentloaded", timeout=30000)
            if is_login_page(page.url):
                raise ElearnError("Session expired. Run 'estin-elearn login' in a terminal.")
            return page
        except Exception:
            page.close()
            raise

    def login(self) -> None:
        page = self.context.new_page()
        try:
            page.goto(BASE + "/my/courses.php", wait_until="domcontentloaded")
            if not is_login_page(page.url):
                return
            # The user clicks Moodle's Google button; we never intercept credentials.
            page.wait_for_url(lambda url: urlparse(str(url)).hostname == "elearn.estin.dz"
                              and not is_login_page(str(url))
                              and urlparse(str(url)).path not in ("/auth/oauth2/login.php", "/auth/oauth2/callback.php"),
                              timeout=300000)
            page.goto(BASE + "/my/courses.php", wait_until="domcontentloaded")
            if is_login_page(page.url):
                raise ElearnError("Sign-in did not complete. Try again from the terminal.")
        finally:
            page.close()

    def courses(self) -> list[dict]:
        page = self._page(BASE + "/my/courses.php")
        try:
            # Course overview cards load asynchronously. Do not silently return an empty list.
            page.locator('a[href*="/course/view.php?id="]').first.wait_for(timeout=20000)
            links = page.locator('a[href*="/course/view.php?id="]').evaluate_all(
                """elements => elements.map(a => ({name: (a.innerText || a.getAttribute('title') || '').trim(), url: a.href}))"""
            )
            result = {}
            for link in links:
                url = site_url(link["url"])
                identifier = parse_qs(urlparse(url).query).get("id", [""])[0]
                if identifier.isdigit() and link["name"]:
                    result[int(identifier)] = {"id": int(identifier), "name": link["name"]}
            if not result:
                raise ElearnError("No enrolled courses found in Moodle course overview.")
            return list(result.values())
        finally:
            page.close()

    def resources(self, identifier: int) -> list[dict]:
        page = self._page(f"/course/view.php?id={course_id(identifier)}")
        try:
            links = page.locator('a[href*="/mod/resource/view.php?id="]').evaluate_all(
                """elements => elements.map(a => {
                    const section = a.closest('.course-section, li.section, section.section');
                    const heading = section && section.querySelector('.sectionname, .section-title, h3, h4');
                    return {name: (a.innerText || a.getAttribute('title') || '').trim(),
                            url: a.href, section: heading ? heading.innerText.trim() : ''};
                })"""
            )
            result = {}
            for link in links:
                url = site_url(link["url"])
                identifier = parse_qs(urlparse(url).query).get("id", [""])[0]
                if identifier.isdigit() and link["name"]:
                    result[int(identifier)] = {"id": int(identifier), "name": link["name"], "section": link["section"]}
            return list(result.values())
        finally:
            page.close()

    def download_pdf(self, identifier: int, directory: Path) -> Path:
        identifier = resource_id(identifier)
        # A resource activity might be a Word document or a link: validate the bytes.
        url = f"{BASE}/mod/resource/view.php?id={identifier}&redirect=1"
        response = self.context.request.get(url, timeout=30000)
        if not response.ok:
            raise ElearnError(f"Resource request failed (HTTP {response.status}).")
        site_url(response.url)
        if is_login_page(response.url):
            raise ElearnError("Session expired. Run 'estin-elearn login' in a terminal.")
        content = response.body()
        if not content.startswith(b"%PDF-"):
            raise ElearnError("This resource did not return a PDF. Check the ID and your access in Moodle.")
        if len(content) > MAX_PDF_BYTES:
            raise ElearnError("PDF exceeds the 30 MB per-file limit.")
        # Filename supplied by Moodle is untrusted. Prefer the path of the final file URL.
        filename = unquote(Path(urlparse(response.url).path).name)
        filename = safe_filename(filename) if filename.lower().endswith(".pdf") else f"resource-{identifier}.pdf"
        directory = directory.expanduser().resolve()
        directory.mkdir(parents=True, exist_ok=True)
        destination = directory / filename
        if destination.exists():
            raise ElearnError(f"File already exists: {destination}. Move or rename it before retrying.")
        destination.write_bytes(content)
        return destination


@contextmanager
def open_client():
    """A persistent *isolated* browser profile; one active process may use it at a time."""
    with _browser_lock:
        PROFILE.mkdir(parents=True, exist_ok=True)
        try:
            with sync_playwright() as playwright:
                context = playwright.chromium.launch_persistent_context(
                    str(PROFILE), headless=False, accept_downloads=True
                )
                try:
                    yield ElearnClient(context)
                finally:
                    context.close()
        except PlaywrightError as exc:
            # Playwright errors can include URLs, redirects, or cookies; don't display them.
            raise ElearnError("Browser failed to start or the site timed out. Install the Playwright Chromium browser and close other tool windows using this profile.") from exc
