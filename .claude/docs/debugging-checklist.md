# Debugging Checklist

Use this checklist for every debugging session. Do not skip steps.

## Phase 1: Observe
- [ ] Reproduced the exact failure (got the error message, stack trace, or wrong output)
- [ ] Identified WHEN it broke (checked `git log` for recent changes in affected files)
- [ ] Identified WHERE it fails (narrowed to file, function, line)
- [ ] Read the failing code and its immediate dependencies
- [ ] Checked if this is a known issue (searched issues, docs, CLAUDE.md known issues)

## Phase 2: Hypothesize and Test

### Hypothesis 1
- **Hypothesis:** _______________________________________________
- **Minimal change:** ___________________________________________
- **Result:** [ ] Fixed  [ ] Failed — learned: ___________________

### Hypothesis 2 (if Hypothesis 1 failed)
- **Hypothesis:** _______________________________________________
- **Minimal change:** ___________________________________________
- **Result:** [ ] Fixed  [ ] Failed — learned: ___________________

### HARD STOP (if both hypotheses failed)
- [ ] Stopped making changes
- [ ] Re-read the original error with fresh eyes
- [ ] Questioned assumptions: Am I looking at the right code? Are my inputs correct?
- [ ] Considered: Is the bug at a different layer than I assumed?
- [ ] Escalated to user with: what was tried, what was learned, what to investigate next

## Phase 3: Verify and Clean Up
- [ ] Full test suite passes (not just the previously-failing test)
- [ ] No regressions in related functionality
- [ ] Removed all debugging scaffolding (print, console.log, temporary flags)
- [ ] Documented root cause if it was non-obvious
