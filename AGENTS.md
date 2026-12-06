# AGENTS.md

Instructions for AI coding agents, and for anyone else changing this repo. The project rules (standard library only, Python 3.9+, synthetic fixtures, exit codes, nothing leaves the user's machine) are in [CONTRIBUTING.md](CONTRIBUTING.md). Follow them.

## Workflow: issue → pull request → squash merge

1. **Start from an issue.** Every change begins with a GitHub issue that states the problem and the agreed approach. Use an existing one or open one (`gh issue create`). Report security problems through [SECURITY.md](SECURITY.md), never in a public issue. Give it a type, labels and fields as described in [Labels, issue types and fields](#labels-issue-types-and-fields).
2. **Branch from `main`.** Pull the latest `main` first, then create a branch named `<type>/<short-description>`, where type is one of `feat`, `fix`, `docs`, `refactor`, `test` or `chore`. Example: `fix/card-plural`. One issue per branch.
3. **Commit and test.** Use conventional commit messages (`fix: ...`, `docs: ...`). Before every push, run:

   ```bash
   python3 -W error -m unittest discover -s tests -t .
   sh -n install.sh
   ```

4. **Open a pull request** against `main`. Its title is a conventional commit message, because it becomes the squash commit. Fill in the pull request template and put `Closes #<issue>` in the body. Keep each pull request to one change.
5. **Get CI green and answer review.** Push fixes as new commits on the same branch.
6. **Squash merge.** The maintainer merges with squash merge, the only merge method this repo allows, and GitHub then deletes the branch. Agents do not merge pull requests.

## Labels, issue types and fields

Classify every issue when you open it. Ask the maintainer if you are unsure; don't invent new labels, types or field values.

**Issue type** (exactly one): `Feature` for new functionality, `Bug` for an unexpected problem, `Task` for docs, refactors, tests and chores.

**Labels** (one or more): `enhancement`, `bug`, `documentation`, `accessibility`, `question`, `good first issue`, `help wanted`. The maintainer uses `duplicate`, `invalid` and `wontfix` when closing. Dependabot applies `dependencies` and `github_actions`.

**Issue fields** (set the ones you can judge, leave the rest to the maintainer):

| Field | Kind | Values |
| --- | --- | --- |
| Priority | single select | Urgent, High, Medium, Low |
| Effort | single select | High, Medium, Low |
| Start date | date | `YYYY-MM-DD` |
| Target date | date | `YYYY-MM-DD` |

Type and labels can be set with plain `gh`:

```bash
gh issue create --type Feature --label enhancement --title "..." --body "..."
gh issue edit 12 --type Bug --add-label bug
```

Issue fields need `gh api graphql`. First look up the issue's node ID and the field and option IDs (this also lists the current labels, types and fields, so use it to check the lists above are still right):

```bash
gh api graphql -F owner=justhashim -F repo=doppelpen -F n=12 -f query='
query($owner:String!, $repo:String!, $n:Int!) {
  repository(owner:$owner, name:$repo) {
    issue(number:$n) { id }
    labels(first:50) { nodes { name description } }
    issueTypes(first:20) { nodes { name description } }
    issueFields(first:20) { nodes {
      ... on Node { id }
      ... on IssueFieldCommon { name dataType }
      ... on IssueFieldSingleSelect { options { id name } }
    } }
  }
}'
```

Then set a field. Use `singleSelectOptionId` for Priority and Effort, `dateValue` for the date fields:

```bash
gh api graphql -f issue=<issue id> -f field=<field id> -f option=<option id> -f query='
mutation($issue:ID!, $field:ID!, $option:ID!) {
  setIssueFieldValue(input:{issueId:$issue, issueFields:[{fieldId:$field, singleSelectOptionId:$option}]}) {
    issue { number }
  }
}'
```

Pull requests don't get a type or fields. `Closes #<issue>` links them to the classified issue.

## Never

- Push directly to `main`.
- Commit anything from `evals/private/`, real chat logs, personal posts or credentials.
- Merge a pull request yourself, or use merge commits or rebase merges.
