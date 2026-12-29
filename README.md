<a href="https://estin-elearn.w-meftah.workers.dev"><img src="docs/images/banner.svg" alt="Stop downloading from Elearn. Let your agent fetch." width="100%"></a>

Your AI agent can read your ESTIN courses, fetch the files and tell you what is due. Free, open source, read-only.

## Start here

1. Open **[estin-elearn.w-meftah.workers.dev](https://estin-elearn.w-meftah.workers.dev)** and copy the message.
2. Paste it into your agent. It installs everything.
3. Sign in with your `@estin.dz` Google account.

<a href="https://estin-elearn.w-meftah.workers.dev"><img src="docs/images/demo.gif" alt="Animated demo: copy the message, paste it into your agent, sign in with Google, then ask for files, deadlines or a summary." width="100%"></a>

Then just talk to it:

> What is due this week?
>
> Download all the Cloud Computing lectures.
>
> Télécharge les fichiers de Data Analysis et fais-moi un résumé.

## Plugs into your agent

<img src="docs/images/agents.svg" alt="Claude Code, Claude Desktop, Codex, Cursor, Antigravity, OpenCode and VS Code" width="100%">

Any other agent that runs local MCP servers works too, on Windows, macOS and Linux. The claude.ai and ChatGPT websites do not.

## Want past exams too?

<a href="library/README.md"><img src="docs/images/library.svg" alt="estin-library: past exams, solutions and lectures from four student libraries. No sign-in." width="100%"></a>

**[estin-library](library/README.md)** is a second tool. It searches ESTIN Bib, ESTIN Student, Tresor ESI and Octolib, with or without the first one.

## Or do it by hand

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then:

```sh
uv tool install "estin-elearn @ https://github.com/abdallah-mft/estin-elearn-mcp/releases/latest/download/estin-elearn.tar.gz"
estin-elearn login
estin-elearn setup claude-code
```

Instead of `claude-code`, you can use `antigravity`, `claude-desktop`, `codex`, `cursor`, `gemini`, `opencode` or `vscode`. Restart the agent afterwards. To update later, run `estin-elearn update`.

## Good to know

- **Your login stays on your computer**, in `.estin-elearn/auth.json`. The tool never sees your password. Never share that file.
- **Your AI provider sees what the agent reads**, including your grades if you ask for them.
- **Sign-in does nothing?** Run `estin-elearn login --manual`. On macOS, sign-in is not confirmed yet with a real account: [tell us](https://github.com/abdallah-mft/estin-elearn-mcp/issues) how it goes.
- **The lectures belong to your teachers.** Share this tool, not their files.

Commands, sign-in details, security and development are in the **[guide](docs/GUIDE.md)**.

---

Made by [Meftah Wassim Abdallah](https://abdallah-mft.github.io/Portfolio/). A student project, not an official ESTIN service. [MIT license](LICENSE); fonts under the SIL Open Font License, and logos belong to their owners.
