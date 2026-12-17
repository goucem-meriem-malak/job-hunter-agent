#!/usr/bin/env bash
# Keep data/state.db on a single-commit branch of this (private) repository.
# usage: state.sh restore | save
set -euo pipefail
BRANCH="${STATE_BRANCH:-monitor-state}"
DB="${DB_PATH:-data/state.db}"

case "${1:-}" in
  restore)
    mkdir -p "$(dirname "$DB")"
    # A network or auth error must fail here, never be mistaken for "no state yet".
    refs="$(git ls-remote --heads origin "$BRANCH")"
    if [ -z "$refs" ]; then echo "No saved state yet (first run)."; exit 0; fi
    git fetch --depth=1 origin "$BRANCH"
    git show FETCH_HEAD:state.db > "$DB"
    echo "State restored."
    ;;
  save)
    [ -f "$DB" ] || { echo "No database to save."; exit 0; }
    blob="$(git hash-object -w "$DB")"
    tree="$(printf '100644 blob %s\tstate.db\n' "$blob" | git mktree)"
    commit="$(git -c user.name=job-monitor -c user.email=job-monitor@users.noreply.github.com \
              commit-tree "$tree" -m "monitor state")"
    git push --force origin "$commit:refs/heads/$BRANCH"
    echo "State saved."
    ;;
  *) echo "usage: $0 restore|save" >&2; exit 2 ;;
esac
