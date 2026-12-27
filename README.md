# Local Chess Coach (Linux Mint)

A local-first chess analysis, player analytics, and AI coaching web application built for Linux Mint.

## Features
- **Local Stockfish 19 Engine**: Multi-PV position evaluation, full-game analysis with move classifications (`book`, `best`, `excellent`, `good`, `inaccuracy`, `mistake`, `blunder`), accuracy %, and ACPL.
- **Hybrid Opening Explorer**: Bundled local ECO database (112+ lines with strategic ideas) + optional Polyglot `.bin` books + live Lichess Opening Explorer API (Club & Masters win rates).
- **Multi-Account Player Mapping**: Map multiple Chess.com and Lichess usernames to a single Player profile and sync game archives with automatic deduplication, or import PGNs (paste / `.pgn` file).
- **ML Player Insights (`scikit-learn` + `numpy`)**:
  - 6-axis Playstyle Radar & Archetype Classifier (cosine similarity)
  - K-Means Game Clustering
  - Time Management Analytics from `[%clk ...]` tags (phase averages, `<60s` time-trouble blunder multiplier, `<2s` rush errors)
  - Opening Performance, Head-to-Head Opponent records, Suggested Counters to opening leaks, and New Opening recommendations.
- **Free-Tier AI Fleet + Local Ollama Fallback**:
  - Automatic failover across Gemini (`gemini-3.8-flash`, `gemini-4-hydrogen`), Groq (`openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-20b`), OpenRouter (`openrouter/free`, `gemma-4-31b-it:free`, `nemotron-3-ultra-550b-a55b:free`), and Local Ollama as the final fallback.
  - Always displays which model answered (and whether it fell back), plus a persistent dropdown to switch or pin any model at any time.
- **MCP Server (`backend/mcp_server.py`)**: Exposes Stockfish, Opening Explorer, ML Player Insights, and SQLite game search as standard Model Context Protocol tools.

## Quick Start (Linux Mint)
```bash
unzip chess-coach-local.zip
cd chess-coach-local
chmod +x setup.sh start.sh
./setup.sh
./start.sh
```
Open **Settings** in the app to add one or more free API keys (Google AI Studio, Groq, or OpenRouter) and/or detect your local Ollama models.

## Running the Standalone MCP Server
```bash
source .venv/bin/activate
python backend/mcp_server.py
```
