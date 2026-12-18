# Figure it out

Use when the goal is clear and no narrower playbook covers the work.

1. Define an observable finish condition, bound the scope, and name the highest-risk assumption. Capture the baseline with a check that could disprove success.
2. Show the phases, dependencies, evidence required at each step, and any decisions needing the user. Stop here for a planning request.
3. For authorized execution, test the riskiest assumption with the smallest reversible experiment. Record the prediction and result. When evidence contradicts the plan, revise the assumption before trying again.
4. Use [swarm](../../swarm/SKILL.md) for independent coverage or [arena](../../arena/SKILL.md) for competing approaches when delegation is in scope. Keep shared writes serial. Check each artifact directly.
5. Keep a [decision trail](../../show-me-your-work/SKILL.md) for long runs. Compare final behavior with the baseline. Report what passed, what failed, and what remains inconclusive.

Adapted from [pstack figure-it-out](https://github.com/cursor/plugins/tree/6ddd43568b1b1629fa4a51a7e834324e8fae88eb/pstack/skills/figure-it-out). [MIT notice](../../pstack-license.txt).
