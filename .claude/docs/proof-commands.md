# Proof Commands

Define the proof command for each type of change in this project. Claude must run the appropriate proof command and inspect the output before declaring any task complete.

## Template
Fill in the commands for your project. Delete categories that do not apply.

```
## Source Code Changes
proof: <test-runner> <test-suite-or-file>
example: pytest tests/ -v --tb=short

## Build/Compile Changes
proof: <build-command>
example: npm run build && echo "exit: $?"

## Configuration Changes
proof: <validation-or-start-command>
example: python -c "from config import Settings; Settings()"

## Database/Migration Changes
proof: <migrate-and-verify>
example: alembic upgrade head && alembic check

## Documentation Changes
proof: <render-or-lint>
example: mkdocs build --strict

## Infrastructure/CI Changes
proof: <dry-run-or-validate>
example: act -n  # dry-run GitHub Actions locally

## Git Operations
proof: git status && git log --oneline -5

## Dependency Changes
proof: <install-and-verify>
example: pip install -r requirements.txt && python -c "import <new_package>"
```

## Project-Specific Proof Commands
<!-- Add your project's actual commands below -->

```
## Default proof command (covers most changes)
proof: <your-test-command-here>

## Full validation (before PR)
proof: <lint> && <typecheck> && <test> && <build>
```
