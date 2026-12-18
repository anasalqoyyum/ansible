# Delegation

## Resolve the request

Follow host policy and the user's scope. Keep the parent as coordinator. Pass the authorized limits, inputs, ownership, checks, and expected output to each child. Include the user's authorization verbatim for any consequential action. Workers must preserve other people's changes. Keep integration and publication with the parent unless explicitly assigned.

Parse each requested entry as a model, optional effort, and optional harness. For example, "spawn Sol 6.2 High, Neon 4 High, Opus 5.5 High for arena" requests three candidates. Preserve the versions and apply High separately to all three. A harness such as Codex, Claude Code, or AGY selects a provider. A model name alone does not establish the provider.

Resolve the entire lineup before starting. Match display names or advertised aliases to available IDs, ignoring case and spacing. Verify each effort against that model's supported choices. If a requested match is missing or ambiguous, identify the affected entry and ask for one decision with available options. Never silently drop a candidate, version, or effort. Without an explicit choice, inherit the session defaults unless the selected workflow specifies otherwise and policy permits it.

## Workspace and results

Read-only workers can share the checkout. Keep review inputs stable, including untracked and uncommitted work. For competing edits use separate scratch copies or authorized worktrees from the same baseline. Worktrees start from a commit and omit dirty files. Include relevant local changes in each isolated copy before comparison. If isolation is unavailable, collect independent proposals and let the parent implement the selected result within scope.

Identify each worker by its returned ID and record its assigned model, effort, output location and status. A timeout or idle terminal does not establish completion. Inspect the result and verify the artifact. Report failed, blocked or missing results. Preserve work until collected and clean up only resources owned by this run.

## T3 Code

Use the T3 orchestrator inside T3. Do not bypass unavailable providers or permissions with external CLIs.

1. Inspect `orchestrator_capabilities` and the current `delegate_task` schema. Resolve each entry against providers available in the target environment. Set `target.providerInstanceId`, `target.model`, and the advertised effort key and value in `target.options` for explicit selections. Omit unspecified overrides. Option IDs vary by provider.
2. Submit one `delegate_task` per assignment. Use `mode: async` for parallel work. Set `isolation: shared` for a review of the current working tree and `isolation: worktree` only for authorized separate checkouts. Include the full task and limits in the brief. A role label does not enforce filesystem restrictions.
3. Follow each returned `next` instruction. Use `task_status` as directed. A wait timeout leaves the task running. Collect the existing result before retrying. Send a fresh task the needed artifacts if a follow-up cannot resume its predecessor.

## Outside T3

Honor explicit client choices. Prefer an available native tool for ordinary delegation and authorized `hc` for external CLI agents or sol-loop reviewers. Check the current tool schema and CLI help for model and effort support. Report unsupported configurations rather than changing them.

## Herdr-core from Codex, Claude Code, or Pi

Outside T3, prefer [herdr-core](../../herdr-core/SKILL.md) when `hc` is installed
and authorized. Follow that skill's session consent and CLI instructions, then
read `hc templates`.
Use a fitting template only if its actual command selects the required model
and effort. If no template fits, start an interactive worker directly.

Use a unique task-owned terminal name, the exact checkout path, and a complete
task brief. Pass prompt text as one argument. These examples use review briefs.
For implementation, use the authorized
client permissions in the assigned isolated directory.

```bash
hc run --bg --name "$worker_name" --cwd "$repo_path" codex --no-daemon --model "$worker_model" -c "model_reasoning_effort=\"$worker_effort\"" --sandbox read-only "$review_brief"
```

Codex requires `--no-daemon` under core so commands run inside its terminal.
Alternatively, select a model from Pi's registry and use its provider explicitly:

```bash
hc run --bg --name "$worker_name" --cwd "$repo_path" pi --provider "$worker_provider" --model "$worker_model" --thinking "$worker_effort" --tools read,bash --no-mcp "$review_brief"
```

For Claude Code or Antigravity, verify the client supports the requested model
and effort before using the matching interactive command. Check `agy models`
for AGY. For reviews, include the read-only and no-delegation limits explicitly.
A prompt alone cannot enforce filesystem restrictions.

```bash
hc run --bg --name "$worker_name" --cwd "$repo_path" claude --model "$worker_model" --effort "$worker_effort" "$review_brief"
hc run --bg --name "$worker_name" --cwd "$repo_path" agy --model "$worker_model" --effort "$worker_effort" --prompt-interactive "$review_brief"
```

Read the returned terminal address and startup result. When `first_message.sent`
is present and false, inspect the terminal and resolve readiness before sending
the task. Never blindly resend after an ambiguous submission failure.

Wait and collect through the returned address:

```bash
hc wait "$worker_terminal" --timeout 30
hc read --lines 160 "$worker_terminal"
```

A timeout is a check-in, not approval. Wait again while the worker is working;
use `hc wait`, not a sleep or polling loop. Inspect `blocked` or `error` output
and follow the current permission rules. Do not force input through an approval
dialog. Only accept a complete result covering the assigned scope.
For long reports, request a scratch-file result and read that artifact.

If the parent itself has a core terminal, give the worker that parent's exact
address for reports. Outside core, collect with explicit `wait` and `read`;
there is no parent terminal to receive `hc send` messages. Do not invent one.

For a later round, reuse the idle worker with `hc send --wait --timeout 30`
and the updated brief, or start a fresh one after stopping the old one.
Once its final result is accepted, `hc kill` then `hc rm` only the terminal this
task created. Leave the user's core, other terminals, and configuration intact.
Keep agents interactive; `codex exec`, `claude -p`, and `pi -p` are not this route.
