---
name: arena
description: 'Run competing solutions to the same task. Use for "arena", "arena this", or a lineup such as "spawn Sol 6.2 High, Neon 4 High, Opus 5.5 High for arena".'
---

# Arena

1. Identify the requested artifact, constraints, and common starting state. Use the current thread for "this". If the user gave only a lineup and there is no task, ask what to compare before launching. For a critique or plan, keep the competition read-only.
2. Define three to six criteria the parent can check, including a test for the most important requirement. Give candidates the same requirements without the scoring sheet or one another's proposals.
3. Follow [delegation](../lazy/references/delegation.md). Use one candidate per requested entry. With no lineup, prefer two distinct available model families when permitted. If constrained to one model, use independent contexts with different design approaches. One candidate cannot establish a winner.
4. Launch candidates together where supported. Give each a separate output location and the same inputs. Require an artifact or proposal, evidence, and known limitations. Keep the parent checkout unchanged during the contest.
5. Once submissions are complete, have each available candidate critique another candidate's artifact against the criteria. Use neutral labels, withhold author names, and keep critiques read-only. If a candidate cannot inspect another workspace, supply its diff or proposal. If cross-review is unavailable, disclose the gap and judge directly.
6. The parent checks claims and scores each result against the same criteria. Reject solutions that violate a required constraint. If none qualify, report the gaps. Choose the strongest base and incorporate only improvements that survive verification. For identification or comparison requests, stop at the recommendation.
7. Verify the integrated result on the original task. Report the winner, the deciding evidence, what came from other candidates, and any missing results. Account for each worker and its outputs before cleanup.

Adapted from [pstack arena](https://github.com/cursor/plugins/tree/6ddd43568b1b1629fa4a51a7e834324e8fae88eb/pstack/skills/arena). [MIT notice](../pstack-license.txt).
