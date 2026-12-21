# PR screenshots

Embed screenshots in PRs that change rendered UI. Uploaded images are visible to everyone who can read the repository, so inspect each one and crop out tokens, emails, and customer data first.

## Capture

- Use the project's capture skill or tooling when it has one. Otherwise follow the global screenshot instructions.
- Capture the smallest element that shows the change, at the viewport the change targets. Add a narrow width when the layout responds to it.
- For a fix or restyle, capture before and after with the same state, size, and data.
- Look at every image before publishing it. A capture of empty mock data or a loading state shows nothing; fix the setup and retake it.
- When the real page needs credentials or would show customer data, capture against seeded or mocked data: a disposable local database, invented records, or the test fixtures.
- If capture or hosting remains blocked, add a `Missing evidence:` line to the PR body naming each missing screenshot and why.

## Layout

- Embed a single screenshot directly under its caption with `![<alt>](<path-or-url>)`.
- Put multiple screenshots in a Markdown pipe table when the forge renders images inside table cells cleanly. GitHub and Bitbucket both support standard `![<alt>](<path-or-url>)` syntax inside pipe tables.
- Use native Markdown image syntax inside table cells, because Bitbucket Cloud strips raw HTML.
- Keep each table row on one line, leave a blank line before and after the table, and escape any `|` character inside alt text or URLs.
- For multiple sections or states, use a two-column table:

```markdown
| Section | Attachment |
| --- | --- |
| Login | ![Login screen](<path-or-url>) |
| Register | ![Register screen](<path-or-url>) |
```

- For before and after UI comparisons on GitHub, place them side by side in `| Section | Before | After |`. On Bitbucket, use the two-column `| Section | Attachment |` table with rows such as `Before` and `After`, or `Settings before` and `Settings after`, so only one column holds images.
- When a forge, template, or target renderer does not render images inside tables cleanly, fall back to stacking labeled `![<alt>](<path-or-url>)` embeds line by line.

## Host and embed

Uploading screenshots for a PR you are authorized to create or edit is part of that publication.

When you only draft the body for the user to paste, upload nothing. Leave image references out of the draft, note which screenshots are missing, and give the user the local paths separately so they can add the images themselves.

### GitHub

Use [`gh --attach`](https://docs.github.com/en/github-cli/github-cli/attaching-files-with-github-cli), added in GitHub CLI 2.99.0. It works on GitHub.com and GitHub Enterprise Cloud (`ghe.com`) with push access to the target repository, and not on GitHub Enterprise Server. Confirm the flag with `gh pr create --help`.

In the body file, reference each image by its absolute path, with descriptive alt text: `![Settings before the spacing fix](/home/me/Pictures/Screenshots/settings-before.png)`. Pass the same absolute path to `--attach`, one flag per image. Do not write `~` in the body file, because only the shell expands it. Wrap a path that contains spaces in angle brackets: `![Settings after](</mnt/c/Users/Jo Doe/Pictures/Screenshots/settings-after.png>)`.

In this example, `$shots` holds the absolute path of the screenshots folder:

```sh
gh pr create --repo "$repo" --base "$base" --head "$head" --title "$title" \
  --body-file pr.md --attach "$shots/settings-before.png" --attach "$shots/settings-after.png"
gh pr edit "$pr_number" --repo "$repo" \
  --body-file pr.md --attach "$shots/settings-before.png" --attach "$shots/settings-after.png"
```

For creation, push the intended branch first, keep the intended base and head, and add `--draft` if requested. GitHub CLI replaces each matching reference in place, including inside Markdown table cells, and keeps its alt text. It appends any attached file the body does not reference. Read the published body back with `gh pr view "$pr_number" --repo "$repo" --json body --jq .body` and confirm each image has a hosted URL in the intended position, with no local paths or duplicate embeds.

If the PR is created through a tool that cannot attach files, publish the body without the local image references, then add the screenshots with `gh pr edit "$pr_number" --repo "$repo" --attach <file>`, which keeps the existing body and appends them.

If `gh` exits nonzero, uploads or the PR write may have failed. Check whether a PR exists and read its live body before retrying:

- **The intended body was not published:** no PR exists, or the live body is still the old one. This happens when nothing uploaded or when the create or edit request itself failed. A failed `gh pr edit` may still have applied other requested fields, such as the title. Fix the problem and rerun the original command. If hosting stays blocked, publish the body without the local image references.
- **The intended body was published with some local paths:** repair it right away. Do not rerun with the original body file, because that file still holds local paths and would overwrite the hosted URLs. The error may not name every failed file, so list every screenshot the live body still references by local path, then run `gh pr edit "$pr_number" --repo "$repo"` with one `--attach` flag per listed file and no body flag. `gh` rewrites those references in the live body. Read the body back again. If uploads stay blocked, save the live body to a file, remove the unresolved local references, and publish it with `gh pr edit "$pr_number" --repo "$repo" --body-file <file>`.

### Bitbucket Cloud

- Upload with `bkt repo downloads upload <files>... --json` and embed each returned `url` as `![<what it shows>](<url>)`.
- Name files `<branch-slug>-<state>-<width>px.png` so two PRs never share a name. Downloads replaces a file with the same name.

## Keep them current

A screenshot describes one head. When a later commit changes the UI it shows, retake it under a new file name, replace the embed in the description, and drop screenshots of states the PR no longer produces.
