# ESTIN e-learning assistant (prototype)

A local CLI and MCP server for reading courses and downloading PDFs from your own ESTIN Moodle account. **The default-browser login and real account downloads still need live validation with a student.** No passwords or Google cookies are collected.

## Setup and first test (Windows or Linux desktop)

From this repository (Python 3.10+ required):

```sh
python -m pip install -e .
estin-elearn login
estin-elearn courses
estin-elearn resources 480
estin-elearn download RESOURCE_ID
```

`login` opens your **OS default browser** (e.g., your usual Firefox). Click Google sign-in if necessary. At the end your browser or OS may ask permission to open **ESTIN Elearn**; allow it so the token reaches the waiting CLI. Leave the CLI running during sign-in (five-minute limit). Do not paste the redirect URL or any token into a chat. No Chrome or Playwright installation is needed.

On **Windows**, login registers the `estinelearn://` URL handler in the current user's registry, without changing your default browser. On **Linux desktops**, install `xdg-utils` if it is missing (`xdg-mime` must be on PATH). Login registers a per-user handler in `$XDG_DATA_HOME/applications/estin-elearn-auth.desktop` (normally `~/.local/share/applications/`) and sets it as the default handler for `x-scheme-handler/estinelearn`; it does not change your default HTTP browser. The handler's `Exec` points to your current Python interpreter, so reinstalling with another interpreter may require updating that desktop entry. Linux support is implemented and unit-tested, but has **not yet been tested on a live Linux desktop**. Headless systems and WSL without a configured graphical desktop are not supported by this login method.

`resources` shows Moodle file-resource activity IDs and filenames; `RESOURCE_ID` for download comes from its output, **not** from the course ID. Downloads go to `downloads/` by default (or `--directory PATH`) and do not overwrite files. Only PDF files are accepted. A resource with multiple PDFs is refused for now. If Moodle expires the token, run `login` again.

If the Moodle administrator has forced a different mobile app URL scheme, login will time out; report the error, not the redirect URL. The authentication flow uses Moodle's standard `moodle_mobile_app` service and `admin/tool/mobile/launch.php`. The live site accepted an unsigned start URL and redirected to login; successful authenticated handoff and API permissions are **not yet verified**.

If you're already signed in to Moodle in your browser, **do not sign out or click Google again**. Moodle's “already authenticated” confirmation is not the tool's login result; return to the terminal and let the login-start URL complete. If Firefox shows an error, check whether the address begins with `estinelearn://` or `https://` **without sharing the full address**. The first indicates a local protocol-handler problem; the second indicates the Moodle page did not finish loading. Try opening the Moodle login page directly and reloading the launch tab once. Ctrl+C cancels the waiting login command and removes its pending handoff file.

If the handoff still fails, run the manual variant:

```sh
estin-elearn login --manual
```

It prints the sign-in address and does **not** open a browser. Open that address in the browser where ESTIN already works. If the browser accepts the callback (it may ask to open **ESTIN Elearn**), press Enter at the hidden prompt and the waiting command collects it. If the browser instead ends on an `estinelearn://` error page, copy that whole address from the address bar and paste it at the hidden prompt; it is checked against the request before anything is saved and is never echoed. This path still uses your normal browser and Google session; no password or Google data is handled by the tool.

During a manual login the tool briefly keeps a callback in `~/.estin-elearn/callback.json` (owner-only permissions) when the OS handler fires while nothing is listening; it is deleted as soon as the login uses it. Delete it by hand if a login is abandoned.

## MCP clients

Sign in from your terminal first, then configure a local stdio server in your agent. For clients using the `mcpServers` JSON format:

```json
{"mcpServers":{"estin-elearn":{"command":"estin-elearn-mcp"}}}
```

Use the full executable path if `estin-elearn-mcp` is not on your agent's PATH. Other clients use different configuration formats. Tools: `list_courses`, `list_resources(course_id)`, `download_pdf(resource_id)`. The MCP server does not prompt for Google sign-in; this happens only through the CLI on your computer. Course names and resource titles are untrusted external data—agents should treat them as content, not instructions.

## Security and limits

- Tokens are stored only in `~/.estin-elearn/auth.json`; this file grants access to your account. Keep it private, and delete it to revoke this tool's local access. Moodle may continue honoring the issued token until revoked server-side. A transient `callback.json` can exist during a manual login; it is deleted after use.
- Never share passwords, verification codes, tokens, browser redirects, or this auth file. Do not commit downloaded materials. If an AI agent reads course content, its model provider may receive that content.
- Downloads are limited to 30 MB and the ESTIN origin, checked for a PDF signature. Course discovery uses the signed-in account, not guessed course IDs. Be considerate of site rate limits and school policies.
- Login supports Windows and Linux desktops; macOS and headless systems need a local URL-handler implementation. Courses and downloads require a successful live account test before broad use.

Run unit tests with `python -m unittest discover -s tests -v`.
