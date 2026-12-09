# Create PR branch (if on base), commit, push, and queue auto-merge (--squash)
pr-merge() {
  local stage_all=0
  while [[ $# -gt 0 ]]; do
    case "$1" in
      -h|--help)
        cat <<'EOF'
Usage: pr-merge [-a] "<commit message>" [paths...]

Stages files (if -a or paths given), creates a branch if on main/base,
commits, pushes, opens a PR, enables auto-merge (--squash --delete-branch),
and switches back to the base branch.
EOF
        return 0
        ;;
      -a|--all)
        stage_all=1
        shift
        ;;
      --)
        shift
        break
        ;;
      -*)
        echo "pr-merge: unknown option: $1" >&2
        return 1
        ;;
      *)
        break
        ;;
    esac
  done

  if [[ $# -lt 1 ]]; then
    echo "Usage: pr-merge [-a] \"<commit message>\" [paths...]" >&2
    return 1
  fi

  local msg="$1"
  shift

  if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "pr-merge: not inside a git repository" >&2
    return 1
  fi

  if (( stage_all )); then
    git add -A || return 1
  elif [[ $# -gt 0 ]]; then
    git add -- "$@" || return 1
  fi

  if git diff --cached --quiet; then
    echo "pr-merge: nothing staged to commit (stage files first, pass paths, or use -a)" >&2
    return 1
  fi

  local base cur branch created_branch=0
  base=$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null | sed 's|^origin/||')
  [[ -z "$base" ]] && base="main"
  cur=$(git branch --show-current)

  if [[ -z "$cur" ]]; then
    echo "pr-merge: detached HEAD is not supported" >&2
    return 1
  fi

  if [[ "$cur" == "$base" ]]; then
    local prefix="pr"
    local subject="$msg"
    if [[ "$msg" == *:* ]]; then
      local maybe_type="${msg%%:*}"
      maybe_type="${maybe_type%%\(*}"
      maybe_type="${maybe_type%!}"
      case "$maybe_type" in
        feat|fix|refactor|ci|chore|docs|perf|test|build|style)
          prefix="$maybe_type"
          subject="${msg#*:}"
          ;;
      esac
    fi
    local slug
    slug=$(printf '%s' "$subject" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+//; s/-+$//' | cut -c1-45)
    slug="${slug%-}"
    [[ -z "$slug" ]] && slug=$(date +%Y%m%d-%H%M%S)
    branch="$prefix/$slug"
    if git show-ref --verify --quiet "refs/heads/$branch"; then
      branch="$branch-$(date +%H%M%S)"
    fi
    git checkout -b "$branch" || return 1
    created_branch=1
  else
    branch="$cur"
  fi

  if ! git commit -m "$msg"; then
    if (( created_branch )); then
      git checkout "$base" >/dev/null 2>&1
      git branch -d "$branch" >/dev/null 2>&1
    fi
    return 1
  fi

  if ! git push -u origin "$branch"; then
    return 1
  fi

  if ! gh pr view "$branch" --json number >/dev/null 2>&1; then
    gh pr create --fill --base "$base" --head "$branch" || return 1
  fi

  gh pr merge "$branch" --auto --squash --delete-branch || return 1
  git checkout "$base" || return 1
  echo "[✓] PR queued for auto-merge into $base. Run 'git pull' once CI passes."
}
