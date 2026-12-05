---
name: why
description: Investigate why code or a decision has its current shape using repository history, GitHub or Bitbucket PR evidence, Jira or linked issues, and in-repo design documents. Use for design rationale, regressions, postmortems, or unexplained thresholds. Use how for runtime behavior.
---

# Why

Answer from the record, not the code. Read the commits and PR discussions that introduced the target and each later change, plus linked issues and in-repo docs when the trail is thin. Cite what the authors wrote, label every inference, and state what the record does not answer.

## Anchor and lanes

1. Anchor the target with exact file paths, symbols, and git history through renames (`git log -S`, `git log -L`, `git blame`).
2. Infer the forge from the Git remote and inspect the matching sources in parallel when broad:
   - **GitHub:** use `gh pr view`, `gh pr list`, and `gh issue view` for PRs, review threads, and linked issues.
   - **Bitbucket:** use `bkt pr view`, `bkt pr comments`, and structured output.
   - **Jira:** use `jira issue view KEY --plain --comments 20` when a ticket key exists or Jira search is available.
   - **In-repo documents:** inspect ADRs, RFCs, specs, postmortems, changelogs, and runbooks.

Spawn read-only investigators on the current session model when multiple lanes are needed; omit model overrides. A missing tool or empty search is a finding, so report it with scope and query.

## Epistemics and reply

- Never cite current code behavior as proof of original motivation.
- Separate **Direct evidence** (author-stated commit, PR, ticket, or doc with citation), **Inference** (explicit reasoning chain, hedged language), **Competing hypotheses** when evidence allows more than one story, and **Unknowns** (gaps and null searches).
- End with one line per source consulted. When the user plans to change the code, close with Preserve, Change, Avoid, and Risk constraints backed by the evidence.
