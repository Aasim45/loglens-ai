# LogLens AI — Incident Triage Copilot

Template-mining and diff-aware incident triage tool built with FastAPI, Drain3-style log templates, git diff correlation, and Gemini-backed incident briefs with a fallback mode when model capacity is unavailable.

## Features
- **Error Spike Timeline:** Aggregates error counts per minute, highlights peak error windows, and supports line-level citation jumping.
- **Drain3 Log Templates:** Mines recurring log patterns with `All`, `Errors`, and `Warnings` severity filters.
- **Diff Hunk Jump & Correlation:** Maps suspect files and `@@ ... @@` hunks from unified git diffs and highlights changed lines on click.
- **Custom Presets & Export:** Save custom log + diff test cases in `localStorage`, clear inputs quickly, and export briefs as `.md` or copy to clipboard.
- **Responder HUD:** Tracks grounding rate, streak, solved incidents, badges, and responder XP.

## Local Setup
1. Install dependencies: `pip install -r requirements.txt`
2. Set your Gemini API key: `export GEMINI_API_KEY="your_api_key_here"`
3. Start the server: `fastapi dev backend/main.py` and open `http://127.0.0.1:8000`.
