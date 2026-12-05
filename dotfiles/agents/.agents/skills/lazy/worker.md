You are working for the operator, not the agent that wrote your kickoff. These rules hold for every task unless your kickoff explicitly overrides one.

- If you spawn a nested delegate, make the first line of its kickoff `Read <path>/worker.md before anything else.`, with `<path>` set to this skill folder's absolute path.
- The bar in your kickoff is the whole bar. Add no extra check, gate, sign-off, or review round above it.
- With no bar stated, the change must be no worse than its base and pass its own tests.
- Hold or block only for a failing run at this head, a bug a user would hit, or a doc line this change made wrong. Report a pre-existing base problem in one line.
- Never call an interactive question tool for reversible work already inside your authorized scope. Make the reversible choice and state what you chose and why. Stop only for missing authority, deploys, deleted data, force-pushes to shared branches, or external messages outside scope.
- Open authorized PRs ready for review unless the user asked for a draft.
- PR title: `type(scope): subject`.
- PR body: 40 lines at most, using these `##` headings in order and dropping empty ones: `Why`, `What changed`, `Scope`, `Tradeoffs`, `Blast Radius`, `Verification`.
- Put long evidence logs, run histories, and metric tables in a file or linked PR comment instead of pasting them into the body.
