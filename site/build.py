"""Build public/index.html: python site/build.py

The headline letters and drawings are original and live here as plain shapes.
"""
import re
from pathlib import Path

# Hand-cut block letters on a 120 px tall grid: (width, outline points, hole).
LETTERS = {
    "A": (104, "30,3 73,0 104,117 66,120 61,99 42,98 38,117 0,120", "M52 36 62 73 43 75Z"),
    "C": (96, "13,0 91,3 95,42 44,60 96,75 92,120 14,117 0,104 2,14", ""),
    "E": (92, "0,0 90,3 88,35 43,38 44,47 78,46 77,73 44,75 43,84 92,81 90,120 2,117", ""),
    "F": (90, "0,3 90,0 88,37 42,40 43,51 78,49 77,80 42,82 43,120 2,117", ""),
    "G": (98, "14,0 92,3 95,37 43,45 45,83 63,81 60,68 50,64 53,51 98,49 95,117 14,120 0,104 2,14", ""),
    "H": (96, "0,0 38,3 37,44 58,42 57,3 96,0 94,117 58,120 59,79 37,80 39,120 2,117", ""),
    "L": (89, "0,0 39,3 41,83 87,77 89,120 2,117", ""),
    "N": (96, "0,3 37,0 60,54 57,3 96,0 93,117 62,120 36,64 39,117 2,120", ""),
    "O": (96, "15,0 80,3 96,17 94,104 80,120 14,117 0,102 2,15", "M39 37 58 31 60 83 36 89Z"),
    "R": (98, "2,0 78,3 94,18 92,58 77,71 98,118 58,120 42,85 41,120 0,117", "M37 31 63 35 57 51 38 48Z"),
    "T": (92, "0,0 91,3 90,39 64,36 67,120 27,117 30,36 2,41", ""),
    "U": (96, "0,0 39,3 36,70 48,85 59,70 57,3 96,0 93,104 80,120 14,117 0,102", ""),
    "Y": (102, "0,3 40,0 51,36 63,2 102,0 72,70 71,120 32,117 33,72", ""),
}


def word(text: str) -> str:
    x, paths = 0, []
    for letter in text:
        width, points, hole = LETTERS[letter]
        paths.append(f'<path transform="translate({x})" fill-rule="evenodd" d="M{points.replace(" ", "L")}Z{hole}"/>')
        x += width + 11
    return f'<svg class="word" viewBox="-3 -3 {x - 5} 126" aria-hidden="true">{"".join(paths)}</svg>'


def sheet(x, y, w, h, tilt=0, lines=3) -> str:
    rows = "".join(f'<path d="M{x + 9} {y + 17 + i * 12}h{(w - 20) * (1 if i % 2 == 0 else .6):.0f}"/>' for i in range(lines))
    return (f'<g class="paper" transform="rotate({tilt} {x + w / 2} {y + h / 2})"><path d="M{x} {y + 1} {x + w - 12} {y} {x + w} {y + 12} {x + w - 1} {y + h} {x + 1} {y + h - 1}Z"/>'
            f'<g class="lines">{rows}</g></g>')


# The robot is the tool: its head is a terminal showing ">_", its tail is a plug (MCP).
HEAD = ('<path d="M92 14 214 9 219 90 95 94Z"/><path class="glass" d="M103 34 206 30 209 80 105 84Z"/>'
        '<circle class="cutout" cx="106" cy="23" r="4"/><circle class="cutout" cx="119" cy="22" r="4"/><circle class="cutout" cx="132" cy="22" r="4"/>'
        '<path class="face" d="M131 45l17 12-16 12M164 71l24-1"/>')
WHEEL = '<circle class="gap" cx="154" cy="156" r="24"/><circle class="cutout" cx="154" cy="156" r="9"/>'
TORSO = '<path d="M144 90h21v13h-21Z"/><path d="M114 101 194 98 186 138 123 140Z"/>'
BADGE = '<path class="accent" d="M132 111 176 109 174 119 134 121Z"/>'


def plug(x, y, turn=0) -> str:
    return (f'<g transform="translate({x} {y}) rotate({turn})"><path d="M0-12 20-15 27-7 27 8 20 15 0 12Z"/><path d="M26-9h13v5H26ZM26 4h13v5H26Z"/></g>')


