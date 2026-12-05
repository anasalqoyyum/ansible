---
name: architect
description: Sketch types, signatures, and module boundaries before writing code. Use for /architect or non-trivial changes where jumping to code would lock in the wrong shape.
disable-model-invocation: true
---

# Architect

Before writing code, trace every system the change touches, then sketch two structurally different shapes for it (types, signatures, module boundaries, state ownership) and pick the one where each piece of state has one owner, each task has one way to do it, and callers need to know least. Redesign instead of patching if workarounds repeat.

For a large or contested design, compare independent candidates using the current session model or pressure-test the sketch with `interrogate` before implementing.
