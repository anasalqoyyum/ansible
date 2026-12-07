# PR screenshots

A PR that changes rendered UI shows reviewers the changed UI. A file path on the author's machine shows them nothing, so each screenshot is uploaded and embedded in the body.

## Capture

- Use the project's capture skill or tooling when it has one. Otherwise follow the global screenshot instructions.
- Capture the smallest element that shows the change, at the viewport the change targets. Add a narrow width when the layout responds to it.
- For a fix or restyle, capture before and after with the same state, size, and data.
- Look at every image before publishing it. A capture of empty mock data or a loading state shows nothing; fix the setup and retake it.

## Host and embed

| Host | Upload | Embed |
| --- | --- | --- |
| Bitbucket Cloud | `bkt repo downloads upload <files>... --json`, then take each `url` from the output | `![<what it shows>](<url>)` |
| GitHub | No CLI or API uploads PR images | Report the local paths and ask the user to drag them into the description |

Bitbucket Downloads replaces a file with the same name and is visible to everyone with repository access:

- Name files `<branch-slug>-<state>-<width>px.png` so two PRs never share a name.
- Upload only what every repository reader may see. Crop out tokens, emails, and customer data first.

Uploading the screenshots for a PR you are authorized to create or edit is part of that publication.

## Keep them current

A screenshot describes one head. When a later commit changes the UI it shows, retake it under a new file name, replace the embed in the description, and drop screenshots of states the PR no longer produces.
