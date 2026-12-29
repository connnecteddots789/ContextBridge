# ContextBridge

**Switch coding assistants without losing the thread.**

ContextBridge is a small, local-first CLI for creating portable Git project handoffs. Capture the current revision, changed tracked paths, your goal, progress and next steps, then optionally include selected source files. Export a human-readable handoff for Codex, Claude Code, Gemini CLI, or any assistant that accepts text.

## Interactive playground

Try the interactive handoff workspace: edit project context, import a bundle, add selected files and export JSON or Markdown for your preferred assistant. The browser cannot automatically read Git metadata.

[Open the browser playground](https://connnecteddots789.github.io/ContextBridge/). To run it locally, serve the `docs/` directory with `python -m http.server 8000 --directory docs` and open `http://localhost:8000/`. Files are processed in the browser; review anything you export.

## Quick start

Requires Python 3.10+ and Git. No API keys or runtime dependencies.

```bash
git clone https://github.com/connnecteddots789/ContextBridge.git
cd ContextBridge
python -m pip install .
```

From a committed Git project:

```bash
contextbridge capture --goal "Improve login validation" \
  --done "Added input checks" \
  --next "Add regression tests" \
  --include README.md -o handoff.json

contextbridge check handoff.json
contextbridge export handoff.json --target codex -o handoff.md
```

Review the Markdown, then paste or attach it in the next assistant's session. With no installation, run `python /path/to/contextbridge.py` instead of `contextbridge`.

## How it works

1. **Capture:** Git branch and commit, bounded tracked-file inventory and changed paths, user-entered notes, optional selected files.
2. **Check:** validate the versioned JSON format and content budget.
3. **Export:** generate a Markdown handoff with target-specific starter guidance and clearly delimited project data.

| Feature | Behavior |
| --- | --- |
| Default | Metadata only; no source file contents |
| Explicit inclusion | Repeat `--include` for tracked, repository-relative UTF-8 files |
| Limits | 30 files, 24 KB per file, 100 KB total content, 500 inventory paths |
| Privacy | Local operation, no telemetry, no API calls |
| Guardrails | Blocks common sensitive filenames, symlinks, binary data and obvious credential patterns |
| Outputs | Versioned JSON or Markdown; refuses to overwrite existing files |

## Design boundaries

ContextBridge does not automatically import assistant chats, install agent plugins, execute project commands, sync accounts, or invoke AI models. Targets change the introductory guidance, not agent-native configuration. It captures committed Git repositories; untracked files and ignored-file contents are not collected. Selected tracked files are read from the working tree, so local changes can be included intentionally.

Credential checks are heuristic, not comprehensive secret scanning. File names, branch names, notes and selected source code can disclose private information. Inspect every bundle before sharing it. Delimiting file content and using trust-boundary guidance reduce accidental instruction confusion but do not guarantee protection against prompt injection.

## Development

```bash
python -m unittest discover -s tests -v
```

Issues and focused pull requests are welcome, especially regression tests for path safety and format compatibility.

MIT licensed.
