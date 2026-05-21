# Project Rule: Path Standards

## Relative Paths in Output
- All file references in commit messages, PR descriptions, comments, and documentation use relative paths from the repo root.
- Never expose absolute paths in any user-facing or public-facing output.
- Internal tool calls may use absolute paths as required by the tool.

## Cross-Platform Path Handling
- Use forward slashes (`/`) in all path references, config files, and scripts.
- Never hardcode OS-specific path separators.
- Use environment variables or runtime detection for user home, temp, and system directories.
- Never assume a specific home directory structure (`C:\Users\`, `/home/`, `/Users/`).

## Standard Project Directories
Adapt these to match existing project structure. Do not create directories the project does not need.

```
<repo>/
  src/            # or lib/, app/, pkg/ — source code
  tests/          # or test/, spec/ — test code
  docs/           # documentation
  scripts/        # build, deploy, utility scripts
  .claude/        # Claude Code project rules and docs
    rules/        # project-level rule overrides
    docs/         # proof commands, checklists, handoff templates
  .experiments/   # throwaway prototypes (gitignored)
  .screenshots/   # captured evidence (gitignored)
```

## Gitignore Requirements
These paths must never enter version control:
- `.env`, `.env.*` — secrets
- `.experiments/` — throwaway work
- `.screenshots/` — local evidence
- Runtime state: pid files, socket files, lock files, cache dirs
- Build artifacts: `dist/`, `build/`, `out/`, `*.pyc`, `node_modules/`
- OS artifacts: `.DS_Store`, `Thumbs.db`, `desktop.ini`
