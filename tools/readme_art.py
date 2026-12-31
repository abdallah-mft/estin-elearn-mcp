"""Draw docs/images for the READMEs with the website's own shapes.

uv run --with fonttools --with brotli python tools/readme_art.py

GitHub blocks fonts inside images, so all text becomes shapes.
"""

import re
import runpy
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).parents[1]
OUT = ROOT / "docs" / "images"
site = runpy.run_path(str(ROOT / "site" / "build.py"))
ORANGE, CREAM, INK, PEACH = "#F24C00", "#FFF4E4", "#2B0F04", "#FFB27A"
font = TTFont(ROOT / "site" / "public" / "fonts" / "DarkerGrotesque.woff2")
if "fvar" in font:
    font = instantiateVariableFont(font, {"wght": 700})
glyphs, letters, unit = font.getGlyphSet(), font.getBestCmap(), font["head"].unitsPerEm


def text(x: float, y: float, words: str, size: float, colour: str, anchor: str = "start") -> str:
    scale, at, shapes = size / unit, 0, []
    for character in words:
        glyph = glyphs[letters[ord(character)]]
        pen = SVGPathPen(glyphs, ntos=lambda n: f"{n:.0f}")
        glyph.draw(pen)
        if pen.getCommands():
            shapes.append(f'<path transform="translate({at:.0f})" d="{pen.getCommands()}"/>')
        at += glyph.width
    x -= {"start": 0, "middle": at * scale / 2, "end": at * scale}[anchor]
    return f'<g fill="{colour}" transform="translate({x:.1f} {y}) scale({scale:.4f} -{scale:.4f})">{"".join(shapes)}</g>'


def inner(svg: str) -> str:
    return re.sub(r"^<svg[^>]*>|</svg>$", "", svg)


def block(x: float, y: float, height: float, words: str, colour: str) -> str:
    """The headline's hand-cut letters."""
    scale, parts, at = height / 120, [], 0
    for part in words.split():
        drawing = site["word"](part)
        parts.append(f'<g transform="translate({at})">{inner(drawing)}</g>')
        at += float(re.search(r'viewBox="-3 -3 ([\d.]+)', drawing)[1]) + 34
    return f'<g fill="{colour}" transform="translate({x} {y}) scale({scale:.4f})">{"".join(parts)}</g>'


def art(x: float, y: float, scale: float, a: str, b: str, c: str, drawing: str) -> str:
    """A drawing with its main colour, its accent and its background."""
    for name, style in {
        "glass": f'fill="{b}"', "cutout": f'fill="{b}"', "accent": f'fill="{c}"',
        "front": f'fill="{b}" stroke="{a}" stroke-width="6" stroke-linejoin="round"',
        "gap": f'stroke="{b}" stroke-width="6" paint-order="stroke"',
        "face": f'fill="none" stroke="{c}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"',
        "arm": f'fill="none" stroke="{a}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"',
        "lens": f'fill="{b}" stroke="{c}" stroke-width="8"',
        "cable": f'fill="none" stroke="{a}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"',
        "lines": f'fill="none" stroke="{a}" stroke-width="5" stroke-linecap="round"',
    }.items():
        drawing = drawing.replace(f'class="{name}"', style)
    drawing = drawing.replace(' class="bot"', "")
    # A sheet of paper has its style on the group, but only its outline uses it.
    drawing = re.sub(r'<g class="paper"([^>]*)><path ', rf'<g\1><path fill="{c}" stroke="{a}" stroke-width="4" stroke-linejoin="round" ', drawing)
    return f'<g fill="{a}" transform="translate({x} {y}) scale({scale})">{drawing}</g>'


def save(name: str, width: int, height: int, label: str, body: str) -> None:
    path = OUT / f"{name}.svg"
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img"><title>{label}</title>{body}</svg>\n',
                    encoding="utf-8", newline="\n")
    print(path.name, path.stat().st_size)


def sheet(width: int, height: int, colour: str) -> str:
    """A background with slightly uneven, hand-cut edges."""
    return f'<path fill="{colour}" d="M6 9 {width * .4:.0f} 3 {width - 8} 7 {width - 3} {height * .6:.0f} {width - 7} {height - 5} {width * .55:.0f} {height - 9} 9 {height - 4} 3 {height * .45:.0f}Z"/>'


def banner() -> None:
    save("banner", 1280, 370, "Stop downloading from Elearn. Let your agent fetch.", sheet(1280, 370, ORANGE)
         + text(64, 88, "Stop downloading from Elearn.", 50, INK)
         + block(64, 114, 98, "LET YOUR", CREAM) + block(64, 228, 98, "AGENT FETCH", CREAM)
         + art(918, 118, 1.17, INK, ORANGE, CREAM, site["robot"](0, 180, 1)))


def agents() -> None:
    names = re.findall(r"<li>(.*?)<span>(.*?)</span></li>", site["AGENTS"])
    step = 1236 / len(names)
    body = f'<path fill="{INK}" d="M5 8 640 3 1275 7 1277 190 636 195 4 191Z"/>'
    for n, (icon, name) in enumerate(names):
        x = 22 + n * step
        size = float(re.search(r'viewBox="0 0 ([\d.]+)', icon)[1])
        body += (f'<path fill="{CREAM}" d="M{x + 7:.0f} 23 {x + step - 8:.0f} 20 {x + step - 6:.0f} 176 {x + 5:.0f} 178Z"/>'
                 f'<g fill="{INK}" fill-rule="evenodd" transform="translate({x + step / 2 - 32:.1f} 44) scale({64 / size:.4f})">{inner(icon)}</g>'
                 + text(x + step / 2, 152, name, 25, INK, "middle"))
    save("agents", 1280, 198, "Works with " + ", ".join(name for _, name in names), body)


def library() -> None:
    save("library", 1280, 330, "estin-library: past exams, solutions and lectures", sheet(1280, 330, INK)
         + text(64, 122, "Past exams, solutions", 80, CREAM) + text(64, 206, "and lectures.", 80, CREAM)
         + text(64, 268, "Four student libraries. No sign-in.", 40, PEACH)
         + art(815, 62, 1.08, CREAM, INK, ORANGE, inner(site["rooms"]["ask"])))


OUT.mkdir(parents=True, exist_ok=True)
for draw in (banner, agents, library):
    draw()
