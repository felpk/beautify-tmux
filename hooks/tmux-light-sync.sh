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

# tmux runs this once per client and per redraw, not once per interval:
# run at most every 10 s across all clients, and never two at once.
stamp="${TMPDIR:-/tmp}/tmux-light-sync.$(id -u)"
now=$(date +%s)
last=$(cat "$stamp" 2>/dev/null)
[ $((now - ${last:-0})) -ge 10 ] || exit 0
exec 9>"$stamp.lock"
flock -n 9 || exit 0
echo "$now" >"$stamp"

# One jq for every session file, one tmux call per live pane.
jq -r 'select((.tmux // "") | test("\\.%")) | [.pid, (.tmux | sub("^.*\\.";"")), .status, (.statusUpdatedAt // 0)] | @tsv' "$dir"/*.json 2>/dev/null |
while read -r pid pane status at; do
  kill -0 "$pid" 2>/dev/null || continue
  read -r light set_at < <(tmux display -p -t "$pane" '#{@light} #{@light-at}' 2>/dev/null) || continue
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