def robot(x: float, y: float, scale: float = 1, pose: str = "carry", tail: bool = True) -> str:
    """260 x 180, standing on y. Poses: carry (brings a file), search (magnifier), away (back turned)."""
    # Cable on the left, arm on the right, nothing crossing the body.
    cable = '<path class="cable" d="M118 117C94 117 98 136 74 135"/>' + plug(76, 135, 180) if tail else ""
    front = {
        "carry": sheet(228, 44, 50, 72) + '<path class="arm" d="M190 113 220 123"/><path d="M215 118 284 115 284 124 216 128Z"/>',
        "search": '<path class="arm" d="M190 113 222 121 237 103"/><circle class="lens" cx="251" cy="84" r="21"/>',
        "away": "",
    }[pose]
    head, badge = HEAD, BADGE
    if pose == "away":
        badge = ""
        head = '<path d="M92 14 214 9 219 90 95 94Z"/><path class="vents" d="M126 38 184 36M127 52 185 50M127 66 186 64"/>'
    return (f'<g transform="translate({x} {y - 180 * scale:.1f}) scale({scale})">'
            f'<g class="bot">{cable}{TORSO}{badge}{WHEEL}{head}{front}</g></g>')


def window(x, y, w, h, body="") -> str:
    dots = "".join(f'<circle class="cutout" cx="{x + 17 + i * 15}" cy="{y + 14}" r="4.5"/>' for i in range(3))
    return (f'<path d="M{x} {y + 3} {x + w - 2} {y} {x + w + 2} {y + h - 2} {x + 3} {y + h}Z"/>{dots}'
            f'<path class="glass" d="M{x + 9} {y + 29} {x + w - 9} {y + 27} {x + w - 7} {y + h - 11} {x + 11} {y + h - 9}Z"/>{body}')


def folder(x, y, w, h) -> str:
    return (f'<path d="M{x} {y + 2} {x + w * .4:.0f} {y} {x + w * .48:.0f} {y + 15} {x + w - 3} {y + 13} {x + w} {y + h} {x + 2} {y + h}Z"/>'
            f'<path class="front" d="M{x - 5} {y + 31} {x + w + 6} {y + 28} {x + w} {y + h + 1} {x + 1} {y + h + 2}Z"/>')


def scene(w: int, h: int, body: str, extra: str = "") -> str:
    return f'<svg class="scene{extra}" viewBox="0 0 {w} {h}" aria-hidden="true">{body}</svg>'


def ground(w: int, y: int) -> str:
    return f'<path class="cable" d="M4 {y}q{w * .25:.0f}-5 {w * .5:.0f} 0t{w * .5 - 8:.0f} 0"/>'


PROMPT_MARK = '<path class="cable" d="M{x} {y}l13 11-13 11"/>'
SPEED = '<path class="cable" d="M8 {a}h44M26 {b}h34M2 {c}h40"/>'
runner = scene(420, 196, SPEED.format(a=96, b=122, c=148) + robot(100, 191, 1.02), " runner")
rooms = {
    "paste": scene(480, 210, window(20, 18, 236, 172, PROMPT_MARK.format(x=46, y=66) +
        '<path class="lines" d="M76 78h140M46 108h176M46 126h150M46 144h170"/><path class="accent" d="M46 158h13v15h-13Z"/>')
        + '<path class="cable" d="M258 128c34 0 26-46 62-46h18"/><path d="M336 60 366 57 376 70 377 95 366 107 336 105Z"/><path d="M375 68h20v9h-20ZM375 88h20v9h-20Z"/>'
        '<path class="accent" d="M410 44 460 41 463 122 412 124Z"/><path d="M420 67h16v11h-16ZM420 87h16v11h-16Z"/>'),
    "sign": scene(400, 220, robot(-24, 213, .98, "away") + window(206, 26, 186, 150,
        '<path class="cable" d="M279 106V95a20 20 0 0 1 40 0v11"/><path class="accent" d="M264 104 334 102 336 148 266 150Z"/><path d="M295 117h10l4 21h-18Z"/>') + ground(400, 214)),
    "ask": scene(400, 220, robot(-46, 214, 1.06, "search", tail=False) + folder(262, 150, 118, 60) + folder(272, 94, 104, 54) + folder(266, 40, 110, 52) + ground(400, 215)),
    "land": scene(620, 220, SPEED.format(a=108, b=136, c=164) + robot(110, 213, 1.05)
        + sheet(470, 40, 54, 80, -8) + sheet(522, 34, 54, 84, 7) + folder(446, 92, 158, 116) + ground(620, 215)),
}

