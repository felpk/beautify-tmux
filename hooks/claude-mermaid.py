#!/usr/bin/env python3
"""Claude Code Stop hook: draws the Mermaid diagrams from Claude's last reply
right below it, in plain box-drawing characters, so they read in any terminal.

Needs `mermaid-ascii` on PATH. Output goes to the user only (systemMessage),
so it costs no tokens. Fails silently: a diagram it can't draw is skipped.
"""
import json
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
    if drawn:
        print(json.dumps({"systemMessage": "\n" + "\n\n".join(drawn)}))


if __name__ == "__main__":
    main()
