# local-chess

A local-first chess analysis, player insights, and AI coaching workspace built for Linux (tested on Linux Mint). It pairs **Stockfish 19**, **scikit-learn ML diagnostics**, a **Hybrid Opening Book**, and an **MCP-powered AI Coach** backed by a free-tier cloud LLM fleet with local **Ollama** fallback.

[![License: MIT](https://img.shields.io/badge/License-MIT-emerald.svg)](#license)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![React + Vite](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61dafb.svg)](https://vitejs.dev/)
[![Stockfish 19](https://img.shields.io/badge/Engine-Stockfish%2019-orange.svg)](https://stockfishchess.org/)

---

## Key Features

### 1. Local Stockfish 19 Analysis & Background Queue
* **Always-On Evaluation & Board Arrows:** Live Multi-PV analysis runs automatically as you step through any game or study line, rendering the top 3 engine moves directly on the board (**#1 Emerald**, **#2 Teal**, **#3 Amber**) alongside optional **Blue** book arrows.
* **Resumable Background Queue:** Bulk-analyze thousands of imported games newest-first at **Balanced Depth 12** (capped at half your CPU cores to keep laptops cool and responsive) with live progress, ETA, and Pause/Resume controls.
* **Auto-Analyze on Sync:** Newly synced games are automatically queued for Stockfish analysis; non-standard variants (Antichess, Atomic, Chess960, etc.) are automatically skipped.

### 2. Multi-Account Player Profiles & Game Sync
* **Unified Player Mapping:** Link multiple **Chess.com** and **Lichess** usernames to a single player profile, or import PGNs via file upload / paste.
* **Smart Incremental Sync:** Defaults to pulling only games newer than your latest stored game per account, with **All-Time History**, **Recent 3 Months**, and **Recent 12 Months** modes available.
* **Deduplication & Clock Parsing:** Uses SHA-256 PGN hashing to prevent duplicates and parses `[%clk ...]` tags for move-by-move time-spent calculations.

### 3. Actionable Diagnostic Insights (Filtered by Game Type & Color)
* **Clean Filtering:** Filter every metric by **Game Type** (`All Timed`, `Blitz`, `Rapid`, `Bullet`, `Classical`, `Daily`) and **Date Range** (`30d`, `90d`, `1y`, `All Time`). Games with `unknown` time controls, bots, or casual unrated bot games are excluded by default.
* **White, Black, & Combined Splits:** Compare performance, phase-by-phase centipawn loss, and opening recommendations separately for **White**, **Black**, and **Combined**.
* **Coaching Diagnostics:**
  * **Action Report:** *"What's Going Right"* vs. *"What Needs Work"*, **+3.0 Advantage Capitalization**, **-3.0 Resourcefulness**, and clickable lists of **Blown Winning Positions** and **Biggest Blunders**.
  * **Phases & Blunders:** Separate ACPL and accuracy across **Opening (1–10)**, **Transition (11–15)**, **Middlegame (16–25)**, and **Endgame (26+)**.
  * **Time & Tilt:** Blunder rate by remaining clock bucket (`>50%`, `20–50%`, `<20%`, `<30s`) and **Tilt Detection** (win rate after a loss vs. after a win).
  * **One-Click Routing:** Click any blunder or blown win to jump straight to that exact ply on the Analysis board; click any recommended opening or counter to load it as a playable study line.

### 4. Hybrid Opening Explorer
* Combines a bundled **112-opening local ECO database** (with strategic ideas), optional local **Polyglot (`.bin`)** opening books, and the live **Lichess Opening Explorer API** (Club & Masters win-rate bars) with automatic offline fallback.

### 5. MCP-Powered AI Coach & Model Fleet
* **Model Context Protocol (MCP):** Exposes Stockfish position evaluation, Hybrid Opening lookup, ML Player Insights, and SQLite game search as structured FastMCP tools (`backend/mcp_server.py`) so every AI explanation is grounded in real engine lines and stats.
* **Free-Tier Cloud Fleet + Local Fallback:** Automatically fails over across **Google AI Studio (Gemini)** → **Groq** → **OpenRouter (`:free`)** → **Local Ollama** when rate-limited or offline.
* **Full Transparency & Control:** Switch between `Auto (Fleet Fallback)` or pin any specific model from the top navigation bar at any time. Every reply renders formatted Markdown in a slide-over drawer and displays the exact model, latency, tools used, and fallback reason if triggered.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Backend** | Python 3.10+, FastAPI, Uvicorn, SQLite, `python-chess` |
| **ML & Analytics** | `scikit-learn`, `numpy` |
| **AI & MCP** | `mcp` (FastMCP), Gemini API, Groq API, OpenRouter API, Ollama |
| **Chess Engine** | Stockfish 19 (Linux x86-64 universal binary) |
| **Frontend** | React 18, Vite, Tailwind CSS, `react-chessboard`, `chess.js`, `recharts`, `react-markdown` |

---

## Quick Start (Linux Mint / Ubuntu)

### Prerequisites
* Python 3.10+ (`python3-venv`, `python3-pip`)
* Node.js 18+ and `npm`
* `curl` and `tar` (for fetching Stockfish 19)

### 1. Clone & Run Setup
```bash
git clone https://github.com/<your-username>/local-chess.git
cd local-chess
chmod +x setup.sh start.sh
./setup.sh
```

`setup.sh` will:
1. Create a Python virtual environment (`.venv`) and install backend dependencies.
2. Download the latest **Stockfish 19** Linux universal binary into `./bin/stockfish` (falling back to `apt` if offline).
3. Install frontend packages and build the production React bundle (`frontend/dist`).
4. Create a Linux Mint desktop launcher.

### 2. Configure Environment Variables (Optional for Core Features, Required for Cloud AI)
```bash
cp .env.example .env
```

Edit `.env` with your free API keys:
```env
GEMINI_API_KEY=your_google_ai_studio_key
GROQ_API_KEY=your_groq_api_key
OPENROUTER_API_KEY=your_openrouter_api_key
LICHESS_API_TOKEN=your_optional_lichess_token
OLLAMA_BASE_URL=http://localhost:11434
STOCKFISH_PATH=
```

> **What works with zero keys?** Stockfish 19 analysis, PGN imports, Chess.com & Lichess public game sync, ML Player Insights, the local ECO Opening Book, and local Ollama AI coaching all work out of the box without any API keys.
>
> **Where to get free keys:**
> * **Google AI Studio (Gemini):** [aistudio.google.com/apikey](https://aistudio.google.com/apikey)
> * **Groq:** [console.groq.com/keys](https://console.groq.com/keys)
> * **OpenRouter:** [openrouter.ai/keys](https://openrouter.ai/keys)
> * **Lichess Personal Token** *(needed for live Masters/Club win-rate bars in the Opening Explorer)*: [lichess.org/account/oauth/token/create](https://lichess.org/account/oauth/token/create)

### 3. Launch the App
```bash
./start.sh
```
The app starts at **`http://127.0.0.1:8000`** and opens automatically in your browser.

For active development with hot-reloading (Vite + Uvicorn):
```bash
./start.sh --dev
```

---

## Standalone MCP Server Usage

You can also run the built-in MCP server directly to connect external MCP clients (or MCP Inspector) to your local Stockfish engine and SQLite game database:

```bash
source .venv/bin/activate
python backend/mcp_server.py
```

---

## Project Structure

```text
local-chess/
├── backend/
│   ├── main.py                  # FastAPI entry point & static frontend serving
│   ├── config.py                # Settings loader, Stockfish detection, LLM fleet config
│   ├── database.py              # SQLite schema & connection manager
│   ├── mcp_server.py            # FastMCP server exposing chess & ML tools
│   ├── data/
│   │   └── eco_openings.json    # Bundled 112-opening ECO database
│   ├── routers/                 # FastAPI route modules (games, players, analysis, insights, ai, openings, settings)
│   └── services/
│       ├── stockfish_service.py # Multi-PV & full-game Stockfish 19 analysis
│       ├── analysis_queue.py    # Resumable background Stockfish worker
│       ├── pgn_importer.py      # PGN parser, clock extractor, Chess.com & Lichess sync
│       ├── ml_insights.py       # Phase ACPL, capitalization, tilt, openings & ML clustering
│       ├── opening_service.py   # Hybrid ECO + Polyglot + Lichess Opening Explorer
│       ├── llm_fleet.py         # Cloud free-tier + Ollama fallback router
│       └── ai_agent.py          # Tool-calling chess coach orchestrator
├── frontend/
│   └── src/
│       ├── pages/               # Analyze, Insights, OpeningExplorer, PlayersImport, Settings
│       └── components/          # AiCoachDrawer (Portal), Navbar, EvalBar, CollapsibleCard
├── .env.example                 # Environment variable template
├── .gitignore                   # Excludes .env, settings.json, *.db, bin/, .venv/, node_modules/
├── setup.sh                     # Automated Linux Mint installer
└── start.sh                     # Production & --dev launcher
```

---

## Security & Git Hygiene

`.gitignore` is pre-configured to exclude:
* `.env` and `backend/data/settings.json` (API keys and tokens)
* `backend/data/*.db` (your local SQLite game database)
* `bin/`, `.venv/`, and `frontend/node_modules/`

Always verify `git status` before pushing to ensure no local secrets or database files are staged.

---

## License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for details.
