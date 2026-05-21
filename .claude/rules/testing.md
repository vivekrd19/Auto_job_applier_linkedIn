# Project Rule: Testing

## Test Runner
- Use the project's established test runner. Do not switch frameworks without discussion.
- Run tests from the repo root using the standard command (document it in CLAUDE.md).
- When delegating test execution, use a subagent if the suite is large.

## No Mocking Without Approval
- Default to real implementations: real databases, real filesystems, real HTTP calls to local services.
- Mock only when explicitly approved or when the external dependency is: paid, rate-limited, non-deterministic, or unavailable in CI.
- If mocking is necessary, document WHY in a comment next to the mock.
- Never mock the module under test.

## Test Data Cleanup
- Every test cleans up after itself. No leftover files, rows, processes, or state.
- Use setup/teardown hooks or try/finally for cleanup. Never rely on test ordering.
- Tests must be independently runnable. No test may depend on another test's side effects.
- If a test creates temporary files, use the OS temp directory and clean up on exit.

## Test Quality
- Test behavior, not implementation. Tests should not break when internals are refactored.
- Each test has a clear name describing the scenario and expected outcome.
- No empty tests, no skipped tests without a tracking issue, no tests that always pass.
- Flaky tests are bugs. Fix or quarantine immediately.

## Coverage
- New code must have tests. Modified code must have updated tests.
- Coverage thresholds are project-specific. Check CLAUDE.md or CI config for the target.
- Do not chase coverage numbers by testing getters/setters or trivial wiring. Test meaningful behavior.
