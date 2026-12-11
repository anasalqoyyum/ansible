# PR screenshots

Embed screenshots in PRs that change rendered UI. Inspect each image and crop out tokens, emails, and customer data before upload.

## Capture

- Use the project's capture skill or tooling when it has one. Otherwise follow the global screenshot instructions.
- Capture the smallest element that shows the change, at the viewport the change targets. Add a narrow width when the layout responds to it.
- For a fix or restyle, capture before and after with the same state, size, and data.
- Look at every image before publishing it. A capture of empty mock data or a loading state shows nothing; fix the setup and retake it.

## Host and embed

Uploading screenshots for a PR you are authorized to create or edit is part of that publication.

### GitHub

Use [`gh --attach`](https://docs.github.com/en/github-cli/github-cli/attaching-files-with-github-cli) on GitHub.com with repository push access. Check `gh pr create --help` or `gh pr edit --help` for `--attach`. GitHub CLI added it in 2.99.0.

In the body file, use descriptive alt text and the same path passed to `--attach`, for example `![Settings before the spacing fix](./before.png)`. For relative paths, run from the directory containing the body file and resolve the image paths from there. Pass one flag per image and keep the PR's intended base, head, and draft state:

```sh
gh pr create --repo "$repo" --base "$base" --head "$head" --title "$title" \
  --body-file pr.md --attach ./before.png --attach ./after.png
gh pr edit "$pr_number" --repo "$repo" \
  --body-file pr.md --attach ./before.png --attach ./after.png
```

For creation, push the intended branch first and include `--draft` if requested. GitHub CLI replaces matching local references with uploaded URLs and preserves the alt text. Read the published body back and confirm each image has a hosted URL in the intended position, with no local references or duplicate embeds.

If the command fails, check whether it already created or updated the PR before retrying. Keep successful embeds and retry only missing images. If the flag or uploads are unavailable, leave out local image links, preserve any valid hosted embeds, and give the user the local paths privately so they can drag the missing images into the description.

### Bitbucket Cloud

- Upload with `bkt repo downloads upload <files>... --json` and embed each returned `url` as `![<what it shows>](<url>)`.
- Name files `<branch-slug>-<state>-<width>px.png` so two PRs never share a name. Downloads replaces a file with the same name.
- Upload only what every repository reader may see.

## Keep them current

A screenshot describes one head. When a later commit changes the UI it shows, retake it under a new file name, replace the embed in the description, and drop screenshots of states the PR no longer produces.
