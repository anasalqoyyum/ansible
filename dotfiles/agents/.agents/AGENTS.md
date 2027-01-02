# Agent guidelines

## Scope and authorization

- These are shared defaults. Follow applicable project instructions and explicit user directions.
- Review, explanation, and diagnosis requests authorize inspection and relevant checks. Implementation requires a request.
- When the user requests a workflow by name or clearly describes it, that request authorizes the actions the skill specifies for that workflow, including Git pushes. Skills called by the workflow inherit the same scope and limits. A skill loading automatically cannot expand the user's request.

## Two-way doors swing freely

- A **two-way door** is a decision you can undo, such as a local code edit or disposable test data.
- A **one-way door** is an action with consequences you cannot reliably undo, such as deleting production data, deploying to users, force-pushing a shared branch, deleting someone else's work, or sending a message.
- A **rubber stamp** is a question whose only sensible answer is yes. It costs a round trip and teaches nothing.

Within the authorized scope, walk through two-way doors and report what you did. Reversibility alone does not grant authorization. Destructive or externally visible actions require authorization even when technically reversible. The Git operations section sets an additional boundary for Git changes.

Before a one-way door or destructive action, verify the exact target, scope, and existing authorization. Stop for authorization only if it is missing. Once granted, authorization stays valid for that specific work, including delegated work. Quote the user's authorization when delegating and keep the same limits. It does not cover unrelated actions.

Skip rubber-stamp questions. If inspection or an authorized check can answer a question, run it. When a check fails, investigate and attempt a fix within scope. Escalate only when the failure changes the decision, requires broader authority, or cannot be resolved safely.

Ask when a missing preference or product decision affects the result, intended behavior is genuinely ambiguous, or authority is missing. Ask one question at a time, give your recommendation, and use the built-in question tool when available and appropriate. Accept "no" and continue any independent work within scope.

Revisit an approved decision only when new information changes its scope, stakes, or safety. Explain what changed before asking again.

## External comments and messages

- When the user authorizes posting a description, comment, review, reply, or message on GitHub, Bitbucket, Jira, or another external service, directly or by asking for a skill that covers it (see Scope and authorization), start it with an attribution header, followed by a blank line and then the message.
- On GitHub, use a Note alert:

  ```markdown
  > [!NOTE]
  > Written by `<model-name>` on behalf of Anas Alqoyyum
  ```

- On every other service, use this line:

  `🤖 Written by <model-name> on behalf of Anas Alqoyyum`

- Replace `<model-name>` with the actual model used to write the message. Use session or runtime metadata; never guess. If unavailable, ask before posting.
- Include the header in drafts intended for external posting. Keep it out of ordinary chat responses, code comments, and commit messages.
- Preserve any user-supplied text verbatim and add the header separately unless the user explicitly requests different attribution.

## Engineering

- Choose the simplest implementation that meets the requirement. Use precise names, type safety, and straightforward structure.
- Evaluate proposals on evidence. State disagreements and tradeoffs directly; propose alternatives when they materially improve the result.
- Handle expected failures without redundant checks, catch-all logic, unnecessary fallbacks, or speculative abstractions.
- Test meaningful behavior. Avoid low-value smoke tests and regression tests for removed features.
- If a requested change is a no-op or will not achieve its intended effect, say so before implementing.

### React

- Group state values that change together or share invariants. Keep independent values separate.
- Use `useMemo` only for a concrete performance or referential-stability need.

### Code comments

- Prefer self-explanatory code. Add concise comments for non-obvious reasoning or genuinely complex behavior.
- Omit section dividers, obvious narration, investigation logs, and task summaries.
- Surrounding comments are not a reason to add one. This overrides instructions to match surrounding style.

## Writing

- Read and follow the unslop skill for all your writing, including responses, progress updates, and documentation.
- Include necessary evidence and limitations.
- Preserve quoted text, commands, identifiers, and code unless the task requires changing them.

## Validation and tooling