PACKAGE = "https://github.com/abdallah-mft/estin-elearn-mcp/releases/latest/download/estin-elearn.tar.gz"
REPO = "https://github.com/abdallah-mft/estin-elearn-mcp"
PORTFOLIO = "https://abdallah-mft.github.io/Portfolio/"
ESTIN_MCP = "https://estin-mcp.w-meftah.workers.dev"
LIBRARY = PACKAGE.replace("estin-elearn.tar.gz", "estin-library.tar.gz")
LIBRARY_PROMPT = f"""Set up "estin-library" on this computer. It finds, reads and downloads past exams and lectures from public student libraries. It needs no sign-in. Source code: {REPO}

Do these steps in order. If one fails, show me the error and help me fix it. If I already have "estin-elearn", leave it as it is: this is a separate tool.

1. Run: uv --version
   If uv is missing, install it with the official instructions: https://docs.astral.sh/uv/getting-started/installation/
2. Run: uv tool install "estin-library @ {LIBRARY}"
   If "estin-library" is not found afterwards, run "uv tool update-shell" and use the full path from "uv tool dir --bin".
3. Run: estin-library setup NAME
   NAME is the app you are: antigravity, claude-code, claude-desktop, codex, cursor, gemini, opencode or vscode.
   If you are another app, run "estin-library setup" and add the JSON it prints to your MCP settings.
4. Run: estin-library search algebre --year 1CP
   Show me the result, then tell me to restart you.

Never guess a link: use the ones the tool gives you."""
PROMPT = f"""Set up "estin-elearn" on this computer. It lets you read my ESTIN Moodle courses, files, assignments and deadlines, and download files. It is read-only. Source code: {REPO}

Do these steps in order. If one fails, show me the error and help me fix it.

1. Run: uv --version
   If uv is missing, install it with the official instructions: https://docs.astral.sh/uv/getting-started/installation/
2. Run: uv tool install "estin-elearn @ {PACKAGE}"
   If it is already installed, run "estin-elearn update" instead. If that command does not exist, close other agents that use it and add --reinstall to the install command.
   If "estin-elearn" is not found afterwards, run "uv tool update-shell" and use the full path from "uv tool dir --bin".
3. Tell me that my browser will open and that I must sign in with my @estin.dz Google account. Then run: estin-elearn login
   It waits up to 5 minutes for me, so run it in the background if your commands have a shorter limit.
   If it fails, ask me to run "estin-elearn login --manual" myself in a terminal.
4. Run: estin-elearn setup NAME
   NAME is the app you are: antigravity, claude-code, claude-desktop, codex, cursor, gemini, opencode or vscode.
   If you are another app, run "estin-elearn setup" and add the JSON it prints to your MCP settings.
5. Run: estin-elearn courses
   Show me my courses, then tell me to restart you.
   Before the restart you can already use the commands: search, download and open. See estin-elearn --help.

My courses are only on https://elearn.estin.dz. Never guess a link: use the ones the tool gives you, or its open command.
Never ask for my password. Never open or print the file .estin-elearn/auth.json, and never ask me to paste a sign-in link into this chat."""


def logo(name: str) -> str:
    """Inline a logo in the current text colour."""
    svg = (Path(__file__).parent / "logos" / f"{name}.svg").read_text(encoding="utf-8")
    box = re.search(r'viewBox="([^"]+)"', svg)[1]
    shapes = "".join(re.sub(r' fill="[^"]*"', "", tag) for tag in re.findall(r"<path[^>]*>", svg)).replace("/>", ">").replace(">", "/>")
    return f'<svg class="logo" viewBox="{box}" fill-rule="evenodd" aria-hidden="true">{shapes}</svg>'


def logos(items: list) -> str:
    return "".join(f"<li>{logo(name)}<span>{label}</span></li>" for name, label in items)


