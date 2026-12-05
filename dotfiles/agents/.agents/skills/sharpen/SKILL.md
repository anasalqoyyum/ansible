---
name: sharpen
description: Make a task deeper, not bigger, then rewrite the prompt. Use explicitly for /sharpen.
disable-model-invocation: true
---

# Sharpen

Produce a deeper version of the user's task, not a bigger one. Do not execute the task itself. Before rewriting the prompt, do four things:

1. Say what a top professional in this field would do here that the user is not asking for.
2. Name the rawest material they would start from instead of what has already been digested.
3. Name the specific methods and tools they would use.
4. Say what, other than you or the user, would show the result is right.

Then rewrite the user's prompt to ask for exactly that.

Have the rewritten prompt ask the agent to prototype any choice an experiment can settle and recommend an option based on what it observed. Leave product or preference choices that no experiment can settle for the user to make.
