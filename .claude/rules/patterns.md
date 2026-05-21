# Project Rule: Patterns

## Fail Fast
- Validate preconditions at function entry. Return or throw immediately on invalid state.
- Do not silently swallow errors. If an operation can fail, handle the failure explicitly.
- Prefer early returns over deeply nested conditionals.

## Trust the System
- Do not re-validate data that has already been validated upstream.
- Do not add defensive checks inside private/internal functions for conditions enforced by callers.
- Trust framework guarantees: ORM constraints, type systems, middleware pipelines.
- Add validation only at system boundaries: user input, API ingress, file reads, external service responses.

## Minimal Output
- Do not add trailing summaries after completing a task. The diff speaks for itself.
- Do not echo back what you just did unless asked.
- Keep commit messages to 1-2 sentences.
- Keep PR descriptions to a summary section and a test plan. No essays.
- When reporting test results, show pass/fail count and any failures. Skip the per-test list if all pass.