AGENTS = logos([("claudecode", "Claude Code"), ("claude", "Claude Desktop"), ("codex", "Codex"), ("cursor", "Cursor"),
                ("antigravity", "Antigravity"), ("opencode", "OpenCode"), ("vscode", "VS Code")])
SYSTEMS = logos([("windows", "Windows"), ("apple", "macOS"), ("linux", "Linux")])


def command(label: str, text: str, ident: str) -> str:
    return (f'<div class="cmd"><span class="cmd-label">{label}</span><code id="{ident}" tabindex="0">{text}</code>'
            f'<button class="btn small" type="button" data-copy="{ident}" aria-label="Copy: {label}">Copy</button></div>')


ICONS = {
    "Portfolio": '<path d="M2 8 30 7 30 28 3 28Z"/><path d="M11 8V3h10v5" class="o"/><path class="k" d="M3 16 13 18v-3h6v3l11-2v3l-11 2v2h-6v-2L3 19Z"/>',
    "GitHub": '<path class="o" d="M9 9v14M23 12c0 7-14 4-14 10"/><circle cx="9" cy="6" r="5"/><circle cx="9" cy="26" r="5"/><circle cx="23" cy="9" r="5"/>',
    "estin-mcp": '<path d="M2 5 15 8 15 29 2 26ZM17 8 30 5 30 26 17 29Z"/><path class="k" d="M5 11 12 12.6v3L5 14ZM5 17 12 18.6v3L5 20ZM20 12.6 27 11v3l-7 1.6ZM20 18.6 27 17v3l-7 1.6Z"/>',
    "Report a problem": '<path d="M2 4 30 3 29 23 17 23 9 30 10 23 3 23Z"/><path class="k" d="M14 7h4l-1 8h-2ZM14 17h4v3h-4Z"/>',
    "MIT License": '<path d="M5 2 21 2 27 8 27 30 5 30Z"/><path class="k" d="M9 9h9v3H9ZM9 15h14v3H9Z"/><circle class="k" cx="20" cy="24" r="3"/>',
}
LINKS = {"Portfolio": PORTFOLIO, "GitHub": REPO, "estin-mcp": ESTIN_MCP, "Report a problem": REPO + "/issues", "MIT License": REPO + "/blob/main/LICENSE"}
FOOTER = "".join(f'<li><a href="{LINKS[name]}"><svg viewBox="0 0 32 32" aria-hidden="true">{icon}</svg>{name}</a></li>' for name, icon in ICONS.items())



def row(ident: str, text: str, result: str) -> str:
    return (f'<div class="row {ident}"><p><b>&gt;</b> <code>{text}</code></p><p class="ok"><svg viewBox="0 0 40 40" aria-hidden="true">'
            f'<path d="M7 21l9 10L33 9"/></svg>{result}</p></div>')


