---
name: architect
description: Sketch types, signatures, and module boundaries before writing code. Use for /architect or non-trivial changes where jumping to code would lock in the wrong shape.
disable-model-invocation: true
---

# Architect

Before writing code, trace every system the change touches, then sketch two structurally different shapes for it (types, signatures, module boundaries, state ownership) and pick the one where each piece of state has one owner, each task has one way to do it, and callers need to know least. Redesign instead of patching if workarounds repeat.

## Design a deep module

Compare what each caller must know about configuration, ordering, errors, and invariants. Prefer a small interface that keeps those rules in one place. Imagine deleting the module. If the rules would spread across callers, the module earns its place. If the complexity disappears, consider removing the wrapper.

Exercise behavior through the same interface callers use. Pass in dependencies where behavior actually varies. Add an adapter when a second implementation has a concrete use, such as a local test substitute for a remote service. Keep internal test seams private. When moving behavior behind the interface, replace redundant tests of internals with tests of observable results.

For a large or contested design, compare independent candidates using the current session model or pressure-test the sketch with `interrogate` before implementing.
