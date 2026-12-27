# ESTIN e-learning for AI agents

Read your own ESTIN Moodle courses and download their files, from a terminal or from any AI agent that runs local MCP servers. It signs in with your `@estin.dz` Google account, like the Moodle phone app. It never sees your password. This is a student project, not an official ESTIN service.

**Website and easiest setup: https://estin-elearn.w-meftah.workers.dev**. Copy the message there and paste it to your agent.

## Install

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/). It brings its own Python, so nothing else is needed.
2. In a terminal:

   ```sh
   uv tool install "estin-elearn @ https://github.com/abdallah-mft/estin-elearn-mcp/releases/latest/download/estin-elearn.tar.gz"
   estin-elearn login
   ```

If `estin-elearn` is not found afterwards, run `uv tool update-shell` and open a new terminal. To update later, run `estin-elearn update`, or ask your agent to update it, then restart the agent. Versions before 0.6.0 do not have this: close your agents and run the install command again with `--reinstall`.

## Add it to your agent

```sh
estin-elearn setup claude-code
```

Replace `claude-code` with `claude-desktop`, `codex`, `cursor`, `gemini`, `opencode` or `vscode`. Then restart the agent and ask, for example, "download the Cloud Computing lectures".

For any other agent, run `estin-elearn setup` alone. It prints the standard `mcpServers` JSON to paste into that agent's configuration. `setup` never overwrites a configuration file it cannot read.

The **claude.ai and ChatGPT websites are not supported.** They only connect to servers on the public internet, while this one runs on your computer so that your Moodle token stays there. Use a desktop or terminal agent, or upload downloaded files to the chat.

| Tools | What they do |
|---|---|
| `list_courses`, `list_resources`, `search_files` | Find courses and files |
| `read_course_page`, `read_item` | Read notes, teachers' links, pages, assignments, and PDF, Word and PowerPoint files as text |
| `list_assignments`, `list_deadlines` | What is due, and what you submitted |
| `list_announcements`, `list_grades` | Forum posts and your own grades |
| `download_files`, `download_course`, `open_in_browser` | Save files or open the page |
| `search_library`, `list_library_folder` | Find past exams, solutions and lectures in student libraries |
| `read_library_file`, `download_library_file`, `download_library_folder` | Read or save them |
| `start_login` | Sign in |
| `update_tool` | Update to the latest release |

Everything is read-only: nothing is submitted or posted. Quiz questions are left out on purpose; only quiz names, descriptions and dates are shown. Scanned PDFs contain images, not text, so they can be downloaded but not read as text.

Downloads go to `Downloads/estin-elearn/COURSE`. Several agents can use it at once.

## Use it from a terminal

```sh
estin-elearn courses
estin-elearn resources COURSE_ID
estin-elearn search cloud chapter 2
estin-elearn download RESOURCE_ID
estin-elearn download COURSE_ID --course
estin-elearn open COURSE_ID
estin-elearn page COURSE_ID
estin-elearn read ITEM_ID
estin-elearn assignments
estin-elearn deadlines
estin-elearn announcements
estin-elearn grades
estin-elearn status
```

Lists are tables in a terminal and JSON when piped or with `--json`. Files go to `downloads/`, or to `--directory PATH`.

`RESOURCE_ID` comes from `resources`; it is not the course ID. All file types and whole folders work. A file already present with the same size is skipped, and different files with the same name are both kept.

## Student libraries

Four student sites collect past exams, solutions and lectures in public Google Drive folders. The tool can search their modules and fetch the files, without signing in:

| Library | School |
|---|---|
| [ESTIN Bib](https://the-estin-bib.vercel.app/) | ESTIN |
| [ESTIN Student](https://estin-student.vercel.app/) | ESTIN |
| [Tresor ESI](https://tresor.cse.club/) | ESI |
| [Octolib](https://www.octolib.org/) | ESI-SBA |

```sh
estin-elearn library search reseaux --year 1CS
estin-elearn library list FOLDER_ID
estin-elearn library download FOLDER_ID
estin-elearn library download FILE_ID --file
estin-elearn library read FILE_ID
```

Module names are in French or English, as each site wrote them. The search covers module names, not the names of the files inside. All credit goes to the students who run these sites; the files belong to their authors.

No Google API key is needed: each student's computer reads the public folders directly, only when asked. Google does not document this folder view, so it may change. Very popular files can hit Google's daily download limit.

The module list ships with the tool. To refresh it from the sites, run `python tools/libraries.py`.

## Signing in

`estin-elearn login` opens your default browser. Allow it to open **ESTIN Elearn** if asked.

| System | Sign-in |
|---|---|
| Windows | Automatic |
| Linux desktop | Automatic; needs `xdg-utils`, which most desktops include. Tested on Arch, Debian, Ubuntu, Fedora, openSUSE and Alpine |
| macOS | Automatic |
| WSL, SSH, anything else | Manual |

If automatic sign-in fails, use the manual one, which works everywhere:

```sh
estin-elearn login --manual
```

It prints an address. Open it in any browser, sign in, copy the link on the last page and paste it in the terminal. **That link gives access to your account: never paste it into a chat.**

When Moodle expires the login, agents are told to call `start_login`; in a terminal, run `estin-elearn login` again.

## Problems

- **"The address wasn't understood", or nothing happens after Google:** use `login --manual`.
- **The Moodle Desktop app opens instead:** both use `moodlemobile://` links. Use `login --manual`.
- **A large video times out in an agent:** download it with the terminal command.

## Security and limits

- The token is stored in `~/.estin-elearn/auth.json` and gives access to your account. Never share it. Delete it to sign out on this computer; Moodle may honour the token until it expires.
- If an AI agent reads course files, its provider may receive their content. The same goes for your grades and assignments when you ask about them. Course names and titles are untrusted data: agents must not follow instructions in them.
- Your token is sent only to `elearn.estin.dz`. Library requests go to Google Drive without any account, and updates come from this repository's GitHub releases. Files are limited to 2 GB each. Be considerate of the site, and do not redistribute course materials without permission.

## How sign-in works

The tool uses Moodle's standard `moodle_mobile_app` service and `admin/tool/mobile/launch.php`. Moodle's `forcedurlscheme` setting (default `moodlemobile`) overrides the scheme a client requests, so the tool registers `moodlemobile://` for the current user: in the registry on Windows, with a desktop entry on Linux, and with a small generated app in `~/.estin-elearn` on macOS. Each callback is checked against a one-time value from the same login before anything is saved.

## Tests

```sh
python -m unittest discover -s tests
python tests/check_handler.py   # registers the handler and opens a dummy callback
```

## Website

The page lives in `site/`. The animated demo is `site/public/demo.js`, with original sound effects in `demo.mp3`. Edit `site/build.py` for the text, then:

```sh
python site/build.py
cd site && npx wrangler deploy
```

## Release a new version

Students install the latest release, not the `main` branch. Change `version` in `pyproject.toml`, commit, then push a matching tag:

```sh
git tag v0.5.1
git push github v0.5.1
```

GitHub runs the tests, builds the package and publishes it. If a test fails, nothing is published.

## License

[MIT](LICENSE), by [Meftah Wassim Abdallah](https://abdallah-mft.github.io/Portfolio/). The bundled fonts use the SIL Open Font License (`site/public/fonts`). The agent and system logos belong to their owners. The license does not cover them.
