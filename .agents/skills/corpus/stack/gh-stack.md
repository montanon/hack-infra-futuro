# Stacked pull requests and gh stack
- Sources: https://docs.github.com/en/pull-requests/get-started/about-stacked-prs , https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/managing-stacked-pull-requests , https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-stacked-pull-requests , https://docs.github.com/en/pull-requests/reference/stacked-prs-cli-commands , https://github.blog/changelog/2026-07-30-stacked-pull-requests-are-now-in-public-preview/ , https://github.blog/changelog/2026-10-06-stacked-pull-requests-generally-available/ , https://docs.github.com/en/pull-requests/get-started/stacked-prs-quickstart , https://docs.github.com/en/pull-requests/tutorials/roll-out-stacked-prs
- Last verified: 2026-12-03
- Confidence: official

Why it matters here: a swarm issue ships as a stack, one layer per worker task (ADR-0010).

## Traps first

- **`gh stack link` assumes `main` as the trunk, not the repo's default branch** (seen with a
  `dev` default, 2026-12-04): always pass `--base`. Here the trunk is your personal branch
  (`--base "$(git config hif.person)"`, ADR-0013), never `dev`. Once a PR is in a stack its base is
  locked — `gh pr edit --base` fails — so a wrong trunk needs `gh stack unstack <N>`, fix the
  base, then re-link with `--base`.
- **`gh stack merge` merges without a prompt** in a non-interactive terminal (or with `--yes`),
  and it lands every layer up to the chosen PR. Agents never run it; `bash_guard.py` blocks it.
- **A stack needs linear history.** A merge commit from `main` (`gh pr update-branch`,
  `pr.sh sync`) breaks it; use `gh stack sync` or `gh stack rebase`.
- **Server-side rebases ("Rebase stack" on the web) are not signed.** If signed commits are
  required, rebase locally (`gh stack rebase`, then `gh stack push`).
- **Same repository only**: cross-fork stacks are not supported. Not in GitHub Desktop.
- **`gh` 2.90.0 or later** is needed for `gh-stack` (quickstart). The Ubuntu package ships an
  older `gh` (2.45 on 24.04): install from GitHub's own apt repository.
- **Nothing to enable.** Stacked PRs "require no setup or enablement" (rollout guide): existing
  rulesets, branch protection and CI apply to every layer, against the stack's base branch.
- **Both `gh stack init b1 b2 b3` and `gh stack link b1 b2 b3`** take branches bottom to top
  (`--help` of gh-stack v0.3.0, 2026-12-03). The swarm uses `link`: it pushes, creates the
  missing PRs with the right bases and leaves local tracking alone.
- **Merging through the REST API** needs the asynchronous merge API; it is the only merge API
  that supports stacks (changelog 2026-10-01).

## How a stack behaves

| Topic | Behaviour |
|---|---|
| Shape | The bottom PR targets the trunk (usually `main`); each PR above targets the branch below. Each shows only its own diff |
| Merge order | Bottom up. Merging a layer lands it and every layer below; the layers above stay open and are rebased and retargeted to the trunk automatically. Merging the top PR lands the whole stack |
| Merge methods | Merge commit, squash and rebase; the result equals merging each PR alone, from the bottom |
| Protections | Branch protection and CODEOWNERS apply to every layer, mid-stack ones included; requirements come from the bottom PR's base |
| CI | Workflows triggered by PRs to the default branch run for every layer |
| Merge queue | The stack enters and lands as one merge group (GA); the queue picks the merge method |
| Approvals | Since GA, "Rebase stack" keeps approvals on unchanged code, even when stale approvals are dismissed |
| Base branch deleted | GitHub retargets the stack instead of closing its bottom PR (GA) |
| Auto-merge | Still rolling out for stacks at GA (2026-10-06) |

## The CLI (`gh extension install github/gh-stack`)

Requires `gh` 2.90.0 or later (quickstart; the CLI reference's older "2.0" is out of date) and
Git 2.36 or later (CLI reference; the quickstart says 2.20, so the stricter one is used here).
Uses `gh`'s login. Supports worktrees since GA.

| Command | Does | Non-interactive use |
|---|---|---|
| `gh stack link [--base B] [--open] b1 b2 b3` | Creates or updates a stack on GitHub from branches or PRs, bottom to top; pushes the branches atomically and creates missing PRs with the right base chain; fixes wrong bases. Leaves local tracking alone | No prompt |
| `gh stack init [-b B] [branches...]` | Starts local tracking; adopts existing branches, creates missing ones; enables `git rerere` | Prompts only without arguments |
| `gh stack submit [--auto] [--open]` | Pushes every branch, creates or updates the PRs and the stack | `--auto` (or no TTY) skips the editor; new PRs are drafts unless `--open` |
| `gh stack sync [--prune] [--accept-base-change]` | Fetch, fast-forward the trunk, cascade-rebase if it moved, push, prune | "Safe to run in automation"; on divergence it aborts without pushing |
| `gh stack rebase [--upstack\|--downstack] [--continue\|--abort]` | Cascading rebase from the trunk up; conflict recovery | — |
| `gh stack push` | One atomic push, `--force-with-lease` per branch; no PR changes | — |
| `gh stack view [--json]`, `checkout --print-path`, `up`, `down`, `top`, `bottom` | Inspect and move | `switch` needs a TTY |
| `gh stack merge [N] [--squash\|--rebase\|--merge] [-y]` | All-or-nothing merge up to N | **Never by an agent** |

**Not in docs:** what `submit --auto` writes as PR bodies, and whether `gh pr edit` on a stacked
PR is supported (nothing says it is not). The swarm sets bodies with `gh pr edit` after `link`.

## Release

Public preview on 2026-07-30; generally available on all github.com plans on 2026-10-06, with
GitHub Enterprise Server support in a later release. An agent skill exists
(`gh skill install github/gh-stack`).
