#!/usr/bin/env node
// After /clear, shows 1-3 lines about the conversation that was cleared. No LLM, zero tokens.
//   end   (SessionEnd, reason=clear):   reads the ended transcript and saves a summary per tmux pane.
//   start (SessionStart, source=clear): prints the saved summary as a systemMessage (screen only).
// Summary = the "📌 Summary:" (or "📌 Resumo:") block of Claude's last reply; without it, the first prompt.
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");

const cache = process.env.XDG_CACHE_HOME || path.join(os.homedir(), ".cache");
const DIR = path.join(cache, "beautify-tmux", "clear-summary");
const file = path.join(DIR, (process.env.TMUX_PANE || "no-tmux").replace(/[^\w%-]/g, "") + ".txt");
const mode = process.argv[2];

let raw = "";
process.stdin.on("data", (c) => (raw += c));
process.stdin.on("end", () => {
  let input = {};
  try { input = JSON.parse(raw || "{}"); } catch {}
  try {
    if (mode === "end" && input.reason === "clear") save(input.transcript_path);
    if (mode === "start" && input.source === "clear" && fs.existsSync(file)) {
      const text = fs.readFileSync(file, "utf8").trim();
      fs.unlinkSync(file);
      if (text) process.stdout.write(JSON.stringify({ systemMessage: "🧹 Previous session:\n" + text }));
    }
  } catch {}
});

const clean = (t) => t.replace(/\*\*|__|`/g, "").replace(/\s+\n/g, "\n").trim();

function save(transcript) {
  if (!transcript || !fs.existsSync(transcript)) return;
  let first = "", last = "";
  for (const line of fs.readFileSync(transcript, "utf8").split("\n")) {
    let o; try { o = JSON.parse(line); } catch { continue; }
    if (o.isSidechain || o.isMeta) continue;
    const c = o.message?.content;
    const t = typeof c === "string" ? c : Array.isArray(c) ? c.filter((b) => b.type === "text").map((b) => b.text).join("\n") : "";
    if (!t.trim()) continue;
    if (o.type === "user" && !first && !/^\s*</.test(t)) first = t.trim();
    if (o.type === "assistant") last = t;
  }
  const m = last.match(/📌\s*\**\s*(?:Summary|Resumo):?\**\s*([\s\S]+)$/i);
  let text = m ? clean(m[1]) : first ? "Request: " + clean(first) : "";
  text = text.split("\n").filter(Boolean).slice(0, 3).join("\n").slice(0, 400);
  if (!text) return;
  fs.mkdirSync(DIR, { recursive: true });
  fs.writeFileSync(file, text);
}
