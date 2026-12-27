"""Build public/index.html: python site/build.py

The headline letters and drawings are original and live here as plain shapes.
"""
from pathlib import Path

DROP = "M{x} {y}c4 17 14 25 14 38a14 14 0 1 1-28 0c0-13 10-21 14-38Z"
# Hand-cut block letters on a 120 px tall grid: (width, outline points, holes).
LETTERS = {
    "S": (96, "4,3 92,0 96,35 42,42 97,52 93,116 2,120 0,83 55,77 0,65", ""),
    "T": (92, "0,0 91,3 90,39 64,36 67,120 27,117 30,36 2,41", ""),
    "O": (96, "15,0 80,3 96,17 94,104 80,120 14,117 0,102 2,15", DROP.format(x=48, y=32)),
    "P": (94, "2,0 78,3 94,18 92,67 77,82 39,80 41,120 0,117", "M30 42c13-3 19-13 29-13a12 12 0 1 1 0 25c-10 0-16-9-29-12Z"),
    "C": (96, "13,0 91,3 95,42 44,60 96,75 92,120 14,117 0,104 2,14", ""),
    "L": (89, "0,0 39,3 41,83 87,77 89,120 2,117", ""),
    "I": (41, "0,3 38,0 41,117 2,120", ""),
    "K": (101, "0,0 37,3 36,42 57,0 98,3 74,56 101,120 60,117 38,75 41,120 2,117", ""),
    "N": (96, "0,3 37,0 60,54 57,3 96,0 93,117 62,120 36,64 39,117 2,120", ""),
    "G": (98, "14,0 92,3 95,37 43,45 45,83 63,81 60,68 50,64 53,51 98,49 95,117 14,120 0,104 2,14", ""),
    "J": (90, "38,0 90,3 88,104 75,120 11,117 0,103 3,66 33,78 50,80 51,38 36,35", ""),
    "U": (96, "0,0 39,3 36,70 48,85 59,70 57,3 96,0 93,104 80,120 14,117 0,102", ""),
    "A": (104, "30,3 73,0 104,117 66,120 61,99 42,98 38,117 0,120", "M51 34c3 13 10 19 10 29a10 10 0 1 1-20 0c0-10 7-16 10-29Z"),
}


def word(text: str) -> str:
    x, paths = 0, []
    for letter in text:
        width, points, hole = LETTERS[letter]
        paths.append(f'<path transform="translate({x})" fill-rule="evenodd" d="M{points.replace(" ", "L")}Z{hole}"/>')
        x += width + 11
    return f'<svg class="word" viewBox="-3 -3 {x - 5} 126" aria-hidden="true">{"".join(paths)}</svg>'


def robot(x: float, y: float, scale: float = 1, eyes: str = "open", arms: str = "down", flip: bool = False) -> str:
    """A 100 x 160 figure standing on y. It carries an orange, for the colour of the site."""
    look = {"open": '<circle cx="39" cy="45" r="5"/><circle cx="61" cy="45" r="5"/><path class="l" d="M43 57q7 4 14 0"/>',
            "shut": '<path class="l" d="M33 47q6-7 12 0M55 47q6-7 12 0M44 57h12"/>'}[eyes]
    arm = {"down": '<path class="b" d="M23 88 13 112M77 88 87 112"/><circle cx="12" cy="116" r="6"/><circle cx="88" cy="116" r="6"/>',
           "out": '<path class="b" d="M23 88 13 112M77 90 101 84"/><circle cx="12" cy="116" r="6"/><circle cx="106" cy="83" r="6"/>',
           "up": '<path class="b" d="M23 90 6 70M77 90 94 70"/><circle cx="4" cy="66" r="6"/><circle cx="96" cy="66" r="6"/>'}[arms]
    side = f"scale({-scale} {scale}) translate(-100 0)" if flip else f"scale({scale})"
    return (f'<g class="bot" transform="translate({x} {y - 160 * scale:.1f}) {side}">'
            f'<path class="b" d="M50 24V12"/><circle cx="50" cy="8" r="6"/><rect x="13" y="37" width="10" height="21" rx="4"/>'
            f'<rect x="77" y="37" width="10" height="21" rx="4"/><path d="M27 23 74 21 79 28 77 69 72 74 27 73 21 67 23 28Z"/>'
            f'<path class="face" d="M31 33 70 31 69 64 32 65Z"/>{look}{arm}'
            f'<path d="M27 79 74 78 71 126 30 127Z"/><path d="M33 124h13v23H33ZM55 124h13v23H55Z"/><path d="M27 146l20-1 1 14H25ZM54 145l20 1 2 13H54Z"/>'
            f'<circle class="fruit" cx="50" cy="103" r="12"/><path class="leaf" d="M50 92q2-9 12-9-1 9-12 9Z"/></g>')


