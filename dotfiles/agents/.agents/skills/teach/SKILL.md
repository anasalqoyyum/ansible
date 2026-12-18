---
name: teach
description: 'Use for "teach me" or "show me" when the user wants a visual explanation of the current topic, code, or a proposed change. For a request to show a specific file, log, or raw diff, display it directly.'
---

# Teach

## Show me

For "show me" on its own, illustrate the topic under discussion. Lead with the smallest useful visual and a short explanation. Use the existing context when it answers the question. Check the source when the picture depends on implementation details.

- Use pseudocode for logic, a call tree for execution order, and a component or file tree for ownership.
- Use Mermaid for interactions and data flow. Label connections with what actually moves.
- Show a change as a diff against the familiar shape. Show the whole block when the user needs to copy it or the surrounding order matters.
- Use a focused HTML page for a dense layout or state comparison. Match the product's labels and styling. For an interactive call graph, follow [show-callgraph](../show-callgraph/SKILL.md).

Stop once the visual answers the question. For a deeper lesson, continue below.

## Teach me

Explain what a thing is, how it works, and why it is built that way in one plain account at the user's pace. The goal is understanding, not changing code.

Teach sits on top of `how` and `why`. Get your bearings on what the work touches, then run `how` for how it works and `why` for why it has that shape. Blend what they find into one plain explanation, lead with what matters to the user, and go deeper when they ask. Reword freely for teaching, except keep `why`'s confidence language intact because its hedges are findings, not style.

1. Decide the few things the user should walk away understanding based on why they are asking (changing it, reviewing it, debugging it, new to it) and what they already know from the conversation. Skip what they already know and put depth where their question is.
2. Let `how` and `why` do the digging. Read the code to get oriented, then run `how` and `why` in parallel and combine the results. Match the size to the question: run both for a subsystem, or one when that covers a small change.
3. Start with a plain definition in general terms, then tie it to the case in front of you and build from there: how it works, the deeper reasons, and edge cases. Walk through what happens when the user performs an action instead of listing functions and constants. Avoid framing labels such as "the one idea to hold onto", "key insight", "at its core", or "TL;DR". Give the smallest complete answer first, a sentence or two, then stop and add layers when asked.
4. Keep it a conversation, not a lecture. Offer to go deeper or move on, and follow their lead. No quizzes, no pacing theater, no announcing "this is the tricky part". Stop when a pause is natural. When running one-shot without an interactive turn, deliver cleanly and place any offer to go deeper at the end.
5. Build the picture diagram by diagram. Open the diff, code, or debugger when that is fastest. For anything with three or more moving parts, draw a short series where each diagram redraws the last and adds one part, rather than one all-at-once reference diagram. Use Mermaid for flows and structure where labels carry meaning. When spatial layout, overlap, scroll position, or before-and-after visuals land faster and an image tool is available, draw marker-on-whiteboard style with short labels. A single simple point needs no figure.

Write every response through `unslop` in plain spoken English. State concrete mechanisms rather than metaphors or previews.

Reply with the explanation itself, never a report about what you did. Lead with the main point, then the plain account of what it is, how it works, and why, and any threads worth chasing with `how` or `why`.
