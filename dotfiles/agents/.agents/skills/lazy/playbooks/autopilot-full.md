# Autopilot full

You own independent verdicts across a queue whose PR owners are authorized to carry changes through merge.

1. Freeze the queue and mark operator-owned items. A request to state the protocol is not permission to execute it.
2. Assign one owner per independent PR. Each owner builds, proves the real behavior, applies `no-comments`, opens or updates the PR on the correct host, and babysits it to merge-ready.
3. Keep owners parallel off trunk only when branches and files are independent. Sequence overlapping work.
4. At each code-ready head, run an independent verification fan-out with distinct lanes for gates, real-surface behavior, and diff plus receipt audit. Block a PR only for a failing run at this head, a bug a user would hit, or a doc line the PR made wrong. Pre-existing base problems do not block unless the PR copies or newly reaches them.
5. Return findings to the owner. Re-run full verification only for new behavior, a redesign, or a large diff. A rebase, conflict resolution, or minor fix gets one targeted verifier, and a wording-only change gets none. Any loosened gate such as a raised budget or allowlist entry requires verifier proof and a fresh coordinator countersign. Never disable or soft-fail a check.
6. Before merging, fetch trunk and check whether trunk changes affect the patch. Rebase and wait for CI only when trunk introduces a conflict, edits overlapping files, alters check configuration, or changes callers or dependencies of the patch. For a lockfile touched on both sides, skip the rebase if a frozen install passes on the merge result and resolves the changed packages identically. Hold and escalate if trunk forces a third rebase past merge prep.
7. On a clean verdict and existing merge authority, the owner merges through GitHub or `bkt` as appropriate and takes the next ready item.
8. Audit owner liveness, protocol adherence, decisions, and the queue frontier at a sensible interval, judging agents by real side effects rather than status text.
9. On operator stop, send every owner an immediate zero-writes hold.

Report owners, PR URLs, exact heads, verdicts, merges, countersigns, remaining queue, and operator gates.
