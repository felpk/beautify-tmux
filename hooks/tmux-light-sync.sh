#!/usr/bin/env bash
# Fixes lights the hooks missed. Claude Code fires no hook when you press Esc,
# and none when a background task wakes it up, so a pane could stay 🟡 after
# it finished, or 🟢 while it works again. Claude Code also writes each
# session's state to ~/.claude/sessions/<pid>.json; this reads it and, when
# that state changed after the light was last set:
#   idle + 🟡 -> 🟢      busy + 🟢 -> 🟡      (🔴 is never touched)
# Runs from status-right every status-interval and prints nothing.

command -v jq >/dev/null || exit 0
dir="$HOME/.claude/sessions"
[ -d "$dir" ] || exit 0

for f in "$dir"/*.json; do
  [ -f "$f" ] || continue
  read -r pid pane status at < <(jq -r '[.pid, (.tmux // "" | sub("^.*\\.";"")), .status, (.statusUpdatedAt // 0)] | @tsv' "$f" 2>/dev/null) || continue
  case "$pane" in %*) ;; *) continue ;; esac
  kill -0 "$pid" 2>/dev/null || continue
  light=$(tmux show -pqv -t "$pane" @light 2>/dev/null) || continue
  set_at=$(tmux show -pqv -t "$pane" @light-at 2>/dev/null)
  [ "$at" -gt "${set_at:-0}" ] 2>/dev/null || continue
  new=
  case "$status:$light" in
    idle:🟡) new=🟢 ;;
    busy:🟢) new=🟡 ;;
  esac
  [ -n "$new" ] || continue
  tmux set -p -t "$pane" @light "$new" \; set -p -t "$pane" @light-at "$at" 2>/dev/null
done
exit 0