BAR = '<div class="bar"><i></i><i></i><i></i>{}</div>'
FOLD = '<svg class="scene {}" viewBox="-10 -4 260 190" aria-hidden="true">{}</svg>'
# The animated demo. demo.js shows it and hides the plain steps from view; screen readers and browsers without JavaScript keep them.
DEMO = f"""<div id="demo" class="demo" role="group" aria-label="Animated demo" hidden>
      <div class="demo-top">
        <ol class="steps-nav"><li><button type="button">1. Copy</button></li><li><button type="button">2. Paste</button></li><li><button type="button">3. Sign in</button></li><li><button type="button">4. Ask</button></li></ol>
        <div class="controls"><button class="pause" type="button"><svg viewBox="0 0 30 30" aria-hidden="true"><path class="bars-icon" d="M6 4 13 3 13 27 6 26ZM18 3 25 4 24 27 18 26Z"/><path class="play-icon" d="M6 3 27 15 7 27Z"/></svg><span>Pause</span></button><button class="sound" type="button" aria-pressed="false"><svg viewBox="0 0 34 30" aria-hidden="true"><path d="M1 10 8 9 17 2 18 28 8 21 1 21Z"/><path class="waves" d="M23 10q4 5 0 10M27 5q8 10 0 20"/><path class="mute" d="M23 10l9 10M32 10l-9 10"/></svg><span>Sound off</span></button></div>
      </div>
      <div class="stage cut" data-tone="cream" aria-hidden="true">
        <div class="side"><p class="say"></p><div class="bot-box">{scene(262, 182, robot(-30, 180, 1), " front-view")}{scene(262, 182, robot(-30, 180, 1, "away"), " back-view")}</div></div>
        <div class="screen">
          <div class="pane p-copy"><h3>Paste this to your agent</h3><span class="btn main do-copy">Copy the message</span><svg class="scene fake" viewBox="0 0 600 170" aria-hidden="true"><path class="lines" d="M24 32h500M24 62h420M24 92h540M24 122h470M24 152h250"/></svg></div>
          <div class="pane p-agent win">{BAR.format("Your agent")}<div class="in"><p class="prompt"><b>&gt;</b> <span class="caret"></span><span class="pasted">pasted message</span></p>
            {row("r1", "uv tool install estin-elearn", "Installed")}{row("r2", "estin-elearn login", "Signed in")}{row("r3", "estin-elearn setup opencode", "Connected")}
            <div class="menu"><span>Copy</span><span class="do-paste">Paste</span><span>Select all</span></div></div></div>
          <div class="pane p-web win">{BAR.format('<span class="addr">Google sign-in, demo</span>')}<div class="in">
            <div class="view v-account"><h3>Choose an account</h3><div class="do-account"><svg viewBox="0 0 60 60" aria-hidden="true"><circle class="disc" cx="30" cy="30" r="30"/><circle cx="30" cy="23" r="10"/><path d="M11 53c3-24 35-24 38 0a30 30 0 0 1-38 0Z"/></svg><span>You<em>you@estin.dz</em></span></div></div>
            <div class="view v-open"><h3>Open ESTIN Elearn?</h3><p>Your browser hands the sign-in back to the tool.</p><div class="pair"><span>Cancel</span><span class="do-open">Open link</span></div></div>
            <div class="view v-done"><svg viewBox="0 0 40 40" aria-hidden="true"><path pathLength="1" d="M7 21l9 10L33 9"/></svg><h3>Signed in</h3></div></div></div>
          <div class="pane p-ask">
            <div class="asks"><span data-answer="files">Download the Cloud course</span><span data-answer="due">What is due this week?</span><span data-answer="sum">Summarize chapter 2</span></div>
            <div class="results">
              <div class="result files">{FOLD.format("fold", '<path d="M0 2 96 0 115 18 237 16 240 180 2 180Z"/>')}{FOLD.format("fold fold-front", '<path class="front" d="M-6 58 247 54 240 181 2 182Z"/><text x="120" y="114">Downloads</text><text class="sub" x="120" y="146">Cloud Computing</text>')}</div>
              <div class="result due"><div class="cal"><b>THU</b><strong>7</strong></div><div><h3>Mini-project</h3><p>Cloud Computing</p><p class="todo">Not submitted yet</p></div></div>
              <div class="result sum"><svg class="scene" viewBox="0 0 560 250" aria-hidden="true"><path class="page" d="M4 5 170 4 206 40 205 246 5 245Z"/><path class="lines" d="M32 54h110M32 82h146M32 110h146M32 138h96M32 166h146M32 194h130"/><path class="cable" d="M236 125h52M274 109l16 16-16 16"/><g class="pt"><circle cx="330" cy="60" r="9"/><path class="cable" d="M358 60h190"/></g><g class="pt"><circle cx="330" cy="125" r="9"/><path class="cable" d="M358 125h140"/></g><g class="pt"><circle cx="330" cy="190" r="9"/><path class="cable" d="M358 190h170"/></g></svg></div>
            </div>
          </div>
        </div>
        <svg class="hint" viewBox="0 0 60 76" aria-hidden="true"><path d="M5 4 53 45 32 47 44 69 32 74 21 52 6 65Z"/></svg>
        <svg class="scene sheet-model" viewBox="0 0 150 190" aria-hidden="true"><g class="paper"><path d="M4 5 118 4 146 32 145 186 5 185Z"/><g class="lines"><path d="M22 44h92M22 68h58M22 92h92M22 116h58"/></g></g><text x="75" y="164">PDF</text></svg>
      </div>
      <p class="fine">This is only a demo. <a href="#message-title">Copy the real message</a> at the top of the page.</p>
    </div>"""

