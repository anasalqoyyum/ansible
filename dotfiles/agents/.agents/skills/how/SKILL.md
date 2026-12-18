---
name: how
description: "Use for \"how does X work\", code walkthroughs before changing something, and module interface design, testability, placement / ownership / layering questions (\"where should this live\", \"which package owns this\", \"is this the right layer\"). Explains subsystem architecture, runtime flow, onboarding mental models. Can critique architecture. Use why for motivation."
---

# How

Explore the codebase to explain how a subsystem works at the level of a senior engineer onboarding onto it. Produce a clear working mental model, not annotated source code.

If the scope is ambiguous, state your interpretation and explore. Let the user redirect.

## Explain

For a narrow question, explore directly in one pass. For a broad subsystem, spawn one read-only subagent on the current session model (or 2 to 4 parallel read-only explorers over disjoint angles when the subsystem spans multiple layers) with this brief:

> Explore the codebase and write an architectural explanation a senior engineer unfamiliar with this area can read and start working from confidently. Cover overview, key concepts, runtime flow with real file and symbol paths, where things live, and non-obvious gotchas.

Present the explanation cleanly. Light edits for conversation context are fine; do not rewrite it from scratch.

## Critique

For module design or testability, apply [the deep module checks](../architect/SKILL.md#design-a-deep-module) to the interface and its callers.

When the user asks for architectural issues or improvements, explain first, then critique boundaries and ownership, data shape and state, and changeability and risk. Separate findings into Act on, Consider, Noted, and Dismissed, and present the explanation before the critique.
