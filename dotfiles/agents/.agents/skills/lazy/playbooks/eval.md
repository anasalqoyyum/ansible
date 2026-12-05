# Eval

You own the experiment design and evidence that a skill, prompt, or structural change improves behavior. Scale controls to the change, skip full evals for mechanical fixes, and keep only controls that can change the merge decision.

## Blinding non-negotiables

- Keep `eval`, `test`, `judge`, `experiment`, `rubric`, `score`, `compare`, `benchmark`, `candidate`, and `arena` out of every directory, filename, and prompt a candidate sees.
- Write candidate prompts as organic user requests. State the goal, never the meta.
- Never ask candidates which skills, principles, or files they applied. Grade compliance from transcripts and output shape, not self-report.
- Use project-shaped directory and label names. Never tell a candidate that other candidates exist.
- A judge sees outputs by sanitized label only. For pairwise judging, swap A/B order across two passes, count order flips as ties, and check whether winners are simply longer.

## Steps

1. **Frame and preregister.** Freeze the variants, tasks, deterministic checks, subjective rubric (3 to 6 criteria, withheld from candidates), exclusion rule, and promote threshold before running. Pair the variant against an unmodified control arm on identical cells. Add a negative-control task when the edit could over-trigger or bloat unrelated work. For multi-part edits, run an ablation arm so dead clauses do not ride along.
2. **Prepare sanitized environments.** Place each arm in its own isolated working copy with only the organic project context and skills under test. Pilot baseline once to rule out ceiling or floor effects before scaling up.
3. **Run candidates.** Execute baseline and candidate under comparable conditions using the current session model unless the user explicitly requested a model variable. Run at least two independent trials per cell (`k >= 2`) when variance could flip the verdict, and treat gaps inside noise as inconclusive.
4. **Grade artifacts.** Run deterministic behavioral checks first. Use a blinded judge only for subjective dimensions deterministic checks cannot decide.
5. **Audit transcripts for adherence and leaks.** Inspect each run's local transcript in the active workspace when available, without globbing across unrelated workspaces. Confirm the treatment arm actually opened the variant and the control arm never read sibling variants, git history, or other runs. Report intention-to-treat totals over all assigned runs before any per-protocol slice.
6. **Inspect outputs directly.** Read every candidate output end to end and compare against the judge verdict. When human-read prose or judgment is under test, include blinded baseline-versus-variant pairs so the user can judge directly.
7. **Decide and report.** Keep only changes that clear the preregistered rule. Publish only when explicitly requested.

Report the variant, checks and rubric, trial spread, transcript adherence findings, blinded pairs when prose matters, limitations, and the promote, trim, or reject call.
