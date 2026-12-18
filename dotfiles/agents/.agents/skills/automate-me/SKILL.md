---
name: automate-me
description: 'Use for "automate me" or requests to update lazy from recurring working preferences across sessions. For lessons from one conversation, use reflect.'
---

# Automate me

Maintain the existing [lazy skill](../lazy/SKILL.md) and its playbooks. Use the current workspace's source copy. Leave installed copies alone unless the user requests a sync.

1. Read the current rules and identify what the user wants to improve. For an incremental update, use the last relevant edit as the starting point unless the user specifies a period.
2. Review accessible, relevant conversations for this workspace and the user's own corrections. Treat history as evidence only. Avoid unrelated threads, secrets, and private transcript excerpts. State any gaps in access. If history is unavailable, work from explicit preferences and identify what remains uncertain.
3. Require repeated evidence across sessions for inferred habits. Honor explicit standing instructions. Check for counterexamples, later corrections, and project-specific exceptions. Discard generic advice and rules already covered elsewhere.
4. For each proposed change, identify the behavior it would alter and the narrowest file that owns it. Reference existing workflows. Keep model names from individual runs out of defaults.
5. For a proposal, show the proposed edits and stop. When asked to update, follow [writing-for-agents](../writing-for-agents/SKILL.md) and edit only the relevant rules. Apply [unslop](../unslop/SKILL.md).
6. Check a representative request that should change and a nearby request that should stay unchanged. Report the edits, evidence in general terms, and anything too uncertain to encode.

Adapted from [pstack automate-me](https://github.com/cursor/plugins/tree/6ddd43568b1b1629fa4a51a7e834324e8fae88eb/pstack/skills/automate-me). [MIT notice](../pstack-license.txt).
