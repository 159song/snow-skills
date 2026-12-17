#!/usr/bin/env bash
# PreToolUse(Bash) guard: merging a PR or pushing to main/master needs a human yes.
#
# Shipped by the snow-skills plugin (hooks/hooks.json). A rule written only in
# CLAUDE.md ("merge and push wait for a human yes") is not enforced in bypass
# mode; this hook makes it a permission prompt ("ask"): the person approves in
# the UI (or in Orca, via its PermissionRequest hook) and the command runs.
# Anything else passes untouched. Turn it off with SNOW_GUARD_MERGE_PUSH=0.
#
# Matched:
#   gh pr merge ...                      (any repo, any flags)
#   gh api ... pulls/<n>/merge           (REST merge)
#   git [-C dir] push ... main|master    (explicit refspec, incl. HEAD:main)
#   git [-C dir] push --all|--mirror
#   git [-C dir] push [remote]           (no refspec) while on main/master
# Fails closed: if the input cannot be parsed, it asks instead of allowing.
set -uo pipefail

[ "${SNOW_GUARD_MERGE_PUSH:-1}" = "0" ] && exit 0

ask() {
  jq -cn --arg r "$1" '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"ask",permissionDecisionReason:$r}}'
  exit 0
}

input=$(cat)
if ! command -v jq >/dev/null 2>&1; then
  # No jq: cannot parse, so ask only when the raw input mentions push or merge.
  case "$input" in
    *push*|*merge*) printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"ask","permissionDecisionReason":"guard-merge-push: jq not installed, cannot tell whether this pushes to main or merges a PR"}}' ;;
  esac
  exit 0
fi
cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty' 2>/dev/null) || ask "guard-merge-push: could not parse hook input"
cwd=$(printf '%s' "$input" | jq -r '.cwd // empty' 2>/dev/null)
[ -z "$cmd" ] && exit 0

# Cheap pre-filter: most commands never mention push or merge.
case "$cmd" in *push*|*merge*) ;; *) exit 0 ;; esac

# Look at each simple command separately (split on && || ; | and newlines).
while IFS= read -r seg; do
  seg=$(printf '%s' "$seg" | sed -E 's/^[[:space:]]+//')
  [ -z "$seg" ] && continue

  if printf '%s' "$seg" | grep -Eq '(^|[[:space:]/])gh[[:space:]]+pr[[:space:]]+merge([[:space:]]|$)'; then
    ask "合并 PR 需要人工批准（guard-merge-push）：$seg"
  fi
  if printf '%s' "$seg" | grep -Eq '(^|[[:space:]/])gh[[:space:]]+api([[:space:]].*)?pulls/[0-9]+/merge'; then
    ask "通过 API 合并 PR 需要人工批准（guard-merge-push）：$seg"
  fi

  # git [global opts] push [args]
  if printf '%s' "$seg" | grep -Eq '(^|[[:space:]/])git([[:space:]]+-[^[:space:]]+([[:space:]]+[^-[:space:]][^[:space:]]*)?)*[[:space:]]+push([[:space:]]|$)'; then
    gitdir="$cwd"
    cdir=$(printf '%s' "$seg" | sed -nE 's/.*git[[:space:]]+-C[[:space:]]+("([^"]+)"|'"'"'([^'"'"']+)'"'"'|([^[:space:]]+)).*/\2\3\4/p')
    if [ -n "$cdir" ]; then
      case "$cdir" in /*) gitdir="$cdir" ;; *) gitdir="${cwd:-.}/$cdir" ;; esac
    fi
    args=$(printf '%s' "$seg" | sed -E 's/.*[[:space:]]push([[:space:]]+|$)//')
    if printf '%s' " $args " | grep -Eq '[[:space:]:+](refs/heads/)?(main|master)[[:space:]]'; then
      ask "推送到 main/master 需要人工批准（guard-merge-push）：$seg"
    fi
    if printf '%s' " $args " | grep -Eq '[[:space:]]--(all|mirror)[[:space:]]'; then
      ask "推送全部分支需要人工批准（guard-merge-push）：$seg"
    fi
    # No refspec given (only options and at most a remote name): git pushes the current branch.
    positional=$(printf '%s' "$args" | tr ' ' '\n' | grep -Ev '^(-|$)' | wc -l)
    if [ "$positional" -le 1 ]; then
      branch=$(git -C "${gitdir:-.}" symbolic-ref --short -q HEAD 2>/dev/null || true)
      case "$branch" in main|master) ask "当前在 $branch 分支，推送需要人工批准（guard-merge-push）：$seg" ;; esac
    fi
  fi
done < <(printf '%s\n' "$cmd" | sed -E 's/(&&|\|\||;|\|)/\n/g')

exit 0
