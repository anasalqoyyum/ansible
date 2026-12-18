---
name: swarm
description: 'Use for "swarm this" or an explicit request to split work across parallel agents and consolidate their findings. Use arena for competing designs with a winning implementation.'
---

# Swarm

Define the question, the required evidence, and what counts as complete. Use [delegation](../lazy/references/delegation.md) to resolve the lineup and run workers.

- Default to distinct assignments. Map each question or file set to one owner. Give each worker the same baseline, its scope, the completion check, and the requested return format.
- For an explicit race, give workers identical briefs and choose how to judge before launch. For first success, independently reproduce the winning result before stopping redundant workers. For ranking, wait for all results and compare against the same baseline.
- Start independent assignments together. Keep dependent changes serial. Have workers return findings, evidence, affected paths, and anything they could not check.
- Account for every assignment. Resolve disagreements with a direct check. Deduplicate findings by cause and identify gaps from missing or failed workers. For implementation, integrate in dependency order and test the combined behavior.
- Return one answer with the evidence, coverage gaps, and any remaining decision. Identify unfinished work even if other workers succeeded.

Adapted from [pstack swarm](https://github.com/cursor/plugins/tree/6ddd43568b1b1629fa4a51a7e834324e8fae88eb/pstack/skills/swarm). [MIT notice](../pstack-license.txt).
