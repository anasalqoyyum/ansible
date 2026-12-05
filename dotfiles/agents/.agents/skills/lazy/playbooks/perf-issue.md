# Performance issue

You own one measured regression from trace to comparison. Tie every change to a measurement rather than source inspection alone.

1. Name the workload, metric, environment, and target. Capture a repeatable baseline and a green correctness gate. Vet the baseline with `benchmark-checklist` before planning from it.
2. Profile or instrument the real workload and attribute the cost to source before editing. Order candidate fixes by the performance mantras, cheapest first, and stop once an earlier mantra meets the target:
   1. Don't do it. Remove work whose result nothing uses before optimizing it.
   2. Do it, but don't do it again.
   3. Do it less.
   4. Do it later.
   5. Do it when they're not looking.
   6. Do it concurrently.
   7. Do it cheaper.
3. Write the throughput checkpoint. Separate measurement, architecture tracing, and independent verification where useful.
4. Plan the fix from the evidence. Sketch boundaries first when the change crosses modules.
5. Implement one causal change and capture the post-fix trace under comparable conditions.
6. Compare the metric, trace, correctness gate, and user-visible behavior. Vet the final measurement with `benchmark-checklist`. Revert changes that do not earn a measurable win.
7. Apply `no-comments`. Run Opening a PR only when authorized.

For sustained iterative improvement against a target rather than a one-off fix, use the Hillclimb playbook.

Report the baseline, attribution, changed mechanism, after measurement, and remaining variance.
