# Local Chess Coach v3 (Linux Mint)

A local-first chess analysis, diagnostic player insights, and AI coaching web app for Linux Mint.

## What's New in v3
- **Spacious Full-Width UI + Slide-Over AI Coach Drawer**: The AI Coach now opens in a portal-rendered slide-over drawer (`z-[100]`, never behind the navbar) so every page uses 100% full width.
- **Always-On Stockfish 19 Multi-PV & Board Arrows**: Live Stockfish evaluation runs automatically on every move on both the Analysis and Opening Explorer boards, drawing color-coded arrows for the top 3 engine moves (`#1` Emerald, `#2` Teal, `#3` Amber) plus optional Book move arrows.
- **Diagnostic Insights Filtered by Game Type & Color**:
  - Filter by `All Timed`, `Blitz`, `Rapid`, `Bullet`, `Classical`, `Daily`, and Date Range (`30d`, `90d`, `1y`, `All Time`).
  - **Unknown / Bot / Casual games excluded by default** (with an explicit toggle to include them).
  - Separate **White**, **Black**, and **Combined** metrics across 5 spacious tabs (*Action Report*, *Phases & Blunders*, *Openings & Recs*, *Time & Tilt*, *Opponents*).
  - Side-tagged opening recommendations (**For White** / **For Black**) and targeted counters.
- **One-Click Routing Everywhere**:
  - Click any blown winning position (`+3.0`), biggest blunder, or time-trouble collapse to jump straight to the **exact blunder ply** on the Analysis board.
  - Click any opening or recommended counter on the Insights page to load its moves directly onto the Analysis board as a study line with live Stockfish arrows.

## Upgrading Over Your Existing Folder (Preserves DB, `.env`, & Stockfish)
```bash
unzip -o chess-coach-local-v3.zip -d /tmp/v3_extract
rsync -av \
  --exclude='.env' \
  --exclude='backend/data/chess_coach.db' \
  --exclude='backend/data/settings.json' \
  --exclude='bin/' \
  /tmp/v3_extract/chess-coach-local/ ./chess-coach-local/

cd chess-coach-local
cd frontend && npm install && npm run build && cd ..
./start.sh
```
