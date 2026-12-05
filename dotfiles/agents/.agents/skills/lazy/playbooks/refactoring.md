# Refactoring

You own behavioral equivalence and the simpler shape. If cleanup reveals a missing feature or real bug, split it out and ship the structural change against the pinned contract first.

1. Define the behavior that must stay stable and the structural problem the reshape removes.
2. Pin the behavior contract before moving code with a characterization test, snapshot, or equivalence harness. Typecheck and lint are not a behavior pin.
3. Name the target structure and confirm it eliminates branches or invalid states rather than adding indirection. Sketch boundaries first when the target crosses modules.
4. Write the throughput checkpoint. Separate independent moves and keep shared caller migration under one owner.
5. Subtract before adding. Delete dead code, collapse one-caller wrappers, and remove orphan references before introducing the new shape.
6. Move one coherent unit at a time, keeping the pin green after each unit. Migrate callers and delete the legacy internal API in the same wave unless compatibility is explicit scope. Spot-check every rename against strings, prose, and back-references.
7. Prove behavioral equivalence on the real artifact, run static checks, and inspect the diff for accidental feature work. Revert the change if it does not lower reader load.
8. Apply `no-comments`. Publish only when explicitly requested.

Report the preserved behavior, the behavior pin, removed concepts, new ownership shape, reader-load delta, and verification.
