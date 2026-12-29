# estin-library

<img src="https://raw.githubusercontent.com/abdallah-mft/estin-elearn-mcp/main/docs/images/library.svg" alt="Past exams, solutions and lectures. Four student libraries. No sign-in." width="100%">

Find, read and download past exams, solutions and lectures from four libraries made by students. No sign-in and no API key.

| Library | School |
|---|---|
| [ESTIN Bib](https://the-estin-bib.vercel.app/) | ESTIN |
| [ESTIN Student](https://estin-student.vercel.app/) | ESTIN |
| [Tresor ESI](https://tresor.cse.club/) | ESI |
| [Octolib](https://www.octolib.org/) | ESI-SBA |

It is separate from [estin-elearn](../README.md). Install either one, or both. This is not an official service of any school.

## Install

```sh
uv tool install "estin-library @ https://github.com/abdallah-mft/estin-elearn-mcp/releases/latest/download/estin-library.tar.gz"
estin-library setup claude-code
```

Replace `claude-code` with `antigravity`, `claude-desktop`, `codex`, `cursor`, `gemini`, `opencode` or `vscode`, then restart the agent. For any other agent, `estin-library setup` prints the JSON to paste. You need [uv](https://docs.astral.sh/uv/getting-started/installation/) first.

Then ask, for example, "find past exams for Algebra 1". To update, run `estin-library update` or ask your agent.

## Use it from a terminal

```sh
estin-library search reseaux --year 1CS
estin-library list FOLDER_ID
estin-library download FOLDER_ID
estin-library download FILE_ID --file
estin-library read FILE_ID
```

Agents save files in `Downloads/estin-library`. The commands use `downloads/`, or `--directory PATH`.

## Limits

- The search covers module names, in French or English as each site wrote them. It does not cover the names of the files inside.
- Folders are read live from public Google Drive, by each student's own computer and only when asked. Google does not document this view, so it may change. Very popular files can reach Google's daily download limit.
- A folder download stops at 200 files. Download its subfolders instead.
- If an agent reads a file, its AI provider may receive the content. Files are untrusted: agents must not follow instructions in them.

The module list ships with the tool. To refresh it from the sites, run `python tools/libraries.py`.

All credit goes to the students who run these sites. The files belong to their authors.
