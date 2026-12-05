# 0011. Integrate in `dev`; release to `main` only through a `dev → main` pull request
- Status: Accepted
- Date: 2026-12-03
- Linear: ICK-9

## Context
GitHub's default branch is `dev`, but the skills, CI and `red-first` assumed `main`: agents
branched from `origin/main` and opened PRs against it, while some merged PRs landed in `dev`
(PR #9) and had to be carried over by hand (PR #10). A branch created with
`git switch -c X origin/main` also tracks `main`, so a plain `git push` once wrote straight to
`main` (ICK-6). With three people and their agents merging several PRs an hour during the
hackathon, `main` needs to stay the version that demos.

## Decision
We will integrate every change in `dev`. Feature, fix, docs and swarm branches start from
`origin/dev`, and their PRs (and the bottom layer of a stack) target `dev`. `main` receives
changes only through a `dev → main` pull request that a person opens and merges when `dev` is
green and demoable. Agents never push to or merge into `main`; merges into `dev` stay with the
person, as before (an `ask` rule).

## Alternatives considered
- **Trunk-based on `main`, no `dev`**: fewer steps, but every merge reaches the demo branch at
  once, and GitHub's default branch would have to change.
- **Keep both without a rule**: what we had; PRs split between the two and needed manual
  carry-overs.

## Consequences
- Every skill, `make red-first` and the docs say `origin/dev`; CI also runs on pushes to `dev`.
- `pr.sh` treats `dev` (the default branch) and `main` as trunks: a release PR and the PRs on
  `dev` are not stack layers (`tests/repo/test_pr_sh.py`).
- `bash_guard.py` already refuses merges into `main` and destructive pushes to both branches.
  The GitHub ruleset on `main` and `dev` (ICK-7) is what stops direct pushes for people.
- A commit that reaches `main` some other way must be brought back with a `main → dev` PR.
