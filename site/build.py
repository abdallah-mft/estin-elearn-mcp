"""Build public/index.html: python site/build.py

The headline letters and drawings are original and live here as plain shapes.
"""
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


HEAD = ('<path d="M158 34 190 26 207 40 214 53 246 59 249 72 238 82 206 86 190 96 160 88 151 60Z"/>'
        '<path class="ear" d="M163 33 181 31 187 52 183 82 169 90 156 71 154 48Z"/><circle class="cutout" cx="203" cy="50" r="4.5"/>'
        '<path class="cutout" d="M216 73 243 70 239 75 217 78Z"/>')
BODY = '<path d="M50 76 82 66 130 71 164 62 185 84 180 116 160 128 122 118 84 124 54 118 41 98Z"/>'
COLLAR = '<path class="collar" d="M151 73 163 65 190 93 180 103Z"/><circle class="tag" cx="190" cy="108" r="9"/>'


def dog(x: float, y: float, scale: float = 1, pose: str = "run", carry: str = "") -> str:
    """The fetching dog, 250 x 180, drawn from the side and standing on y."""
    legs = {
        "run": '<path d="M158 104 184 110 216 134 236 131 239 142 212 148 174 132 150 126Z"/><path d="M138 112 162 118 176 148 196 158 192 168 168 162 148 138Z"/>'
               '<path d="M48 90 78 100 66 130 34 146 26 164 15 159 24 136 44 122Z"/><path d="M70 108 96 114 84 142 60 158 56 171 45 168 48 150 64 134Z"/>',
        "stand": '<path d="M150 108 178 104 174 166 188 169 187 178 157 178Z"/><path d="M130 112 150 114 148 168 158 171 157 178 132 178Z"/>'
                 '<path d="M44 92 78 104 70 134 74 167 86 170 85 178 57 178 52 140Z"/><path d="M78 108 98 112 92 138 96 168 106 171 105 178 81 178 76 142Z"/>',
    }[pose]
    tail = '<path class="tail" d="M58 90C36 82 22 62 25 34L38 30C39 52 50 66 68 74Z"/>'
    head = f'<g>{carry}{HEAD}</g>' if pose == "run" else f'<g transform="rotate(32 165 80) translate(4 6)">{HEAD}</g>'
    return f'<g transform="translate({x} {y - 178 * scale:.1f}) scale({scale})"><g class="dog {pose}">{tail}{legs}{BODY}{COLLAR}{head}</g></g>'


def dog_behind(x: float, y: float, scale: float = 1) -> str:
    """The same dog sitting with its back to us: it does not look."""
    return (f'<g transform="translate({x} {y - 172 * scale:.1f}) scale({scale})"><g class="dog"><path d="M92 160C120 172 150 166 158 144L170 150C162 180 122 186 88 172Z"/>'
            '<path d="M42 74 88 73 104 112 112 150 100 171 32 172 18 152 26 112Z"/><path d="M38 24 64 17 92 23 99 52 90 79 65 85 40 80 31 52Z"/>'
            '<path class="ear" d="M40 24 27 33 18 62 27 76 38 66 45 42ZM90 23 103 32 112 61 103 75 92 65 85 41Z"/>'
            '<path class="collar" d="M39 76 91 75 93 87 37 88Z"/></g></g>')


def window(x, y, w, h, body="") -> str:
    dots = "".join(f'<circle class="cutout" cx="{x + 17 + i * 15}" cy="{y + 14}" r="4.5"/>' for i in range(3))
    return (f'<path d="M{x} {y + 3} {x + w - 2} {y} {x + w + 2} {y + h - 2} {x + 3} {y + h}Z"/>{dots}'
            f'<path class="glass" d="M{x + 9} {y + 29} {x + w - 9} {y + 27} {x + w - 7} {y + h - 11} {x + 11} {y + h - 9}Z"/>{body}')


def folder(x, y, w, h) -> str:
    return (f'<path d="M{x} {y + 2} {x + w * .4:.0f} {y} {x + w * .48:.0f} {y + 15} {x + w - 3} {y + 13} {x + w} {y + h} {x + 2} {y + h}Z"/>'
            f'<path class="front" d="M{x - 5} {y + 31} {x + w + 6} {y + 28} {x + w} {y + h + 1} {x + 1} {y + h + 2}Z"/>')


def paw(x, y, turn=80) -> str:
    return (f'<g class="paw" transform="translate({x} {y}) rotate({turn}) scale(.8)"><path d="M-9 4 0-5 9 4 7 12-7 12Z"/>'
            '<circle cx="-11" cy="-5" r="4"/><circle cx="-4" cy="-13" r="4"/><circle cx="4" cy="-13" r="4"/><circle cx="11" cy="-5" r="4"/></g>')


def scene(w: int, h: int, body: str, extra: str = "") -> str:
    return f'<svg class="scene{extra}" viewBox="0 0 {w} {h}" aria-hidden="true">{body}</svg>'


