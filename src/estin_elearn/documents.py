"""Plain text from course files and Moodle's HTML."""

import logging
import re
import zipfile
from collections.abc import Sequence
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

from .client import ElearnError

READABLE = (".pdf", ".docx", ".pptx", ".txt", ".md", ".csv", ".html", ".htm")
MAX_XML_BYTES = 50 * 1024 * 1024
CHUNK = 8000


class _Text(HTMLParser):
    BLOCKS = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "table", "pre"}

    def __init__(self) -> None:
        super().__init__()
        self.out: list[str] = []
        self.hidden = 0
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        elif tag == "a":
            self.links.append(dict(attrs).get("href") or "")
        elif tag in self.BLOCKS:
            self.out.append("\n- " if tag == "li" else "\n")
        elif tag in ("td", "th"):
            self.out.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)
        elif tag == "a" and self.links:
            link = self.links.pop()
            if link.startswith(("http://", "https://")) and link not in "".join(self.out[-3:]):
                self.out.append(f" ({link})")
        elif tag in self.BLOCKS and tag != "br":
            self.out.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.out.append(re.sub(r"\s+", " ", data))


def html_text(html: str | None) -> str:
    parser = _Text()
    parser.feed(html or "")
    parser.close()
    lines = (re.sub(r"[ \xa0]+", " ", line).strip() for line in "".join(parser.out).split("\n"))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _chunks(text: str) -> list[str]:
    return [text[i:i + CHUNK] for i in range(0, len(text), CHUNK)] or [""]


def _xml_paragraphs(archive: zipfile.ZipFile, name: str) -> str:
    if archive.getinfo(name).file_size > MAX_XML_BYTES:
        raise ElearnError("This document is too large to read.")
    lines = []
    # Word and PowerPoint both use "p" for a paragraph and "t" for its text.
    for paragraph in ElementTree.fromstring(archive.read(name)).iter():
        if paragraph.tag.endswith("}p"):
            line = "".join(node.text or "" for node in paragraph.iter() if node.tag.endswith("}t"))
            if line.strip():
                lines.append(line)
    return "\n".join(lines)


class _PdfPages(Sequence):
    """Extracts a page only when it is read: a whole book takes many seconds."""

    def __init__(self, path: Path) -> None:
        from pypdf import PdfReader
        logging.getLogger("pypdf").setLevel(logging.CRITICAL)  # It reports every odd font, over and over.
        self.name, self.found = path.name, PdfReader(path).pages
        self.count = len(self.found)

    def __len__(self) -> int:
        return self.count

    def __getitem__(self, index: int) -> str:
        if not 0 <= index < self.count:
            raise IndexError(index)
        try:
            return (self.found[index].extract_text() or "").strip()
        except Exception as exc:
            raise _unreadable(self.name) from exc


def _unreadable(name: str) -> ElearnError:
    return ElearnError(f"Could not read {name}: it may be damaged or password protected.")


def pages(path: Path) -> Sequence[str]:
    """The text of each page or slide, or of equal parts where a format has no pages."""
    kind = path.suffix.lower()
    if kind not in READABLE:
        raise ElearnError(f"Cannot read {kind or 'this type of'} files as text. Download it instead.")
    try:
        if kind == ".pdf":
            return _PdfPages(path)
        if kind in (".docx", ".pptx"):
            with zipfile.ZipFile(path) as archive:
                if kind == ".docx":
                    return _chunks(_xml_paragraphs(archive, "word/document.xml"))
                slides = [n for n in archive.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
                slides.sort(key=lambda n: int(re.search(r"\d+", n)[0]))
                return [_xml_paragraphs(archive, name) for name in slides]
        text = path.read_text(encoding="utf-8", errors="replace")
        return _chunks(html_text(text) if kind in (".html", ".htm") else text)
    except ElearnError:
        raise
    except Exception as exc:  # Damaged or protected files fail in many ways inside the parsers.
        raise _unreadable(path.name) from exc
