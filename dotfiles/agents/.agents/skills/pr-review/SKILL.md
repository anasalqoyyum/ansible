---
name: pr-review
description: Review a pull request on GitHub or Bitbucket as inline code comments plus a summary, each headed by severity. Use only when the user asks for a PR review, code findings on a PR, or review comments. A PR link or number alone, a recap, a status check, or a walkthrough does not request a review.
---

# PR review

A review is a set of **findings**, each one an inline comment anchored to a line of the diff, plus one **summary** comment and a **verdict**. The review is drafted in chat first and goes to the forge only after the user says to post it.

## Steps

1. **Find the PR.** Take the URL or number from the request. Otherwise look for the current branch's PR. Pick the host from the URL, else from `git remote get-url origin`: `github.com` uses `gh` ([github.md](references/github.md)), Bitbucket uses `bkt` ([bitbucket.md](references/bitbucket.md)). Read that reference now. If no PR turns up, ask for the link. Done when you know the host, number, head branch, head SHA and base branch.

2. **Read what is already there.** Read the description, every existing comment and thread (human and bot, resolved or not), and the check results. Done when you can list what others have raised and its state. Their comments shape yours:
   - A point someone else raised is theirs. Reply in their thread to agree, disagree or add evidence instead of filing a duplicate.
   - A resolved finding stays closed unless the current head still has the problem.
   - Repo instructions that limit reviewer bots (such as "only CRITICAL and HIGH") govern automated runs, not a review the user asked for.

3. **Read the diff without changing the checkout.** `git fetch origin <head-branch>`, then `git diff origin/<base>...FETCH_HEAD`. Read whole files where the hunk alone hides the behaviour. For generated code, check that the hand-written code matches the contract; skip line-by-line review of the generated output. Done when every hand-written file in the diff has been read.

4. **Verify every finding.** Each finding names a concrete failure: these inputs or this state lead to this wrong result. Trace it through the code, or run a targeted test when that is cheap and needs no checkout change. Drop anything you cannot back with evidence. Record the file path and the line on the new side of the diff, inside a changed hunk. A finding with no changed line to anchor on goes in the summary instead.

5. **Draft in chat.** Show every inline comment with its `path:line`, the summary, and the verdict, using the [format](#comment-format). Then ask whether to post. Done when the user has said to post, asked for edits, or declined.

6. **Post.** Confirm the head SHA still matches the one you reviewed; if it moved, review the new commits and redraft before posting. Write each body to a file in the scratch directory and post from the file. Post the inline comments, then the summary. List the comments back and check each one landed on its intended path and line.

7. **Act on the verdict only when told.** Approving, requesting changes, replying in threads and resolving them each need the user's go-ahead. "Post them" covers the comments only.

## Comment format

Every comment, reply included, has three parts:

1. The attribution header your global agent instructions define for that forge (a Note alert on GitHub, the `🤖 Written by` line elsewhere), with the real model name. If those instructions are missing, ask what attribution to use before posting.
2. A blank line, then an H4 heading: `#### [<Severity>] <short summary>`
3. A blank line, then the body.

Severity labels:

| Label | Use for |
| --- | --- |
| `Critical` | Data loss, a security hole, or a break in the main flow for every user |
| `High` | A bug most users of the feature will hit, or a broken contract |
| `Medium` | A bug on a reachable path that has a workaround or a narrow trigger |
| `Low` | A minor bug, a UX rough edge, or a gap that can be a follow-up |
| `Nit` | Style or naming; never blocks |
| `Summary` | The summary comment |
| `Resolved` | A reply confirming a fix, posted before you resolve the thread |

The short summary is the claim alone, at most about 60 characters: `Scheme check skipped when TLS is off, so http:// gets doubled`.

The finding body says what breaks, gives the concrete scenario, and suggests a fix. Mark a finding the PR can merge without as non-blocking in its first words.

The summary body is a few short paragraphs: one line on what the PR does well, the blocking findings with their severities, the non-blocking ones, and what would earn approval. The inline comments carry the detail. The heading of a summary names the outcome, for example `#### [Summary] One change before approval`.

## Verdict

Pick one and give the reason in a sentence:

- **Approve**: no blocking findings.
- **Request changes**: at least one blocking finding (`Critical`, `High`, or a `Medium` the user agrees blocks).
- **Comment**: only non-blocking findings or open questions, and you are not ready to approve.

When the user asks you to wait for a fix and then approve, hand the watch to the `babysit` skill. When the fix lands, verify it on the new head, reply `[Resolved]` in the thread, resolve it, then approve.