def ground(w: int, y: int) -> str:
    return f'<path class="cable" d="M4 {y}q{w * .25:.0f}-5 {w * .5:.0f} 0t{w * .5 - 8:.0f} 0"/>'


PROMPT_MARK = '<path class="cable" d="M{x} {y}l13 11-13 11"/>'
runner = scene(420, 196, dog(118, 190, 1.02, carry=sheet(222, 38, 58, 72, 9)) + paw(98, 184) + paw(58, 176) + paw(20, 186), " runner")
rooms = {
    "paste": scene(480, 210, window(20, 18, 236, 172, PROMPT_MARK.format(x=46, y=66) +
        '<path class="lines" d="M76 78h140M46 108h176M46 126h150M46 144h170"/><path class="accent" d="M46 158h13v15h-13Z"/>')
        + '<path class="cable" d="M258 128c34 0 26-46 62-46h18"/><path d="M336 60 366 57 376 70 377 95 366 107 336 105Z"/><path d="M375 68h20v9h-20ZM375 88h20v9h-20Z"/>'
        '<path class="accent" d="M410 44 460 41 463 122 412 124Z"/><path d="M420 67h16v11h-16ZM420 87h16v11h-16Z"/>'),
    "sign": scene(400, 220, dog_behind(18, 212, 1) + window(168, 26, 212, 150,
        '<path class="cable" d="M253 106V95a20 20 0 0 1 40 0v11"/><path class="accent" d="M238 104 308 102 310 148 240 150Z"/><path d="M269 117h10l4 21h-18Z"/>') + ground(400, 214)),
    "ask": scene(400, 220, dog(6, 212, .98, "stand") + folder(262, 150, 118, 60) + folder(272, 94, 104, 54) + folder(266, 40, 110, 52) + ground(400, 215)),
    "land": scene(620, 220, paw(34, 196) + paw(82, 184) + paw(130, 196) + dog(150, 212, 1.02, carry=sheet(222, 38, 58, 72, 9))
        + sheet(470, 40, 54, 80, -8) + sheet(522, 34, 54, 84, 7) + folder(446, 92, 158, 116) + ground(620, 215)),
}

PACKAGE = "https://github.com/abdallah-mft/estin-elearn-mcp/releases/latest/download/estin-elearn.tar.gz"
REPO = "https://github.com/abdallah-mft/estin-elearn-mcp"
PORTFOLIO = "https://abdallah-mft.github.io/Portfolio/"
PROMPT = f"""Set up "estin-elearn" on this computer. It lets you list my ESTIN Moodle courses and download their files. Source code: {REPO}

Do these steps in order. If one fails, show me the error and help me fix it.

1. Run: uv --version
   If uv is missing, install it with the official instructions: https://docs.astral.sh/uv/getting-started/installation/
2. Run: uv tool install "estin-elearn @ {PACKAGE}"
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
    <h1><span class="kicker">Stop downloading from Elearn.</span><span class="sr">Let your agent fetch.</span><span class="line">{word("LET")}{word("YOUR")}{word("AGENT")}</span><span class="line">{word("FETCH")}{runner}</span></h1>
    <div class="hero-grid">
      <div class="pitch">
        <p class="lead">Your AI agent can open your ESTIN courses and download the files for you. Setup is one message.</p>
        <p class="free">Free and open source. <a href="{REPO}">See the code on GitHub</a></p>
        <div class="term"><p>In your terminal</p><pre>&gt; estin-elearn courses
&gt; estin-elearn resources 480
&gt; estin-elearn download 5906</pre></div>
        <p class="both">A command line tool for you. An MCP server for your agent.</p>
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
  <section class="wrap how" aria-labelledby="how">
    <div class="head"><h2 id="how">What happens next</h2><p class="works">Works with <img src="estin.svg" width="176" height="44" alt="ESTIN e-learning"></p></div>
    <ol class="steps">
      <li class="step cut paste"><h3>1. You paste it</h3><p>Your agent installs the tool.</p>{rooms["paste"]}</li>
      <li class="step cut sign"><h3>2. You sign in</h3><p>With Google, in your browser. The agent never sees your password.</p>{rooms["sign"]}</li>
      <li class="step cut ask"><h3>3. You ask</h3><p>It sniffs out the right course.</p>{rooms["ask"]}</li>
      <li class="step cut land"><h3>4. Files land in Downloads</h3><p>One folder per course: PDF, slides, videos, everything.</p>{rooms["land"]}</li>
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
(public / "icon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><path d="M2 4 61 2 62 61 3 62Z" fill="#F24C00"/><g transform="translate(-86 -5) scale(.62)" fill="#2B0F04">' + HEAD.replace('class="ear"', 'fill="#FFF4E4"').replace('class="cutout"', 'fill="#FFF4E4"') + '</g></svg>\n', encoding="utf-8", newline="\n")
(public / "404.html").write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Page not found</title><link rel="stylesheet" href="/style.css"><body class="lost"><div class="wrap"><h1>This page does not exist.</h1><p><a href="/">Go to the setup page</a></p></div></body></html>\n', encoding="utf-8", newline="\n")
