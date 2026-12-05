# Hillclimb

You own a sustained climb of one metric. Keep a decision trail and one independently verifiable step per accepted win.

1. Ground the workload and architecture first, then define the metric, direction, environment, regression gate, and a stop predicate that pairs a target with a minimum attempt floor so one lucky early win cannot stop the run.
2. Build the measurement harness, prove it separates contrasting realistic workloads, and freeze it after `benchmark-checklist` passes. Make it report error counts and completed work counts, and record a stable multi-run baseline plus a green correctness gate before any change.
3. Open a gitignored decision log through `show-me-your-work` and read it before each attempt.
4. Build a ranked hypothesis queue grounded in the architecture model. Each hypothesis names a mechanism, expected movement, and disconfirming result. For performance metrics, order hypotheses by the seven performance mantras in `perf-issue.md`.
5. Write the throughput checkpoint. Run independent hypotheses in isolated worktrees only when their writes cannot collide.
6. For each hypothesis, change one mechanism, measure it under the frozen harness, and run the regression gate. Keep a change only when it moves past noise and the gate stays green, staging only explicitly changed files when committing. Revert speculative changes in full and log every attempt, kept or reverted.
7. Push past the first plateau by pivoting category, combining near-misses, or revisiting source. Stop at the predicate, a demonstrated measurement floor, or a genuine dead end. Never relax the predicate, and never keep a speedup that breaks correctness.
8. Apply `no-comments`. Publish the accepted sequence only when the user authorized Git and PR operations.

Report the climb, rejected hypotheses, accepted steps, final metric, decision log path, and stopping reason.
