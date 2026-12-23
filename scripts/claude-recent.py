#!/usr/bin/env python3
"""Your last questions to Claude Code and what it answered, newest first.

Reads the transcripts Claude Code keeps in ~/.claude/projects, on this machine
only: no LLM, no network, nothing written to disk. Only what you typed counts;
subagents, headless runs, hooks and slash commands are left out.
Answer = the "📌 Summary:" (or "📌 Resumo:") block of the reply, else its first
paragraph. Things that look like passwords, tokens or e-mails are masked.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import datetime

TAIL = 16 * 1024 * 1024  # of a huge transcript, read only the end
ROWS = re.compile(rb'"type":\s*"(?:user|assistant|attachment|ai-title|custom-title)"')
SUMMARY = re.compile(r"📌\s*[*_]*\s*(?:Summary|Resumo)\s*:?\s*[*_]*\s*:?", re.I)
SECRETS = [
    (re.compile(r"(\w+://)[^\s/@]+@"), r"\1[hidden]@"),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[e-mail]"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*-----|$)", re.S), "[hidden]"),
    (re.compile(r"\b(?:Bearer|Basic)\s+[\w.~+/=-]{8,}", re.I), "[hidden]"),
    (re.compile(r"\b(?:sk|pk|rk|ghp|gho|ghs|ghu|github_pat|glpat|xox[a-z]|AKIA|ASIA|AIza|ya29|eyJ|whsec|npm|hf)"
                r"[-_.]?[\w.-]{12,}"), "[hidden]"),
    (re.compile(r"\b([\w-]*(?:password|passwd|passcode|pwd|senha|secret|token|api[ _-]?key|chave|pin))"
                r"(\s*[:=]\s*)[\"']?[^\s\"',;]+", re.I), r"\1\2[hidden]"),
    (re.compile(r"\b(password|passcode|senha|secret|token|key|chave|pin)(\s+(?:is|é|eh)\s+)"
                r"(?=\S*[\d!@#$%&*])\S+", re.I), r"\1\2[hidden]"),
    # Any other long run that mixes letters and digits. Paths and words are not touched.
    (re.compile(r"(?<![\w/.-])(?=[\w+=-]*\d)(?=[\w+=-]*[A-Za-z])[\w+=-]{24,}"), "[hidden]"),
]


def clean(text):
    """One line of plain text, safe to print."""
    text = re.sub(r"<system-reminder>.*?</system-reminder>", " ", text, flags=re.S)
    text = re.sub(r"</?pasted_content[^>]*>", " ", text)
    for rx, new in SECRETS:
        text = rx.sub(new, text)
    text = re.sub(r"```\w*|\*\*|__|`|^\s*(?:#+|>|[-*•])\s+", " ", text, flags=re.M)
    text = re.sub(r"\[([^\]]+)\]\(https?://[^)]*\)", r"\1", text)
    text = "".join(c if unicodedata.category(c)[0] != "C" or c == "\u200d" else " " for c in text)
    return " ".join(text.split())


def text_of(content):
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")


def human(row):
    """The text the person typed in this row, or None."""
    if row.get("isSidechain") or row.get("isMeta") or str(row.get("entrypoint", "")).startswith("sdk"):
        return None
    if row["type"] == "attachment":  # typed while Claude was still working
        a = row.get("attachment") or {}
        if a.get("type") != "queued_command" or a.get("commandMode", "prompt") != "prompt" or a.get("isMeta"):
            return None
        origin, text = a.get("origin"), text_of(a.get("prompt"))
    else:
        origin, text = row.get("origin"), text_of((row.get("message") or {}).get("content"))
    if origin and origin.get("kind") != "human":
        return None
    text = text.strip()
    if not text or re.match(r"/[\w:-]+(\s|$)|\[Request interrupted", text):
        return None
    if text.startswith("<") and not text.startswith("<pasted_content"):
        return None
    return text


def answer(ex):
    """(text, finished?) for one exchange."""
    for text in reversed(ex["final"]):
        found = list(SUMMARY.finditer(text))
        if found and clean(text[found[-1].end():]):
            return clean(text[found[-1].end():]), True
    if ex["final"]:
        parts = [clean(p) for p in re.split(r"\n\s*\n", ex["final"][-1])]
        return next((p for p in parts if re.search(r"\w", p)), ""), True
    return clean(ex["interim"]), False


def when(stamp):
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone()
    except (AttributeError, ValueError):
        return None


def read(path):
    """One transcript as {project, title, topic, exchanges}, or None."""
    talk = {"project": "", "title": "", "topic": "", "exchanges": []}
    ex = None
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        if size > TAIL:
            f.seek(size - TAIL)
            f.readline()
        for line in f:
            if not ROWS.search(line):
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            kind = row.get("type") if isinstance(row, dict) else None
            if kind == "custom-title":
                talk["title"] = row.get("customTitle") or ""
            elif kind == "ai-title":
                talk["topic"] = row.get("aiTitle") or ""
            elif kind in ("user", "attachment"):
                text = human(row)
                at = when(row.get("timestamp"))
                if not text or not at:
                    continue
                talk["project"] = talk["project"] or os.path.basename(row.get("cwd") or "")
                if ex and not ex["final"] and (kind == "attachment" or text in ex["asked"]):
                    if text not in ex["asked"]:
                        ex["asked"].append(text)  # same turn, so same answer
                    continue
                ex = {"id": row.get("uuid"), "at": at, "asked": [text], "final": [], "interim": ""}
                talk["exchanges"].append(ex)
            elif kind == "assistant" and ex and not row.get("isSidechain"):
                msg = row.get("message") or {}
                text = text_of(msg.get("content"))
                if not text.strip():
                    continue
                if msg.get("stop_reason") in ("end_turn", "stop_sequence", "max_tokens", "refusal"):
                    ex["final"].append(text)
                else:
                    ex["interim"] = text
    return talk if talk["exchanges"] else None


def collect(root, count, per):
    """The last `count` exchanges as conversations, newest first, at most `per` of each."""
    files = {}
    for path in glob.glob(os.path.join(root, "*", "*.jsonl")):
        try:  # the same project may be there twice, through a symlink
            mtime = os.path.getmtime(path)
        except OSError:
            continue
        name = os.path.basename(path)
        if name not in files or mtime > files[name][0]:
            files[name] = (mtime, path)
    talks, seen = [], set()
    for mtime, path in sorted(files.values(), reverse=True):
        got = sorted((e["at"].timestamp() for t in talks for e in t["exchanges"][:per]), reverse=True)
        if len(got) >= count and got[count - 1] > mtime:
            break  # everything left is older
        try:
            talk = read(path)
        except OSError:
            continue
        if not talk:
            continue
        # A resumed conversation is copied to a new file: count it once.
        fresh = [e for e in talk["exchanges"] if not e["id"] or e["id"] not in seen]
        seen.update(e["id"] for e in fresh)
        if not fresh:
            continue
        talk["first"] = talk["exchanges"][0]
        talk["exchanges"] = sorted(fresh, key=lambda e: e["at"], reverse=True)
        talks.append(talk)
    talks.sort(key=lambda t: t["exchanges"][0]["at"], reverse=True)
    best = sorted((e["at"] for t in talks for e in t["exchanges"][:per]), reverse=True)[:count]
    out = []
    for t in talks:
        t["shown"] = [e for e in t["exchanges"][:per] if best and e["at"] >= best[-1]]
        t["more"] = len(t["exchanges"]) - len(t["shown"])
        if t["shown"]:
            out.append(t)
    return out


def width(s):
    return sum(0 if unicodedata.combining(c) or c in "\u200d\ufe0f"
               else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def cut(s, room):
    if width(s) <= room:
        return s
    while s and width(s) > room - 1:
        s = s[:-1]
    return s.rstrip() + "…"


def wrap(text, room, lines):
    out, words = [], text.split()
    while words and len(out) < lines:
        if len(out) == lines - 1:
            out.append(cut(" ".join(words), room))
            break
        line = words.pop(0)
        while words and width(line + " " + words[0]) <= room:
            line += " " + words.pop(0)
        if width(line) > room:  # a long path or link
            keep = line
            while width(keep) > room:
                keep = keep[:-1]
            words.insert(0, line[len(keep):])
            line = keep
        out.append(line)
    return out


def ago(at, now):
    """Relative time, so it reads right even when the server is in another time zone."""
    mins = max(0, int((now - at).total_seconds() // 60))
    if mins < 60:
        return f"{mins} min ago" if mins else "just now"
    if mins < 48 * 60:
        return f"{mins // 60} h ago"
    return f"{mins // 1440} days ago"


def render(talks, cols, color, now=None):
    now = now or datetime.now().astimezone()
    paint = (lambda code, s: f"\033[{code}m{s}\033[0m") if color else (lambda code, s: s)
    cols = max(24, min(cols, 110))
    out = []
    for t in talks:
        project = (clean(t["project"]) or "?").upper()
        title = clean(t["title"])
        name = project if not title or title.upper() == project else f"{title.upper()} · {project}"
        out.append(paint("1;36", "▌ " + cut(name, cols - 3)))
        topic = clean(t["topic"]) or (clean(t["first"]["asked"][0]) if t["first"] not in t["shown"] else "")
        if topic:
            out.append("  " + paint("2", cut("Topic: " + topic, cols - 3)))
        for e in t["shown"]:
            asked = " + ".join(clean(a) for a in e["asked"])
            said, done = answer(e)
            if not done:
                said = "(no final answer) " + said
            out.append("  " + paint("33", ago(e["at"], now)))
            room = cols - 11
            for label, code, text, size in (("You:    ", "1", asked, 160), ("Claude: ", "32", said, 320)):
                for i, line in enumerate(wrap(text, room, max(2, -(-size // room)))):
                    out.append("  " + (paint(code, label) if i == 0 else " " * 8) + line)
        if t["more"]:
            out.append("  " + paint("2", f"+ {t['more']} earlier"))
        out.append("")
    return "\n".join(out) or "No conversations with Claude Code yet.\n"


def main():
    p = argparse.ArgumentParser(description="Your last questions to Claude Code and the answers, newest first.")
    p.add_argument("-n", type=int, default=15, help="how many questions in all (15)")
    p.add_argument("--per", type=int, default=3, help="how many of each conversation (3)")
    p.add_argument("--pager", action="store_true", help="open in less (q closes)")
    a = p.parse_args()
    root = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"), "projects")
    talks = collect(root, max(1, a.n), max(1, a.per))
    cols = shutil.get_terminal_size((80, 24)).columns
    pager = a.pager and shutil.which("less")
    text = render(talks, cols, sys.stdout.isatty())
    if not pager:
        print(text)
        return
    env = dict(os.environ, LESSHISTFILE="-", LESSSECURE="1", LESSCHARSET="utf-8")
    prompt = "-Pslast questions to Claude · arrows scroll · q closes"
    subprocess.run([pager, "-R", "-+F", "-+X", "--mouse", prompt], input=text.encode(), env=env, check=False)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, BrokenPipeError):
        pass
