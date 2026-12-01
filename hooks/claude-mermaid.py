#!/usr/bin/env python3
"""Claude Code Stop hook: draws the Mermaid diagrams from Claude's last reply
in plain box-drawing characters, so they read in any terminal.

Inside tmux the drawing goes to a narrow pane next to Claude's (opened the
first time, then updated in place), so it shows even in focus view, where hook
messages are hidden. Outside tmux it goes out as a systemMessage. Either way it
reaches the user only, so it costs no tokens.

Needs `mermaid-ascii` on PATH. Fails silently: a diagram it can't draw is skipped.
"""
import json
import os
import re
import shutil
import subprocess
import sys

BLOCK = re.compile(r"```mermaid[^\n]*\n(.*?)```", re.S)


def last_reply(data):
    text = data.get("last_assistant_message")
    if isinstance(text, str) and text:
        return text
    path = data.get("transcript_path")
    if not path:
        return ""
    parts = []
    try:
        with open(path, encoding="utf-8") as fh:
            for raw in fh:
                try:
                    e = json.loads(raw)
                except ValueError:
                    continue
                msg = e.get("message") or {}
                content = msg.get("content")
                if e.get("type") == "user":
                    # A real prompt (not a tool result) starts a new turn.
                    if isinstance(content, str) or any(
                        isinstance(c, dict) and c.get("type") == "text" for c in content or []
                    ):
                        parts = []
                elif e.get("type") == "assistant" and isinstance(content, list):
                    parts += [c.get("text", "") for c in content
                              if isinstance(c, dict) and c.get("type") == "text"]
    except OSError:
        return ""
    return "\n".join(parts)


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    if data.get("stop_hook_active"):
        return
    exe = shutil.which("mermaid-ascii")
    if not exe:
        return
    drawn = []
    for src in BLOCK.findall(last_reply(data)):
        try:
            out = subprocess.run([exe, "-f", "-", "-x", "3", "-y", "1", "-p", "0"],
                                 input=src, capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            continue
        if out.returncode == 0 and out.stdout.strip():
            drawn.append("\n".join(l.rstrip() for l in out.stdout.splitlines()))
    if not drawn:
        return
    text = "\n\n".join(drawn)
    if not to_tmux_pane(text):
        print(json.dumps({"systemMessage": "\n" + text}))


def tmux(*args):
    r = subprocess.run(["tmux", *args], capture_output=True, text=True, timeout=5)
    return r.stdout.strip() if r.returncode == 0 else None


def to_tmux_pane(text):
    """Write the drawing to a side pane of the Claude pane. True if it worked."""
    me = os.environ.get("TMUX_PANE")
    if not me or not shutil.which("tmux"):
        return False
    try:
        out_dir = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"),
                               "beautify-tmux")
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "mermaid-%s.txt" % me.lstrip("%"))
        with open(path + ".tmp", "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        os.replace(path + ".tmp", path)
        side = tmux("show", "-pqv", "-t", me, "@mermaid-pane")
        alive = side and tmux("display", "-p", "-t", side, "#{pane_id}") == side
        if not alive:
            width = max(len(l) for l in text.splitlines()) + 2
            width = max(24, min(width, 70))
            q = path.replace("'", "'\\''")
            # Redraws when the file changes; closes itself when Claude's pane is gone.
            viewer = ("o=; while tmux list-panes -a -F '#{pane_id}' | grep -qx '%s'; do "
                      "m=$(stat -c %%y '%s' 2>/dev/null); "
                      "if [ \"$m\" != \"$o\" ]; then clear; cat '%s'; o=$m; fi; sleep 1; done") % (me, q, q)
            side = tmux("split-window", "-h", "-d", "-l", str(width), "-t", me,
                        "-P", "-F", "#{pane_id}", viewer)
            if not side:
                return False
            tmux("set", "-p", "-t", side, "@name", "diagrama")
            tmux("set", "-p", "-t", me, "@mermaid-pane", side)
        return True
    except (OSError, subprocess.SubprocessError, ValueError):
        return False


if __name__ == "__main__":
    main()