def lamp(x: int) -> str:
    return f'<g class="accent"><path d="M{x - 2} 0h5v16h-5Z"/><path d="M{x - 8} 15 {x + 9} 14 {x + 17} 36 {x - 16} 37Z"/></g>'


def sheet(x, y, w, h, cls="paper", lines=4) -> str:
    rows = "".join(f'<path d="M{x + 9} {y + 16 + i * 13}h{(w - 20) * (1 if i % 2 == 0 else .65):.0f}"/>' for i in range(lines))
    return (f'<g class="{cls}"><path d="M{x} {y + 1} {x + w - 13} {y} {x + w} {y + 13} {x + w - 1} {y + h} {x + 1} {y + h - 1}Z"/>'
            f'<g class="lines">{rows}</g></g>')


def scene(w: int, h: int, body: str, extra: str = "") -> str:
    return f'<svg class="scene{extra}" viewBox="0 0 {w} {h}" aria-hidden="true">{body}</svg>'


FLOOR = '<path class="floor" d="M6 {y}q90-4 180 0t{w} 0"/>'
hero = scene(430, 270, lamp(360) +
    '<g class="desk"><path d="M196 184 424 181 425 196 195 198Z"/><path d="M216 196h13v66h-13ZM394 195h13v67h-13Z"/></g>'
    '<g class="screen"><path d="M232 70 402 67 405 164 230 166Z"/><path class="glass" d="M244 82 391 79 393 153 243 155Z"/>'
    '<path d="M300 165h34l5 19h-44Z"/></g><g class="code"><path d="M256 98h66M256 114h106M256 130h48M314 130h54"/></g>'
    + robot(48, 262, 1.35, arms="out") + '<g class="hop">' + sheet(150, 78, 62, 76) + "</g>" + FLOOR.format(y=264, w=240))

books, x = "", 176
for row in range(3):
    x = 176
    for i, bw in enumerate([13, 10, 16, 11, 14, 10, 15, 12, 13, 11]):
        bh = 30 + (i * 7 + row * 5) % 12
        books += f'<path class="{"accent" if (i + row * 3) % 4 == 1 else "book"}" d="M{x} {76 + row * 51 - bh + 8}h{bw}v{bh}h-{bw}Z"/>'
        x += bw + 2
rooms = {
    "paste": scene(340, 214, lamp(300) + robot(150, 206, 1.05, arms="up", flip=True) + sheet(226, 74, 56, 70) +
        '<g class="bubble"><path d="M16 44 128 41 130 97 74 98 80 118 53 99 15 98Z"/><path class="lines" d="M31 60h82M31 74h56"/></g>'
        + FLOOR.format(y=208, w=148)),
    "sign": scene(340, 214, lamp(300) + robot(34, 206, 1.05, eyes="shut") +
        '<g class="screen"><path d="M168 66 316 63 319 162 166 164Z"/><path class="glass" d="M180 78 304 75 306 150 179 152Z"/><path d="M150 166 334 164 338 178 146 179Z"/></g>'
        '<g class="lock"><path class="b" d="M228 108V97a14 14 0 0 1 28 0v11"/><path class="accent" d="M218 107 266 106 267 140 217 141Z"/></g>'
        '<path class="floor" d="M150 182v22M332 182v22"/>' + FLOOR.format(y=208, w=148)),
    "find": scene(340, 214, lamp(130) + '<path class="shelf" d="M164 34 330 31 332 204 163 205ZM174 43v41h147V42ZM174 94v41h148V94ZM174 145v41h148v-41Z" fill-rule="evenodd"/>'
        + books + robot(28, 206, 1.05, arms="out") + sheet(138, 98, 34, 44, lines=2) + FLOOR.format(y=208, w=148)),
}
boxes = "".join(f'<g class="{"box accent" if i % 3 == 1 else "box"}"><path d="M{x} {96 - (i * 11) % 24} {x + 62} {95 - (i * 11) % 24} {x + 63} 146 {x - 1} 147Z"/>'
                f'<path class="tape" d="M{x + 26} {96 - (i * 11) % 24}h11v16h-11Z"/></g>' for i, x in enumerate(range(176, 640, 84)))
