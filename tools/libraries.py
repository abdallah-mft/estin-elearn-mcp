"""Refresh library/src/estin_library/libraries.json from the menus of the student library sites.

Only the menus are read, one page per site. Folder contents are read live by the tool.
"""

import html
import json
import re
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

OUT = Path(__file__).parents[1] / "library" / "src" / "estin_library" / "libraries.json"
FOLDER = re.compile(r"/folders/([\w-]+)(?:.*resourcekey=([\w-]+))?")


def get(url: str) -> str:
    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as response:
        return response.read().decode("utf-8")


def scripts(url: str) -> str:
    found = []
    for src in re.findall(r'<script[^>]+src="([^"]+\.js)"', get(url)):
        try:
            found.append(get(urljoin(url, src)))
        except HTTPError:
            pass  # A dead extra script; a missing main one is caught by the folder count.
    return "\n".join(found)


def bib(url):
    for year in json.loads(re.search(r"JSON\.parse\('(\[\{\"year\".*?)'\)", scripts(url), re.S)[1].replace("\\'", "'")):
        for key, group in year.items():
            for module in group.get("modules", []):
                yield year["year"]["year"], key.replace("modules_S", "Semester "), module["module_name"].replace("_", " "), module["link"]


def student(url):
    year = group = ""
    # A module can also carry other keys, so read the values in order rather than whole objects.
    for name, semester, module, link in re.findall(
            r'\{name:"([^"]+)",semester:|semesterNumber:"([^"]+)"|moduleName:"([^"]+)",link:"([^"]*)"', scripts(url)):
        if name:
            year = name
        elif semester:
            group = re.sub("^First", "Semester 1", re.sub("^Second", "Semester 2", semester))
        else:
            yield year, group, module, link


TRESOR = {"_1cp": "1CP", "_2cp": "2CP", "_2cpOthers": "2CP", "_1cs": "1CS", "_2cs": "2CS", "_2csOptional": "2CS",
          "_3csMaster": "3CS", "_doctoratConcours": "Doctorat", "firstSemestre": "Semester 1", "secondSemestre": "Semester 2",
          "resumes": "Résumés", "esiSba": "ESI SBA"}


def tresor(url):
    data = json.loads(re.search(r'__NEXT_DATA__" type="application/json">(.*?)</script>', get(url), re.S)[1])["props"]["pageProps"]

    def walk(node, path):
        for key, value in node.items():
            if isinstance(value, dict):
                yield from walk(value, [*path, TRESOR.get(key, key)])
            elif isinstance(value, list):
                extra = {"_2csOptional": ["Optional"], "_3csMaster": ["Master"], "_doctoratConcours": ["Concours"]}.get(top, [])
                for item in value:
                    yield path[0], " ".join([*path[1:], *extra]), item["name"], item["link"]

    for top in TRESOR:
        if top in data:
            yield from walk(data[top], [TRESOR[top]])


def octolib(url):
    page = re.sub(r"<(script|style|svg).*?</\1>", "", get(url), flags=re.S)
    panes = list(re.finditer(r'<div class="[^"]*?((?:\d\w\w)(?:-\w+)?)-pane[^"]*"[^>]*>', page))
    seen = {}
    for pane, following in zip(panes, [*panes[1:], None]):
        names = [n for n in re.findall(r"([\w-]+)-pane", pane[0]) if not n.endswith("-program") and "-" in n]
        year, program = names[0].split("-", 1)
        seen[names[0]] = seen.get(names[0], 0) + 1
        group = f"Semester {seen[names[0]]} {program}"
        for link, name in re.findall(r'<a href="([^"]+)"[^>]*class="curriculum-item[^>]*>(.*?)</a>',
                                     page[pane.end():following.start() if following else None], re.S):
            name = re.sub(r"<[^>]+>", "", name).strip()
            # Past entrance exams are listed by year in the last column.
            yield year, "Concours" if name.isdigit() else group, name, link


SITES = [("ESTIN Bib", "https://the-estin-bib.vercel.app/", bib),
         ("ESTIN Student", "https://estin-student.vercel.app/", student),
         ("Tresor ESI", "https://tresor.cse.club/", tresor),
         ("Octolib ESI-SBA", "https://www.octolib.org/", octolib)]


def main() -> None:
    entries = []
    for library, url, read in SITES:
        found, skipped = [], 0
        for year, group, name, link in read(url):
            folder = FOLDER.search(link)
            if not folder:
                skipped += 1
                print(f"  no folder: {year} {group} {name.strip()} {link}")
                continue
            entry = {"id": "~".join(filter(None, folder.groups())), "library": library, "year": year, "group": group.strip(),
                     "name": " ".join(html.unescape(name).split())}
            if entry not in found:
                found.append(entry)
        if len(found) < 20:
            raise SystemExit(f"{library}: only {len(found)} folders found; the site has probably changed.")
        print(f"{library}: {len(found)} folders, {skipped} without a folder")
        entries += found
    OUT.write_text("[\n" + ",\n".join(json.dumps(e, ensure_ascii=False) for e in entries) + "\n]\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
