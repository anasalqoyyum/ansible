---
name: tdd
description: Write a focused failing regression test first when fixing a bug with a cheap local test path, then fix it and prove the pass. Use explicitly for /tdd.
disable-model-invocation: true
---

# TDD bug fix

When fixing a bug with a clear, cheap test path, make the broken behavior executable before changing production code. The goal is a focused regression test that fails before the fix and passes after it.

Do not force a test when it is impractical. If the available test requires broad harness setup, brittle mocks, slow end-to-end infrastructure, production-only state, vague reproduction steps, or large unrelated fixture churn, skip adding a new test and use the closest useful verification instead.

## Workflow

1. **Understand the bug.** Identify the intended behavior, current behavior, affected path, and smallest observable reproduction.
2. **Choose the narrowest executable check.** Prefer the closest unit, component, integration, or regression test already used for that codepath. If no practical test path is obvious, do not invent a harness from scratch just to satisfy the workflow.
3. **Write the failing test first.** Add the smallest focused test that catches the bug. Encode intended behavior rather than mirroring implementation internals.
4. **Run the new test before fixing.** Confirm it fails for the intended reason. If it passes or fails for an unrelated reason, fix the test or reproduction before editing production code.
5. **Fix the bug.** Make the smallest production change that satisfies the intended behavior while preserving nearby contracts.
6. **Rerun the regression test.** Confirm the test passes.

## If a failing test is impractical

Use the closest executable regression check instead: a targeted script, manual reproduction command, browser automation, snapshot comparison, log assertion, or focused integration check.

Prefer no new test over a bad test that mostly tests mocks, encodes implementation details, depends on timing or global state, requires heavy infrastructure for a small fix, or would be deleted right after proving the fix.

## Guardrails

- Do not change tests merely to match a wrong implementation.
- Do not weaken existing assertions unless the expected behavior genuinely changed and the reason is clear.
- Keep the regression test focused on the bug without unrelated fixture churn.
- For flaky bugs, make the test deterministic where possible and document the locked signal.
- When a bug exposes a broader failure class, land the focused regression first, then consider sibling coverage.

## Final response

Report the evidence, not only the outcome:

- Name the failing-before test or check and the failure it produced.
- Name the passing-after run and any nearby validation.
- If failing-before evidence could not be shown, state why and name the closest regression check used instead.
