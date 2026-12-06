#!/usr/bin/env bash
# PR lifecycle helper for the ship skill. Thin wrapper over `gh`; reads/writes GitHub only.
#
#   pr.sh behind  [PR]                       commits the branch is behind its base (0 = current)
#   pr.sh sync [PR...]                       merge the base into the given PRs (default: all my open PRs) that are behind
#   pr.sh threads PR                         unresolved review threads: id, path:line, author, first lines
#   pr.sh reply-resolve PR THREAD_ID "reply" reply on the thread, then resolve it
#   pr.sh ready PR                           the hand-over gate: open, no conflicts, behind=0, every check green, 0 unresolved
#   pr.sh ready-stack TOP                    the gate on every layer of the stack under TOP, down to its trunk
#
# Branches (ADR-0011, ADR-0013): each person's stacks sit on their own branch (`ricky`, `seba`,
# `alonso`, `trini`), which reaches the default branch (`dev`) through a `<person> -> dev` release PR; `main`
# only receives `dev -> main` release PRs. None of these is a stack layer.
# PR_SH_RELEASE_BRANCH overrides `main`; PR_SH_PERSONAL_BRANCHES overrides the people's branches.
#
# Stacked PRs (ADR-0010) are never synced here: a merge commit breaks a stack's linear history.
# `sync` skips them; bring a stack up to date with `gh stack sync` or `gh stack rebase`.
#
# Optional: PR_SH_IGNORE_CHECKS="Name A,Name B" lists checks that never gate a hand-over
# (a preview deploy, for example). Nothing is ignored by default.
set -euo pipefail

REPO="$(gh repo view --json nameWithOwner --jq .nameWithOwner)"
OWNER="${REPO%/*}"
NAME="${REPO#*/}"
IGNORE_CHECKS="${PR_SH_IGNORE_CHECKS:-}"
DEFAULT_BRANCH="$(gh repo view --json defaultBranchRef --jq .defaultBranchRef.name)"
RELEASE_BRANCH="${PR_SH_RELEASE_BRANCH:-main}"
# Keep in step with PERSONAL in .agents/hooks/bash_guard.py (tests/repo/test_claude_hooks.py checks it).
PERSONAL_BRANCHES="${PR_SH_PERSONAL_BRANCHES:-ricky seba alonso trini}"

die() { echo "error: $*" >&2; exit 2; }

pr_field() { gh pr view "$1" --json "$2" --jq ".$2"; }

# The open PR whose base is branch $1 (the layer above it in a stack), or nothing.
pr_above() {
  gh pr list --state open --limit 200 --json number,baseRefName |
    jq -r --arg b "$1" '[.[] | select(.baseRefName == $b)][0].number // empty'
}

# The integration or the release branch (`dev`, `main`).
is_release_head() {
  [ "$1" = "$DEFAULT_BRANCH" ] || [ "$1" = "$RELEASE_BRANCH" ]
}

# One of the people's branches (ADR-0013).
is_personal() {
  case " $PERSONAL_BRANCHES " in *" $1 "*) return 0 ;; esac
  return 1
}

# The integration, release or a personal branch: what stacks sit on, never a layer.
is_trunk() {
  is_release_head "$1" || is_personal "$1"
}

# A PR is in a stack when it does not target a trunk, or another open PR targets its branch.
# A release PR (head is a trunk) is never a layer, even though every feature PR targets its head.
in_stack() {
  local pr="$1" base head
  head="$(pr_field "$pr" headRefName)"
  is_trunk "$head" && return 1
  base="$(pr_field "$pr" baseRefName)"
  is_trunk "$base" || return 0
  [ -n "$(pr_above "$head")" ]
}

cmd_behind() {
  local pr="${1:-}" base head
  base="$(pr_field "$pr" baseRefName)"
  head="$(pr_field "$pr" headRefName)"
  gh api "repos/$REPO/compare/$base...$head" --jq '.behind_by'
}

threads_json() {
  gh api graphql -F owner="$OWNER" -F name="$NAME" -F n="$1" -f query='
    query($owner: String!, $name: String!, $n: Int!) {
      repository(owner: $owner, name: $name) { pullRequest(number: $n) {
        reviewThreads(first: 100) { nodes {
          id isResolved path line
          comments(first: 20) { nodes { author { login } body } }
        } } } } }' --jq '.data.repository.pullRequest.reviewThreads.nodes'
}

cmd_threads() {
  local pr="${1:?PR number}"
  threads_json "$pr" | jq -r '
    [.[] | select(.isResolved | not)] as $open
    | "unresolved: \($open | length)",
      ($open[] | "\n== \(.id)  \(.path):\(.line // "-")  [\(.comments.nodes[0].author.login)]"
        + "  replies=\(.comments.nodes | length - 1)\n"
        + (.comments.nodes[0].body | gsub("<[^>]+>"; "") | .[0:700]))'
}

cmd_reply_resolve() {
  local pr="${1:?PR number}" thread="${2:?thread id}" body="${3:?reply text}"
  gh api graphql -F thread="$thread" -F body="$body" -f query='
    mutation($thread: ID!, $body: String!) {
      addPullRequestReviewThreadReply(input: {pullRequestReviewThreadId: $thread, body: $body}) { comment { id } } }' >/dev/null
  gh api graphql -F thread="$thread" -f query='
    mutation($thread: ID!) { resolveReviewThread(input: {threadId: $thread}) { thread { isResolved } } }' \
    --jq '"resolved=\(.data.resolveReviewThread.thread.isResolved)"'
}

