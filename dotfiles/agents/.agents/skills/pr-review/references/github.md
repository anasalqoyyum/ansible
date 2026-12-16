# GitHub with gh

Run `gh auth status` once. Outside the repo, add `-R <owner>/<repo>` to `gh pr` commands.

## Read

```bash
gh pr view <n> --json number,title,body,url,headRefName,headRefOid,baseRefName,reviewDecision,statusCheckRollup
gh pr view <n> --comments                                   # conversation comments
gh api repos/{owner}/{repo}/pulls/<n>/reviews --paginate    # review bodies and states
gh pr checks <n>
gh run view <run-id> --log-failed                           # logs of a failed Actions run
```

`gh api` fills `{owner}` and `{repo}` from the current repo.

Inline threads with their resolved state need GraphQL. Add `after:$cursor` paging when `hasNextPage` is true:

```bash
gh api graphql -F owner='{owner}' -F repo='{repo}' -F number=<n> -f query='
query($owner:String!,$repo:String!,$number:Int!){repository(owner:$owner,name:$repo){pullRequest(number:$number){
  reviewThreads(first:100){pageInfo{hasNextPage endCursor} nodes{id isResolved isOutdated path line
    comments(first:20){nodes{databaseId author{login} body}}}}}}}'
```

## Post

Post the findings and the summary as one review: the summary is the review body, the findings are its comments. Build the payload with `jq` so the Markdown needs no escaping:

```bash
jq -n --arg sha "<head-sha>" --rawfile summary summary.md \
  --rawfile c1 c1.md --rawfile c2 c2.md '{
  commit_id: $sha,
  event: "COMMENT",
  body: $summary,
  comments: [
    {path: "src/a.ts", line: 42, side: "RIGHT", body: $c1},
    {path: "src/b.ts", start_line: 10, line: 14, side: "RIGHT", body: $c2}
  ]}' > review.json
gh api repos/{owner}/{repo}/pulls/<n>/reviews --input review.json
```

- `line` must sit inside a diff hunk, or the whole review fails with 422. Use `side: "LEFT"` for a removed line.
- `event` stays `COMMENT` unless the user told you to approve (`APPROVE`) or request changes (`REQUEST_CHANGES`). GitHub refuses both on your own PR.
- `commit_id` pins the comments to the head you reviewed.

Check the anchors after posting:

```bash
gh api repos/{owner}/{repo}/pulls/<n>/comments --paginate --jq '.[-5:][] | {id, path, line}'
```

## Replies, threads, verdict

```bash
gh api repos/{owner}/{repo}/pulls/<n>/comments/<comment-id>/replies -F body=@reply.md
gh api graphql -f threadId=<thread-node-id> -f query='
mutation($threadId:ID!){resolveReviewThread(input:{threadId:$threadId}){thread{isResolved}}}'
gh pr review <n> --approve --body-file approve.md
gh pr review <n> --request-changes --body-file changes.md
```

`<comment-id>` is the numeric `databaseId`; the thread ID for resolving is the GraphQL node `id`.
