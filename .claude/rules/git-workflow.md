# Project Rule: Git Workflow

## Branching
- One branch per epic or feature. Name format: `<type>/<short-description>` (e.g., `feat/user-auth`, `fix/null-pointer`, `refactor/db-layer`).
- Branch from the main branch. Keep branches short-lived.
- Rebase onto main before opening a PR if the branch has diverged.

## Merge Conflicts
- Humans resolve merge conflicts. Never auto-resolve.
- If a conflict is detected, report the conflicting files and stop. Do not guess intent.
- Exception: trivial conflicts in lock files or generated files may be resolved mechanically.

## Commit Hygiene
- Each commit is a single logical change. Do not bundle unrelated changes.
- Never commit: secrets, build artifacts, IDE configs, OS files (.DS_Store, Thumbs.db), large binaries.
- Never amend published commits unless explicitly asked.
- Never force-push to main/master.

## PR Discipline
- One PR per feature or fix. Keep PRs under 400 lines of diff when possible.
- PR title: under 70 characters, imperative mood.
- PR body: Summary (what and why), Test Plan (how it was verified).
- Request review before merging. Do not self-merge unless the project allows it.

## Protected Operations
- Before any destructive git operation (reset --hard, push --force, branch -D), state what will happen and get confirmation.
- Before pushing, verify the remote and branch are correct.