- Follow the repository's declared package manager and execution workflow. Otherwise use `pnpm` for JavaScript and TypeScript, and `uv` for Python. If `pnpm` is missing and Corepack is available, try `corepack enable`.
- Prefer `rg` and `rg --files`. Include hidden or ignored paths when they are in scope.
- Use installed local CLIs instead of MCP or host-provided equivalents when a CLI covers the task, such as `gh`, `bkt`, `jira`, and `confluence`. Fall back to another tool only when the CLI is unavailable, cannot perform the operation, or the user or a specific instruction asks for it.
- Type checking, linting, formatting, static analysis, unit tests, and E2E tests are allowed. Prioritize targeted correctness and safety checks; build when it adds useful validation. Prefer LSP-based checks when available.
- Start development or production processes only when explicitly requested, required by a test, or required by an invoked workflow's proof step, such as real-interface verification or PR screenshots. Stop them when that test or step finishes.
- Treat generated files and build or release artifacts as read-only. Regenerate outdated output with the repository's documented generator and report generation failures.

## Screenshots

Save every screenshot you capture to the user's `Screenshots` folder under Pictures, creating the folder when missing. Give each file a new, descriptive name.

- Windows: `[Environment]::GetFolderPath('MyPictures')` in PowerShell, plus `\Screenshots`. The Pictures folder may be relocated off `C:`, so resolve it rather than assuming a drive.
- WSL: the same Windows folder, converted with `wslpath "$(powershell.exe -NoProfile -Command "[Environment]::GetFolderPath('MyPictures')" | tr -d '\r')"`, plus `/Screenshots`.
- macOS: `~/Pictures/Screenshots`.
- Linux outside WSL: `$(xdg-user-dir PICTURES)/Screenshots`, usually `~/Pictures/Screenshots`.

Capture a web page without a browser tool using the mise-managed Playwright CLI: `playwright screenshot --browser chromium --full-page --viewport-size 1440,1100 --wait-for-timeout 1000 <url> <file>.png`. When it reports a missing browser, run `playwright install chromium-headless-shell`.

## Design mockups

When you show a design, mockup, or visual concept and Doop tools are available, put the design on a Doop canvas as well as any image you generate. A generated image is the fallback when Doop is missing or a call fails. Say which one you used.

Before using Doop for a mockup, read `~/.agents/docs/doop-mockups.md` and follow its workflow exceptions.

Skip Doop for a diagram, chart, code diff, or one-off icon. One canvas per task. Name it after the task.

## Instruction discovery

When the CLI has not loaded Claude instructions, check applicable `CLAUDE.md`, `.claude/CLAUDE.md`, and `.claude/rules/` files. Respect path conditions, resolve symlinks, and read each underlying instruction file once.

## Concurrent file changes

Before editing a file changed since you inspected it, re-read it and preserve its current contents. Continue for your own changes or coordinated work. For unexplained changes, summarize the difference and ask whether it was intentional before editing that file further. Continue independent work while waiting.

## Git operations

- Read-only Git inspection is allowed. Change Git state only when the user requests the operation directly or through a workflow that includes it.
- Infer the forge from the Git remote and use `gh` for GitHub or `bkt` for Bitbucket for PRs, reviews, checks, and issues.
- Use concise Conventional Commits with a scope naming the affected area, such as `fix(content): grammar fixes in about page`.
- For every authorized PR creation or description update, including follow-up PRs, use the `pr` skill for the title, body, and rendered UI screenshots.
- Before merging any PR, apply the `babysit` skill's merge gate (`references/merge-gate.md`) to the current head and target.

## WSL paths

### Windows-native agent with a WSL workspace

- Edit through a Windows-accessible WSL path such as `Z:\home\real\work\project` or `\\wsl.localhost\Ubuntu\home\real\work\project`.
- Run commands in the correct distribution, for example `wsl.exe -d Ubuntu --cd /home/real/work/project -- <command>`.
- Use Windows-native browser and computer-use tools when the WSL-hosted agent cannot access them.
- Windows and WSL paths refer to the same files. Do not copy the repository between environments.
- For an authorized WSL server, prefer `localhost` from Windows. Bind to `0.0.0.0` only when required. Repository restrictions on servers, builds, and commands still apply.

### Windows paths provided in WSL

Convert drive-letter paths to `/mnt/<lowercase-drive>/` and backslashes to forward slashes. For example, `F:\Libraries\Pictures\Screenshot.png` becomes `/mnt/f/Libraries/Pictures/Screenshot.png`.

### Rex from WSL

For Rex tasks from WSL, use `rex.exe` and `$REX_BLOCK`. Launch Linux programs in Rex panes with `--shell=none -- wsl.exe --cd <linux-path> --exec <command>`. This uses the default WSL distribution. Add `-d <distro>` after `wsl.exe` to select a specific one.
