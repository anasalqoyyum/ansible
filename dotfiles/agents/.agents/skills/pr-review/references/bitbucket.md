# Bitbucket with bkt

`bkt` covers Bitbucket Cloud and Data Center. Run `bkt auth status` once to see which one you are on. Outside a repo the active context covers, add `--workspace <slug> --repo <slug>` (Cloud) or `--project <KEY> --repo <slug>` (DC).

## Read

```bash
bkt pr view <id>                                  # title, branches, reviewers, description
bkt pr view <id> --json --jq '.pull_request.source.commit.hash'   # head SHA (may be short)
git ls-remote origin <head-branch>                # full head SHA
bkt pr checks <id>                                # build statuses on the head commit
bkt pr diff <id> --stat                           # changed files
```

Comments come back as `.comments[]` under a top-level object, not as a bare array:

```bash
bkt pr comments <id> --details --json | jq -r '.comments[]
  | select(.deleted==false)
  | [.id, (.parent.id // "-"), (.resolution != null), (.user.display_name),
     (.inline.path // "-"), ((.inline.to // .inline.from) // ""),
     (.content.raw | gsub("\n";" ") | .[0:200])] | @tsv'
```

`parent` is null on a thread root. `resolution` is null until someone resolves the thread, so bot summaries and general comments also read as unresolved; judge them by content. Data Center does not report resolution at all.

### Failed pipeline steps (Cloud)

`bkt pr checks` gives the pipeline URL; its number is the last path segment.

```bash
bkt api "/repositories/<ws>/<repo>/pipelines/<number>/steps/" \
  | jq -r '.values[] | [.uuid, .name, (.state.result.name // .state.name)] | @tsv'
bkt api -H "Accept: application/octet-stream" \
  "/repositories/<ws>/<repo>/pipelines/<number>/steps/<step-uuid>/log" > step.log
```

The log endpoint answers 406 without that `Accept` header. Check whether a failing test touches the PR's files before blaming the PR.

## Post

Write each body to a file first; `--text "$(cat file)"` keeps the Markdown intact.

```bash
bkt pr comment <id> --file <path> --to-line <n> --text "$(cat c1.md)"    # inline, new side
bkt pr comment <id> --file <path> --from-line <n> --text "$(cat c2.md)"  # inline, removed line
bkt pr comment <id> --text "$(cat summary.md)"                           # summary
bkt pr comment <id> --parent <comment-id> --text "$(cat reply.md)"       # reply in a thread
```

Check the anchors after posting:

```bash
bkt pr comments <id> --json | jq -c '.comments[-3:][] | {id, inline}'
```

## Verdict and threads

```bash
bkt pr approve <id>
bkt api "/repositories/<ws>/<repo>/pullrequests/<id>/request-changes" -X POST   # Cloud only
bkt pr comments resolve <id> <root-comment-id>
```

`resolve` takes the thread root ID; a reply ID fails.
