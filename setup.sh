#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

echo "=== Local Chess Coach — Linux Mint Setup ==="

# 1. Python virtual environment
if [ ! -d ".venv" ]; then
  echo "[1/4] Creating Python virtual environment (.venv)..."
  python3 -m venv .venv
fi
source .venv/bin/activate
echo "[1/4] Installing Python backend dependencies..."
pip install --upgrade pip -q
pip install -r backend/requirements.txt

# 2. Download Stockfish 19 universal Linux x86-64 binary
mkdir -p "$PROJECT_DIR/bin"
if [ ! -x "$PROJECT_DIR/bin/stockfish" ]; then
  echo "[2/4] Downloading latest Stockfish 19 universal Linux binary from GitHub..."
  SF_URL="$(python3 - <<'PY'
import json, urllib.request
req = urllib.request.Request(
    "https://api.github.com/repos/official-stockfish/Stockfish/releases/latest",
    headers={"User-Agent": "LocalChessCoach-Installer"},
)
try:
    with urllib.request.urlopen(req, timeout=15) as r:
        rel = json.loads(r.read().decode())
    assets = rel.get("assets", [])
    # Prefer universal linux x86-64 tarball (Stockfish 19+)
    picks = [a["browser_download_url"] for a in assets if "ubuntu-x86-64" in a["name"] and a["name"].endswith(".tar")]
    if not picks:
        picks = [a["browser_download_url"] for a in assets if "linux" in a["name"].lower() and "x86-64" in a["name"].lower() and ".tar" in a["name"]]
    print(picks[0] if picks else "")
except Exception:
    print("")
PY
)"
  if [ -n "$SF_URL" ]; then
    TMP_DIR="$(mktemp -d)"
    echo "      Fetching: $SF_URL"
    curl -fL "$SF_URL" -o "$TMP_DIR/stockfish.tar"
    tar -xf "$TMP_DIR/stockfish.tar" -C "$TMP_DIR"
    SF_BIN="$(find "$TMP_DIR" -type f -executable -name 'stockfish*' ! -name '*.tar*' ! -name '*.txt' ! -name '*.md' ! -name '*.sh' | head -n 1)"
    if [ -n "$SF_BIN" ]; then
      cp "$SF_BIN" "$PROJECT_DIR/bin/stockfish"
      chmod +x "$PROJECT_DIR/bin/stockfish"
      echo "      Installed Stockfish to $PROJECT_DIR/bin/stockfish"
    fi
    rm -rf "$TMP_DIR"
  fi
fi

if [ ! -x "$PROJECT_DIR/bin/stockfish" ]; then
  echo "      GitHub binary fetch skipped or failed. Checking system Stockfish..."
  if ! command -v stockfish >/dev/null 2>&1; then
    echo "      Installing distro stockfish via apt (you may be prompted for sudo)..."
    sudo apt-get update && sudo apt-get install -y stockfish
  fi
fi

# 3. Frontend build
echo "[3/4] Installing frontend dependencies and building React UI..."
if ! command -v npm >/dev/null 2>&1; then
  echo "ERROR: Node.js / npm not found. Install with: sudo apt install nodejs npm"
  exit 1
fi
cd "$PROJECT_DIR/frontend"
npm install
npm run build
cd "$PROJECT_DIR"

# 4. Desktop launcher (optional)
echo "[4/4] Creating Linux Mint desktop entry..."
mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/local-chess-coach.desktop" <<EOF
[Desktop Entry]
Name=Local Chess Coach
Comment=Local Stockfish 19 Chess Analysis & AI Coach
Exec=$PROJECT_DIR/start.sh
Icon=applications-games
Terminal=true
Type=Application
Categories=Game;BoardGame;
EOF

echo ""
echo "Setup complete! Run ./start.sh to launch Local Chess Coach."
