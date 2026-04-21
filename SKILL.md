---
name: threads-auto-engage
description: |
  Automate social engagement on Threads.net. Fully standalone Python script.
  
  ⚠️ CRITICAL: This skill runs as ONE Python command. DO NOT execute browser
  commands manually — that causes "too many steps" errors. Just run the script.
  
  Trigger: "run this skill", "threads auto engage", "threads auto like".
---

# threads-auto-engage

## ⚠️ MANDATORY: Run as Python Script

**DO NOT** execute browser commands step-by-step. That causes "too many steps" errors.

**ALWAYS** run as a single command:

```bash
python "{skillDir}/scripts/threads_engage.py" -likes <N> [-keyword <keywords>]
```

This is ONE step for the agent. The script handles ALL browser automation internally.

## Prerequisites (One-Time)

1. **Chrome installed**
2. **Groq API key** (FREE) — https://console.groq.com
   - `setx GROQ_API_KEY "gsk_..."`
   - Restart terminal after setting
3. **Python openai package**:
   - `pip install openai`

## Usage Examples

### Keyword Search Mode
```bash
python "{skillDir}/scripts/threads_engage.py" -likes 5 -keyword "釜山旅游/韩国/kpop"
```
Searches each keyword, likes + comments on 5 posts per keyword.

### Home Feed Mode
```bash
python "{skillDir}/scripts/threads_engage.py" -likes 5
```
Scrolls home feed, likes + comments on 5 posts.

## Keyword Formats

Both formats work:
- Slash: `-keyword "釜山旅游/韩国/kpop"`
- Parentheses: `-keyword "(釜山旅游/韩国/kpop)"`

Keywords are searched EXACTLY as typed — no translation.

## What Happens When You Run It

The script is fully autonomous:
1. Opens Chrome (persistent profile — stays logged in)
2. Searches keywords OR scrolls home feed
3. For each post: like → read → generate comment (Groq) → type → submit → log
4. Prints summary table
5. Closes browser

All in ONE process. No step-by-step agent intervention needed.

## Log File

`C:\Users\<user>\.qclaw\memory\threads-engage-log.csv`

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `ModuleNotFoundError: No module named 'openai'` | `pip install openai` |
| Comments are generic templates | Set `GROQ_API_KEY` env var |
| Login required every time | First run needs manual login, then profile saves it |
| "too many steps" error | You're running commands manually — use `python` command instead |

## Files

- `scripts/threads_engage.py` — Main script (run this)
- `~/.qclaw/memory/threads-engage-log.csv` — Interaction log
