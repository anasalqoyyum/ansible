---
name: ketchup
description: Use for "catch up", "catch me up", or a request to recap this session or a named PR or issue. Explain in plain language whether the work still matters, where it stands, and what to do next.
---

# Ketchup

Default to a session recap. Focus on the named work or the current conversation. If the user asks only for changes since a message or checkpoint, use the shorter update below.

Keep both modes read-only. Do not edit files, rebase, start jobs, or post messages. Use short sentences and everyday words. Explain what changed for the people affected. Use existing visuals only when they make the change easier to understand.

## Check the facts

Use the conversation to identify the original problem, decisions, and relevant branches or tickets. Check local changes and branch history with Git. Use `gh` for GitHub, `bkt` for Bitbucket, and `jira` for linked Jira issues. Verify the PR's current head, checks, reviews, and unresolved requests. If a check is unavailable, say what you could not verify. Treat earlier reports as clues, not live status.

## Session recap

Compare the original goal with the current target branch and latest issue discussion. Look for a fix that already shipped, a replacement, or a change in requirements. An open PR alone does not prove the problem remains.

Keep the reply to one screen. Use these headings in order.

- **Still needed?** Answer yes, partly, no, or unclear. Give the strongest evidence.
- **What this is** Explain the problem and why it still matters or stopped mattering in one sentence.
- **Where it's at** Link the PR or issue. Say what's built, whether it has been rebased or reworked, and where tests and reviews stand. Distinguish local work from what reviewers can see. Omit fields that don't apply.
- **What's left** Give one to three bullets on real blockers or remaining work. If nothing remains, say so.
- **Next step** Lead with one recommended action or one decision with your preferred option first. If the work is complete, say no action is needed.

## Changes since a checkpoint

Use the requested checkpoint or the user's previous message. Include any outstanding decision only the user can make, even if it predates the checkpoint. Leave work you can do yourself out of the action items.

### Write the update

Spend words on the calls, not on the story. Keep what happened under 100 words, not counting pictures, and shorter when less happened. Leave out work that changed nothing for the user. Give each item about 30 words. Let the reply grow with the number of items. Never cut items or shrink them to stay under a word count, and never replace a list with a count or an item with a bare link. A link can add depth, but the reply alone must be enough to decide.

Open with one short sentence that names what waits on the user, or says nothing does. The action items give the detail. If nothing happened and nothing waits on the user, say so and stop.

Then show what happened, pictures first. Embed inline the screenshots and videos the work produced, then any diagram that explains a change. Then sum up in one short bullet per thing the user asked for: what came of it, and whether it is done, still running, failed, or not checked. Write each line the way you would say it out loud ("Search was slow from a missing index", not "Search review: done"). Name any bug found and fixed on the way. Each line must stay true when read alone. Never mark something done that still waits on the user, and leave out anything the action items say. Under the summary, give at most three short lines that change what the user knows or must do. Then name in one line any work left that you can do yourself.

Then list the action items. Ask the call the user owns, such as merge, approve, or pick, and give your pick. A step you would take first goes in your pick, along with anything that must happen first or cannot be undone. Give the number or link of each PR, issue, or agent a call is about, including in a call between options.

Fit the shape to the call. A call about one item is one bullet: the call, your pick, what it changes for users, the evidence behind your pick, and its risk, with the item named once. When items share a call, write the call and your pick once, then give each item its own bullet, riskiest first: its link and name, what it changes for users, the evidence behind your pick, and its risk. Name an item's pick only where it differs from the call's. Give each item's risk even when it is low. Say what waiting costs only when it is more than a delay, such as a deadline or lost data.

For a call between options, give every option the work weighed, each with what it gets the user and what it costs, and the current state when there is one. Those costs are the call's risk, so add no separate risk line. When the screenshots above show the options, write each option's gain and cost under its screenshot.

### Visuals

A visual is a picture: a screenshot, a video, a Mermaid diagram, a rendered chart, or a generated image. A Markdown table is not a visual, even with before and after columns.

When something is easier to grasp as a picture than as sentences, draw it: how a design or system works, a PR stack or dependency chain with each PR's state, a before and after of a fix, or options side by side. Never draw a status list, a list of action items, or boxes with nothing connecting them. Never give a fact twice, in text or across visuals.

Keep each visual small enough to read at a glance: at most six boxes, with at most eight words in each. Write labels as plain words a person would say, not tags like "Tests: pass". A fact that needs a sentence belongs in the text, or nowhere.

Embed screenshots and videos inline when the change is visible, not only as links. If a visible change has none, mark its summary line "No screenshot yet" and say what changed on screen. Draw diagrams and charts only from facts you have. Never invent a number, and never draw or generate a picture of a screen you did not capture. Link only artifacts that exist.
