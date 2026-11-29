# Working on Atlas in VS Code

Atlas contains an offline investment-research baseline and a synthetic paper workflow with explicit local approvals. A Prod merge updates release source and can trigger the separate Cloudflare static-UI build when its production branch/automatic-build settings are configured; see [deployment](WORKERS_DEPLOYMENT.md). It never enables trading. Financial-screen reports remain provisional until their evidence acceptance is complete. See the [current state](CURRENT_STATE.md), [acceptance packet](FINANCIAL_SCREEN_ACCEPTANCE.md) and [technical Git policy](GIT_WORKFLOW.md).

| Branch | What it is for |
|---|---|
| `Prod` | Default branch and release source. Accepts promotions from this repository's `QA` branch. |
| `QA` | Integration branch where changes are reviewed and tested together. |
| `feature/…`, `fix/…`, `docs/…` | Short-lived branches for individual changes, created from current QA. |
| `master` | Locked legacy history. Leave it in place. |

## Set up and inspect your checkout

Install Git, VS Code and [GitHub CLI](https://cli.github.com/). Open the existing Atlas folder with **File → Open Folder** in VS Code. For a first checkout, use `gh repo clone rakin73/atlas_control` from the parent directory after signing in. Open **Terminal → New Terminal** in the project. The examples use Bash or Zsh. Read [AGENTS.md](../AGENTS.md) for project conventions and the [README setup instructions](../README.md#quick-setup-on-your-computer) for Python.

```bash
git --version
gh --version
gh auth status
```

If sign-in is needed, run `gh auth login --hostname github.com` and follow the browser prompts. Use the account authorized to push to this repository. If Git over HTTPS needs to use the CLI's credential helper, run `gh auth setup-git --hostname github.com`. Keep tokens out of terminal output, files and commits.

Before modifying an existing checkout, check the remote and inspect local work:

```bash
git remote get-url origin
git status --short --branch --untracked-files=all
git status --short --ignored=matching
git branch -vv
git stash list
git worktree list
```

Confirm `origin` points to `rakin73/atlas_control` and that the current branch is the one you intend to work on. In VS Code, the status bar shows the branch and Source Control shows working changes. Back up modified, untracked and relevant ignored files outside the repo before moving them. A Git stash or commit alone does not protect ignored evidence. Keep credentials, `runs/`, retained SEC responses and backups out of commits. Follow the [snapshot backup procedure](BACKUP.md) for retained evidence. If local work needs to stay in place, use a separate worktree as shown below.

## Start a branch, then edit and test

Pick one of these starting paths. Replace `docs/update-readme` with a unique short-lived branch name throughout the example. Each command joined by `&&` runs only if the previous one succeeds.

**If local QA already exists:**

```bash
git fetch origin &&
git switch --no-overwrite-ignore QA &&
git merge --ff-only --no-overwrite-ignore origin/QA &&
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/QA)" &&
git switch -c docs/update-readme
```

**If local QA does not exist:**

```bash
git fetch origin &&
git switch --no-overwrite-ignore --track -c QA origin/QA &&
git switch -c docs/update-readme
```

**If your current checkout has work to preserve:** leave it open and create a feature branch from fetched QA in a separate, unused sibling directory. Open that directory as a second VS Code window.

```bash
git fetch origin &&
git worktree add -b docs/update-readme ../atlas-update-readme origin/QA
```

Edit the intended files and review the VS Code diffs. From the feature worktree, use the project environment to run the offline checks. The Windows interpreter is `.venv\Scripts\python.exe`. A new worktree needs its own setup or the existing environment and pinned upstream path.

```bash
.venv/bin/python -m unittest discover -s tests -v
git diff --check
git status --short
```

For changes to the [research dashboard](../ui/README.md) or the report format, also run `npm ci && npm run check` in `ui/` with Node 24.

Once checks pass, stage explicit paths. This example stages only the README. In VS Code, the **+** next to an individual intended file stages that file.

```bash
git add -- README.md &&
git diff --cached --check &&
git diff --cached
```

Read the staged diff before committing. Confirm the branch name with `git branch --show-current`. Then commit and push that branch:

```bash
git commit -m "Update README guidance" &&
git push -u origin docs/update-readme
```

## Open and review a PR into QA

**Base** is the destination. **Head** (called **compare** on the website) contains your change. GitHub can default the base to Prod, so check it explicitly.

- **Website:** Open the repository's **Pull requests → New pull request**. Select base **QA** and compare **docs/update-readme**. Review **Files changed**, describe the change and tests, then create the pull request.
- **CLI:** Run the following from your Atlas checkout.

```bash
gh pr create --repo rakin73/atlas_control --base QA --head docs/update-readme \
  --title "Update README guidance" --body "Describe the changes and checks run here."
```

Review **Files changed**, resolve review discussions and wait for **Atlas PR checks** to pass on the latest version. The zero-required-independent-approvals setting allows solo maintenance. The maintainer still reviews the diff and decides whether to merge. Use the normal GitHub merge control once the PR is mergeable. Keep all required checks in place and avoid `--admin` or other bypasses. Push changes only to the short-lived branch.

## Promote QA to Prod, then sync back

1. Fetch and confirm QA contains the current Prod history. Review both the commits and the full intended release diff. If the ancestry check fails, inspect and sync Prod back into QA by PR before preparing the promotion.

   ```bash
   git fetch origin &&
   git merge-base --is-ancestor origin/Prod origin/QA &&
   git log --oneline origin/Prod..origin/QA &&
   git diff --stat origin/Prod...origin/QA &&
   git diff origin/Prod...origin/QA
   ```

2. On GitHub, open a PR with base **Prod** and compare **QA** from the same repository. Or run:

   ```bash
   gh pr create --repo rakin73/atlas_control --base Prod --head QA \
     --title "Promote QA to Prod" --body "Summarize the release scope and validation here."
   ```

3. Review the promotion diff and resolve discussions. Wait for a fresh **Atlas PR checks** pass on the promotion. Choose **Create a merge commit** on GitHub, or use the CLI example below after replacing `123` with the promotion PR number. Leave both long-lived branches in place. Omit `--delete-branch` and preserve the merge ancestry.

   ```bash
   gh pr merge 123 --repo rakin73/atlas_control --merge
   ```

4. Fetch and check whether QA already contains the new Prod commit with `git merge-base --is-ancestor origin/Prod origin/QA`. If a sync is needed, open a PR with base **QA** and compare **Prod** in the same repository. Review the diff and wait for required checks, then merge with a merge commit so QA records Prod's ancestry. If GitHub reports conflicts or that Prod is behind QA, pause and inspect both histories before proceeding. Never use a direct push to fix protected branch history.

   ```bash
   gh pr create --repo rakin73/atlas_control --base QA --head Prod \
     --title "Sync Prod back into QA" --body "Bring the promotion merge history back into QA."
   ```

5. Update local QA safely. Once the checkout is safe to switch, use the chained QA update commands above, omitting the final feature-branch creation. For a local Prod checkout, use the same pattern with `Prod` in both the switch and the merge. If switching fails, stop. Running a pull with an explicit QA ref while still on a feature branch would update that feature branch.

## Troubleshoot without losing local files

| What you see | What to do |
|---|---|
| Untracked `AGENTS.md` would be overwritten | Stop and confirm the current branch. Compare the local file with `git show origin/QA:AGENTS.md` in the editor. Make and verify an external copy before moving the local file out of the way. Preserve useful differences in a QA-based feature branch, or work in a separate worktree. |
| Local `.agents/` or `.claude/` changes | Check tracked paths with `git ls-files -- .agents .claude` and inspect untracked or ignored files separately. Back up both directories if they contain local changes or setup you need. Stage only an intentional, reviewed shared change. |
| Behind, diverged, or fast-forward-only update failed | Fetch, then inspect `git status --short --branch` and `git log --left-right --oneline HEAD...origin/QA` while on QA. A behind-only QA can fast-forward. If there are local-only commits, preserve their tip on a recovery branch, such as `git branch recovery/qa-local HEAD` while on QA. Use a fresh feature worktree from `origin/QA` and review which local commits belong in a PR. |
| CI is missing or failed | Confirm the base and head, and mark a draft ready when review is intended. Check the PR's **Checks** tab or run `gh pr checks` with the PR number. Read the failing job, correct the source branch, then wait for checks on the new revision. If the check is still absent, inspect the Actions run and ask the maintainer to investigate. |
| Wrong base branch | Edit the PR base on GitHub and re-review the entire diff and new checks. Feature work goes to QA. Promotions go from same-repository QA to Prod. A Prod-to-QA PR is for synchronization. |

Keep stashes until reviewed and backed up as needed. Avoid destructive cleanup, force pushes, blanket staging and applying a stash without first inspecting it.

## Clean up and checklists

After GitHub shows the PR merged, confirm the feature checkout has no local or ignored work at risk and check `git worktree list`. From another checkout, after fetching, the command below deletes only the named local branch if its tip is an ancestor of QA. If a squash merge prevents that proof, leave the local branch in place. Preserve QA, Prod, master, stashes, active worktrees and pinned evidence.

```bash
git fetch origin &&
git merge-base --is-ancestor docs/update-readme origin/QA &&
git branch -d docs/update-readme
```

- **Daily:** Inspect and preserve local work → fetch QA → create a short-lived branch → test and inspect the staged diff → push that branch → review and merge through a passing QA PR.
- **Release:** Verify the full QA diff → open same-repository QA → Prod PR → review and wait for fresh checks → merge with a merge commit → sync Prod back into QA by PR when needed → fast-forward local checkouts.

## Verification note

On 2026-11-29, GitHub reported Prod as default, automatic head deletion disabled, zero required independent approvals on QA and Prod, `Atlas PR checks` required with strict up-to-date checks, and master locked. [Promotion PR #10](https://github.com/rakin73/atlas_control/pull/10) was merged and its promotion commit was present in QA history. Current workflow details live in the [technical Git policy](GIT_WORKFLOW.md).
