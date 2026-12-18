# Reviewer routes

Follow [shared delegation](../../lazy/references/delegation.md) for model selection, T3 and herdr-core. Keep the reviewer in the current checkout so it sees uncommitted and untracked files. Reviewers never watch PRs or delegate.

Inside T3, launch one fresh review task per round. Include the current snapshot and finding ledger. Outside T3, an idle CLI reviewer can continue with the updated brief and ledger. Read the completed verdict for the current snapshot before advancing.

Use the following alternatives only outside T3 when the selected route supports the required model and effort.

## Native Codex

When native delegation is the selected route, use the exposed subagent tools,
such as `spawn_agent` and `wait_agent`. Set the required model and effort using the
current schema. Use a fresh child when inheriting history would override those
settings. Supply the full review brief, collect its actual answer, and use the
supported follow-up tool for later rounds. No separate client is needed when
the native route supports the required reviewer configuration.

## Native Claude Code

Use Claude Code's `Agent` tool only when it supports the required reviewer model
and effort. For a foreground review set `run_in_background: false` and collect
the returned answer. Its native Claude model selection does not run GPT models.
When a GPT reviewer is required, use authorized herdr-core with Codex or Pi,
or the managed Herdr route below; do not substitute a Claude reviewer.

## Native Pi with pi-durable-subagents

When the installed extension exposes `Agent`, use an investigation role such as
`Explore` with the full review brief, a provider-qualified `model`, required
`thinking`, `run_in_background: false`, and `inherit_context: false`. Leave
worktree isolation off so the review includes the parent's working-tree changes.
Inspect a custom role's tools and instructions before using it.

Collect the full result with `get_subagent_result` when needed. Continue the
same child using `Agent` with `resume` and the next prompt; omit new model and
role arguments because the child retains its configuration. Failed or stopped
results are not approval. If the extension is absent, use an authorized Herdr
route rather than inventing a built-in Pi subagent tool.

## Managed Herdr TUI

Use `herdr` only when the user requests or permits that route and `HERDR_ENV=1`.
Check `herdr agent --help`. Select a client that supports the required reviewer
model and pass its native arguments after `--`. Start a uniquely named reviewer
in a sibling pane in the same checkout. Use `herdr agent prompt` with `--wait`,
then read the verdict. Inspect any blocked prompt before taking further action.
Reuse and clean up only the reviewer this task started. Outside a managed pane,
use core or a supported native route. Do not control another focused session.