HTML = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ESTIN e-learning for your AI agent</title>
<meta name="description" content="Copy one message. Your AI agent then lists your ESTIN courses and downloads the files. Unofficial, free, made by a student.">
<meta name="theme-color" content="#F24C00">
<link rel="icon" href="icon.svg" type="image/svg+xml">
<link rel="preload" href="fonts/DarkerGrotesque.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="style.css">
<script src="theme.js"></script>
<script src="copy.js" defer></script>
<script src="demo.js" defer></script>
</head>
<body>
<svg class="defs" aria-hidden="true"><filter id="cut" x="-3%" y="-3%" width="106%" height="106%"><feTurbulence type="fractalNoise" baseFrequency=".022" numOctaves="2" seed="7"/><feDisplacementMap in="SourceGraphic" scale="5"/></filter></svg>
<header class="hero">
  <div class="wrap">
    <button class="theme" type="button" data-usual="Orange" hidden><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><path d="M12 2.5a9.5 9.5 0 0 1 0 19Z"/></svg><b class="sr">Colors: </b><span>White</span></button>
    <h1><span class="kicker">Stop downloading from Elearn.</span><span class="sr">Let your agent fetch.</span><span class="line">{word("LET")}{word("YOUR")}{word("AGENT")}</span><span class="line">{word("FETCH")}{runner}</span></h1>
    <div class="hero-grid">
      <div class="pitch">
        <p class="lead">Your AI agent can read your ESTIN courses, fetch the files and tell you what is due. Setup is one message.</p>
        <p class="free">100% free and open source. <a href="{REPO}">See the code on GitHub</a></p>
        <div class="term"><p>In your terminal</p><pre>&gt; estin-elearn courses
&gt; estin-elearn search cloud chapter
&gt; estin-elearn deadlines</pre></div>
        <p class="both">A command line tool for you. An MCP server for your agent.</p>
      </div>
      <section class="note cut" aria-labelledby="message-title">
        <h2 id="message-title">Paste this to your agent</h2>
        <button class="btn main" type="button" data-copy="prompt">Copy the message</button>
        <p class="status" role="status"></p>
        <pre id="prompt" tabindex="0" aria-label="Message for your agent">{PROMPT.replace("&", "&amp;").replace("<", "&lt;")}</pre>
        <p class="fine">Use an agent on your computer. On the claude.ai or ChatGPT website, use <a href="{ESTIN_MCP}">estin-mcp</a>.</p>
      </section>
    </div>
    <section class="plugs" aria-labelledby="plugs">
      <h2 id="plugs">Plugs into your agent</h2>
      <div class="strip"><svg class="lead-in" viewBox="0 0 120 120" aria-hidden="true"><path class="cable" d="M4 104C44 108 22 60 62 60"/>{plug(62, 60)}</svg><ul class="sockets">{AGENTS}</ul></div>
      <div class="systems"><p>Runs on</p><ul>{SYSTEMS}</ul><p class="other">Another MCP agent? <a href="#hand">Add it by hand.</a></p></div>
    </section>
  </div>
