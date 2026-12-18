---
name: herdr-core
description: Use when the user explicitly requests herdr-core or its hc CLI, or when a workflow selects hc for an external CLI agent such as a sol-loop reviewer outside T3 Code.
---

Use `hc` for herdr-core. For the older Herdr terminal multiplexer, use its own CLI help.

Inside T3 Code, follow the host's delegation rules. Keep T3 reviews on its orchestrator.

Outside a core terminal, if `HC_TERMINAL_ID` is unset and the user has not already authorized core for this work, ask once per session before using it.

Read `hc --skill` before using core. For the Herdr window, spaces, tabs, layouts, or mods, also read `herdr-app --skill`.