wheels = "".join(f'<circle class="wheel" cx="{x}" cy="164" r="8"/>' for x in range(172, 690, 40))
rooms["land"] = scene(1000, 200, lamp(120) + robot(34, 192, .98, arms="out") + boxes +
    f'<path class="belt" d="M160 149 690 147q16 16 0 33L160 181q-15-16 0-32Z"/>{wheels}'
    '<g class="folder"><path d="M738 62 812 59 830 78 962 76 966 186 736 188Z"/><path class="front" d="M722 98 976 95 964 188 738 190Z"/></g>'
    '<path class="arrow" d="M778 122h52v-14l36 30-36 30v-15h-52Z" transform="translate(28 4)"/>' + FLOOR.format(y=194, w=808), " wide")

ZIP = "https://github.com/abdallah-mft/estin-elearn-mcp/archive/refs/heads/main.zip"
REPO = "https://github.com/abdallah-mft/estin-elearn-mcp"
PORTFOLIO = "https://abdallah-mft.github.io/Portfolio/"
PROMPT = f"""Set up "estin-elearn" on this computer. It lets you list my ESTIN Moodle courses and download their files. Source code: {REPO}

Do these steps in order. If one fails, show me the error and help me fix it.

1. Run: uv --version
   If uv is missing, install it with the official instructions: https://docs.astral.sh/uv/getting-started/installation/
2. Run: uv tool install "estin-elearn @ {ZIP}"
   If "estin-elearn" is not found afterwards, run "uv tool update-shell" and use the full path from "uv tool dir --bin".
3. Tell me that my browser will open and that I must sign in with my @estin.dz Google account. Then run: estin-elearn login
   It waits up to 5 minutes for me, so run it in the background if your commands have a shorter limit.
   If it fails, ask me to run "estin-elearn login --manual" myself in a terminal.
4. Run: estin-elearn setup NAME
   NAME is the app you are: claude-code, claude-desktop, codex, cursor, gemini, opencode or vscode.
   If you are another app, run "estin-elearn setup" and add the JSON it prints to your MCP settings.
5. Run: estin-elearn courses
   Show me my courses, then tell me to restart you.

Never ask for my password. Never open or print the file .estin-elearn/auth.json, and never ask me to paste a sign-in link into this chat."""


def command(label: str, text: str, ident: str) -> str:
    return (f'<div class="cmd"><span class="cmd-label">{label}</span><code id="{ident}" tabindex="0">{text}</code>'
            f'<button class="btn small" type="button" data-copy="{ident}" aria-label="Copy: {label}">Copy</button></div>')


HTML = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ESTIN e-learning for your AI agent</title>
<meta name="description" content="Copy one message. Your AI agent then lists your ESTIN courses and downloads the files. Unofficial, free, made by a student.">
<meta name="theme-color" content="#F24C00">
<link rel="icon" href="icon.svg" type="image/svg+xml">
<link rel="preload" href="fonts/Grenze.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="style.css">
<script src="copy.js" defer></script>
</head>
<body>
<svg class="defs" aria-hidden="true"><filter id="cut" x="-3%" y="-3%" width="106%" height="106%"><feTurbulence type="fractalNoise" baseFrequency=".022" numOctaves="2" seed="7"/><feDisplacementMap in="SourceGraphic" scale="5"/></filter></svg>
<header class="hero">
  <div class="wrap">
    <h1><span class="sr">Stop clicking, just ask</span><span class="line">{word("STOP")}{word("CLICKING")}</span><span class="line">{word("JUST")}{word("ASK")}</span></h1>
    <div class="hero-grid">
      <div class="pitch">
        <p class="lead">Your AI agent can open your ESTIN courses and download the files for you. Setup is one message.</p>
        <p class="free">Free and open source. <a href="{REPO}">See the code on GitHub</a></p>
        {hero}
      </div>
      <section class="note cut" aria-labelledby="message-title">
        <h2 id="message-title">Paste this to your agent</h2>
        <button class="btn main" type="button" data-copy="prompt">Copy the message</button>
        <p class="status" role="status"></p>
        <pre id="prompt" tabindex="0" aria-label="Message for your agent">{PROMPT.replace("&", "&amp;").replace("<", "&lt;")}</pre>
        <p class="fine">For agents on your computer: Claude Code, Codex, Cursor, OpenCode, Gemini CLI, VS Code. The claude.ai and ChatGPT websites cannot do it.</p>
      </section>
    </div>
  </div>
