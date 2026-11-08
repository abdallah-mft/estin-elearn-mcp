# ESTIN e-learning assistant

An exploratory project for a local command-line tool and MCP server that help ESTIN students access the Moodle courses and resources available to their own accounts.

**Status: experimental.** Browser sign-in, course listing, resource listing, and PDF download are implemented but still require a live test with a student account. The Moodle mobile API is **not** used in this version.

## Install and try locally

Requires Python 3.10+ and a desktop environment (the first implementation launches a separate Playwright Chromium window). From the repository root:

```powershell
python -m pip install -e .
python -m playwright install chromium
estin-elearn login
estin-elearn courses
estin-elearn resources 480
estin-elearn download RESOURCE_ID
```

On macOS/Linux, the same commands apply when `python` points to Python 3.10+; use a virtual environment if desired. `RESOURCE_ID` is the numeric **resource activity** ID returned by `resources`, not the course ID. Files go to `downloads/` by default; use `--directory PATH` to change it. The tool will not overwrite an existing file.

`login` opens **a new, isolated browser profile**, not your existing Firefox or Moodle app session. Click the school's Google button in that window and finish sign-in yourself; you may need to sign in once more there. The profile persists at `~/.estin-elearn/browser-profile` (or inside `ESTIN_ELEARN_HOME` if set) and contains sensitive session data. Close the window before using other commands. If Google declines automated browsers, report the error without sending any secrets; we will investigate another supported sign-in method.

The initial MCP server is a local stdio process. First run `estin-elearn login` in your terminal, then add this server to a client's MCP configuration (replace the executable with its full path if necessary):

```json
{"mcpServers":{"estin-elearn":{"command":"estin-elearn-mcp"}}}
```

Clients use different configuration formats; the above is an example for clients accepting `mcpServers`. The tools are `list_courses`, `list_resources(course_id)`, and `download_pdf(resource_id)`. They open a visible browser window, so a graphical desktop is required. Only one process can use a profile at a time; close other CLI/MCP instances before starting one. The server does not provide an interactive login tool, to avoid giving an agent control over your Google login.

## What we know

- The platform is Moodle at <https://elearn.estin.dz/> and offers Google sign-in for ESTIN accounts.
- Enrolled courses are visible at `/my/courses.php` after signing in.
- The course page shown in the screenshots contains sections and PDF resources. A PDF is delivered via a Moodle `pluginfile.php` URL.
- Browser login and PDF access have been confirmed by the user. We have not yet tested the Moodle mobile API, a programmatic login, or a programmatic download.

## Initial goals

1. Find a supported way for each student to authenticate locally, without giving this project their Google password.
2. List the student's enrolled courses and the resources in each course.
3. Download selected PDFs using the student's own permissions.
4. Provide both a terminal interface and a local MCP server backed by the same functionality.

The official Moodle app works for the user, but reproducing its authentication flow for a third-party desktop app is not yet verified. This prototype instead uses a user-driven browser session; compatibility with the school's actual course HTML and redirect rules needs testing. Access should respect school policies and course permissions.

## Privacy and safety

Never share Google passwords, verification codes, browser cookies, Moodle tokens, or authenticated browser profiles. Session credentials grant account access and must stay local, outside the repository and logs. Downloaded documents may be private or copyrighted; do not commit or redistribute them without permission. When connecting an AI agent, be aware that the agent may send retrieved content to its configured model provider.