# Checks that are not passing, or exit 1 if the lookup itself failed.
# `gh pr checks` exits 8 while checks are pending and 1 when one failed; both still
# print valid JSON. Anything that is not a JSON array is a lookup failure.
failing_checks() {
  local out
  out="$(gh pr checks "$1" --json name,bucket 2>&1)" || true
  jq -e 'type == "array"' >/dev/null 2>&1 <<<"$out" || { echo "check lookup failed: $out" >&2; return 1; }
  # Every job counts, required or not: a red optional job is still a red CI.
  jq -r --arg ignore "$IGNORE_CHECKS" '
    ($ignore | split(",") | map(select(length > 0))) as $skip
    | [.[] | select(.bucket != "pass" and .bucket != "skipping" and ((.name | IN($skip[])) | not))
      | "\(.name)=\(.bucket)"] | join(", ")' <<<"$out"
}

cmd_ready() {
  local pr="${1:?PR number}" state mergeable base head behind open failing ok=0
  state="$(pr_field "$pr" state)"
  mergeable="$(pr_field "$pr" mergeable)"
  echo "state: $state"; [ "$state" = OPEN ] || ok=1
  # ADR-0015: work is announced as a draft PR; `gh pr ready N` when it is done.
  if [ "$(pr_field "$pr" isDraft)" = true ]; then echo "draft: yes (gh pr ready $pr)"; ok=1; fi
  base="$(pr_field "$pr" baseRefName)"
  head="$(pr_field "$pr" headRefName)"
  is_trunk "$base" || echo "stack: on $base (sync with gh stack sync, not pr.sh sync)"
  echo "conflicts: $([ "$mergeable" = CONFLICTING ] && echo yes || echo no)"; [ "$mergeable" != CONFLICTING ] || ok=1
  open="$(threads_json "$pr" | jq '[.[] | select(.isResolved | not)] | length')"
  failing="$(failing_checks "$pr")" || { failing="unknown (lookup failed)"; }
  # A trunk -> personal-branch sync PR (dev -> seba) is always "behind" its base by the
  # personal branch's own unreleased commits, so the behind check does not apply to it.
  if is_release_head "$head" && is_personal "$base"; then
    echo "behind base: skipped (sync PR $head -> $base)"
  else
    behind="$(cmd_behind "$pr")"
    echo "behind base: $behind"; [ "$behind" = 0 ] || ok=1
  fi
  echo "unresolved threads: $open"; [ "$open" = 0 ] || ok=1
  echo "checks not passing: ${failing:-none}"; [ -z "$failing" ] || ok=1
  # The Stop hook (.agents/hooks/ready_claim_gate.py) looks for this exact line.
  [ "$ok" = 0 ] && echo "READY #$pr"
  return "$ok"
}

# Merge the base into every open PR of mine that fell behind it, server-side (a merge
# commit, never a rebase; pushed with my token, so the checks re-run). A conflict cannot
# be merged server-side: it is listed for a local `git merge origin/<base>`.
cmd_sync() {
  local rows n base behind conflicts=()
  rows="$(gh pr list --author @me --state open --limit 200 --json number,baseRefName \
    --jq '.[] | "\(.number) \(.baseRefName)"')"
  if [ "$#" -gt 0 ]; then
    rows="$(grep -E "^($(IFS='|'; echo "$*")) " <<<"$rows" || true)"
  fi
  while read -r n base; do
    [ -n "$n" ] || continue
    if in_stack "$n"; then echo "#$n stacked: run gh stack sync"; continue; fi
    behind="$(cmd_behind "$n")"
    if [ "$behind" = 0 ]; then echo "#$n current with $base"; continue; fi
    if gh pr update-branch "$n" >/dev/null 2>&1; then
      echo "#$n merged $base in ($behind behind)"
    else
      echo "#$n CONFLICT with $base: merge locally"; conflicts+=("$n")
    fi
  done <<<"$rows"
  [ "${#conflicts[@]}" -eq 0 ] || { echo "conflicts: ${conflicts[*]}"; return 1; }
  echo "note: local checkouts of updated branches must 'git pull' before their next push"
}

# The gate on every layer, from TOP down to the layer that targets a trunk.
# Each layer prints its own READY line; the stack passes only if every layer does.
cmd_ready_stack() {
  local pr="${1:?top PR number}" base ok=0 layers=0
  while [ -n "$pr" ] && [ "$layers" -lt 20 ]; do
    layers=$((layers + 1))
    echo "== layer #$pr"
    cmd_ready "$pr" || ok=1
    base="$(pr_field "$pr" baseRefName)"
    is_trunk "$base" && break
    pr="$(gh pr list --state open --head "$base" --json number --jq '.[0].number // empty')"
    [ -n "$pr" ] || { echo "no open PR for branch $base: the stack is broken below"; ok=1; }
  done
  echo "stack: $layers layer(s), $([ "$ok" = 0 ] && echo "all ready" || echo "not ready")"
  return "$ok"
}

sub="${1:-}"; shift || true
case "$sub" in
  behind)        cmd_behind "$@" ;;
  threads)       cmd_threads "$@" ;;
  reply-resolve) cmd_reply_resolve "$@" ;;
  ready)         cmd_ready "$@" ;;
  ready-stack)   cmd_ready_stack "$@" ;;
  sync)          cmd_sync "$@" ;;
  *) sed -n '2,16p' "$0"; die "unknown subcommand '${sub}'" ;;
esac