</header>
<main>
  <section class="wrap factory" aria-labelledby="how">
    <div class="head"><h2 id="how">What happens next</h2><p class="works">Works with <img src="estin.svg" width="176" height="44" alt="ESTIN e-learning"></p></div>
    <svg class="roof" viewBox="0 0 1000 60" preserveAspectRatio="none" aria-hidden="true"><path d="M20 60V8l120 52ZM185 60V8l120 52ZM350 60V8l120 52ZM515 60V8l120 52ZM680 60V8l120 52ZM880 60V20h-10V4h84v16h-10v40Z"/></svg>
    <ol class="building cut">
      <li class="room orange"><h3>1. You paste it</h3><p>Your agent installs the tool.</p>{rooms["paste"]}</li>
      <li class="room cream"><h3>2. You sign in</h3><p>With Google, in your browser. The agent never sees your password.</p>{rooms["sign"]}</li>
      <li class="room ink"><h3>3. You ask</h3><p>It looks through your own courses.</p>{rooms["find"]}</li>
      <li class="room orange last"><h3>4. Files land in Downloads</h3><p>One folder per course: PDF, slides, videos, everything.</p>{rooms["land"]}</li>
    </ol>
  </section>
  <section class="wrap talk" aria-labelledby="say">
    <h2 id="say">Then just talk to it</h2>
    <ul>
      <li class="cut">Which courses am I in?</li>
      <li class="cut">Download all the Cloud Computing lectures.</li>
      <li class="cut" lang="fr">Télécharge les fichiers de Data Analysis et fais-moi un résumé.</li>
    </ul>
  </section>
  <section class="hand" aria-labelledby="hand">
    <div class="wrap">
      <h2 id="hand">Or do it by hand</h2>
      <p>Open a terminal and run these in order.</p>
      <div class="pick">
        <label>My computer<select id="os"><option value="win">Windows</option><option value="unix">macOS or Linux</option></select></label>
        <label>My agent<select id="agent"><option value="claude-code">Claude Code</option><option value="claude-desktop">Claude Desktop</option><option value="codex">Codex</option><option value="cursor">Cursor</option><option value="gemini">Gemini CLI</option><option value="opencode">OpenCode</option><option value="vscode">VS Code</option><option value="">Another one</option></select></label>
      </div>
      {command("Install uv, then open a new terminal", "winget install --id astral-sh.uv -e", "c1")}
      {command("Install the tool", f'uv tool install "estin-elearn @ {ZIP}"', "c2")}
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
      <div><dt>Sign-in does nothing?</dt><dd>Run <code>estin-elearn login --manual</code> in a terminal and follow the three lines it prints. Never paste that link into a chat.</dd></div>
      <div><dt>Can I share what I download?</dt><dd>The lectures belong to your teachers. Share this tool, not their files.</dd></div>
    </dl>
  </section>
</main>
<footer><div class="wrap"><p>Made by <a href="{PORTFOLIO}">Meftah Wassim Abdallah</a>, a student.<br>Not an official ESTIN service. The ESTIN logo belongs to the school.</p><ul><li><a href="{PORTFOLIO}">Portfolio</a></li><li><a href="{REPO}">GitHub</a></li><li><a href="{REPO}/issues">Report a problem</a></li><li><a href="{REPO}/blob/main/LICENSE">MIT License</a></li></ul></div></footer>
</body>
</html>
"""
public = Path(__file__).parent / "public"
(public / "index.html").write_text(HTML, encoding="utf-8", newline="\n")
(public / "icon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><path d="M3 4 60 2 62 61 2 62Z" fill="#2B0F04"/><circle cx="32" cy="37" r="19" fill="#F24C00"/><path d="M32 19q3-13 18-13-1 14-18 13Z" fill="#FFF4E4"/></svg>\n', encoding="utf-8", newline="\n")
(public / "404.html").write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Page not found</title><link rel="stylesheet" href="/style.css"><body class="lost"><div class="wrap"><h1>This page does not exist.</h1><p><a href="/">Go to the setup page</a></p></div></body></html>\n', encoding="utf-8", newline="\n")