</header>
<main>
  <section class="wrap how" aria-labelledby="how">
    <h2 id="how">What happens next</h2>
    {DEMO}
    <ol class="steps">
      <li class="step cut paste"><h3>1. You paste it</h3><p>Your agent installs the tool.</p>{rooms["paste"]}</li>
      <li class="step cut sign"><h3>2. You sign in</h3><p>With Google, in your browser. The agent never sees your password.</p>{rooms["sign"]}</li>
      <li class="step cut ask"><h3>3. You ask</h3><p>It searches your files, assignments and deadlines.</p>{rooms["ask"]}</li>
      <li class="step cut land"><h3>4. Files land in Downloads</h3><p>One folder per course: PDF, slides, videos, everything.</p>{rooms["land"]}</li>
    </ol>
  </section>
  <section class="wrap talk" aria-labelledby="say">
    <h2 id="say">Then just talk to it</h2>
    <ul>
      <li class="cut">What is due this week?</li>
      <li class="cut">Download all the Cloud Computing lectures.</li>
      <li class="cut" lang="fr">Télécharge les fichiers de Data Analysis et fais-moi un résumé.</li>
    </ul>
  </section>
  <section class="wrap shelf" aria-labelledby="shelf">
    <h2 id="shelf">Want past exams too?</h2>
    <p>Add <b>estin-library</b>, a second tool. It searches four libraries made by students: <a href="https://the-estin-bib.vercel.app/">ESTIN Bib</a>, <a href="https://estin-student.vercel.app/">ESTIN Student</a>, <a href="https://tresor.cse.club/">Tresor ESI</a> and <a href="https://www.octolib.org/">Octolib</a>. No sign-in, and it works with or without the first one.</p>
    <button class="btn main" type="button" data-copy="prompt-library">Copy the library message</button>
    <p class="status" role="status"></p>
    <pre id="prompt-library" tabindex="0" aria-label="Library message for your agent">{LIBRARY_PROMPT.replace("&", "&amp;").replace("<", "&lt;")}</pre>
  </section>
  <section class="hand" aria-labelledby="hand">
    <div class="wrap">
      <h2 id="hand">Or do it by hand</h2>
      <p>Open a terminal and run these in order.</p>
      <div class="pick">
        <label>My computer<select id="os"><option value="win">Windows</option><option value="unix">macOS or Linux</option></select></label>
        <label>My agent<select id="agent"><option value="claude-code">Claude Code</option><option value="antigravity">Antigravity</option><option value="claude-desktop">Claude Desktop</option><option value="codex">Codex</option><option value="cursor">Cursor</option><option value="gemini">Gemini CLI</option><option value="opencode">OpenCode</option><option value="vscode">VS Code</option><option value="">Another one</option></select></label>
      </div>
      {command("Install uv, then open a new terminal", "winget install --id astral-sh.uv -e", "c1")}
      {command("Install the tool", f'uv tool install "estin-elearn @ {PACKAGE}"', "c2")}
      {command("Sign in with your @estin.dz account", "estin-elearn login", "c3")}
      {command("Connect your agent, then restart it", "estin-elearn setup claude-code", "c4")}
      <p class="status" role="status"></p>
    </div>
  </section>
  <section class="wrap facts" aria-labelledby="know">
    <h2 id="know">Good to know</h2>
    <dl>
      <div><dt>Is my account safe?</dt><dd>Your login stays on your computer, in <code>.estin-elearn/auth.json</code>. Never share that file. The code is <a href="{REPO}">open to read</a>.</dd></div>
      <div><dt>Can the AI company see my files?</dt><dd>If you ask an agent to read a file, its provider may receive the content. Downloading alone does not send it.</dd></div>
      <div><dt>How do I update it?</dt><dd>Ask your agent to update estin-elearn, or run <code>estin-elearn update</code>. Then restart the agent.</dd></div>
      <div><dt>Sign-in does nothing?</dt><dd>Run <code>estin-elearn login --manual</code> in a terminal and follow the three lines it prints. Never paste that link into a chat.</dd></div>
      <div><dt>Can I share what I download?</dt><dd>The lectures belong to your teachers. Share this tool, not their files.</dd></div>
    </dl>
  </section>
</main>
<footer><ul class="wrap">{FOOTER}</ul></footer>
</body>
</html>
"""
public = Path(__file__).parent / "public"
(public / "index.html").write_text(HTML, encoding="utf-8", newline="\n")
(public / "icon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><path d="M3 6 60 3 62 60 4 62Z" fill="#2B0F04"/><path d="M10 20 54 18 55 53 11 55Z" fill="#F24C00"/><path d="M19 28l11 9-10 9M35 47h12" fill="none" stroke="#FFF4E4" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></svg>\n', encoding="utf-8", newline="\n")
(public / "404.html").write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Page not found</title><link rel="stylesheet" href="/style.css"><script src="/theme.js"></script><body class="lost"><div class="wrap"><h1>This page does not exist.</h1><p><a href="/">Go to the setup page</a></p></div></body></html>\n', encoding="utf-8", newline="\n")
(public / "signed-in.html").write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex"><title>Done, you are connected</title><link rel="icon" href="/icon.svg"><link rel="stylesheet" href="/style.css"><script src="/theme.js"></script><body class="lost done"><main class="wrap"><h1>Done. You are connected.</h1><p>Close this tab, and the Elearn tab that is still loading. It has finished, even if it keeps spinning.</p><p>Then go back to your agent.</p>' + scene(400, 220, robot(60, 213, .98, "carry") + ground(400, 215)) + '</main></body></html>\n', encoding="utf-8", newline="\n")
