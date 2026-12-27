import sqlite3
from contextlib import contextmanager
from typing import Iterator
from config import DB_PATH

SCHEMA_SQL = '''
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS players (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    display_name TEXT NOT NULL UNIQUE,
    notes TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS player_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id INTEGER NOT NULL,
    platform TEXT NOT NULL CHECK(platform IN ('chesscom', 'lichess', 'otb', 'other')),
    username TEXT NOT NULL,
    last_synced_at TEXT,
    UNIQUE(platform, username COLLATE NOCASE),
    FOREIGN KEY(player_id) REFERENCES players(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS games (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pgn_hash TEXT NOT NULL UNIQUE,
    source TEXT DEFAULT 'pgn',
    source_game_id TEXT DEFAULT '',
    event TEXT DEFAULT '',
    site TEXT DEFAULT '',
    date_played TEXT DEFAULT '',
    time_control TEXT DEFAULT '',
    time_class TEXT DEFAULT 'unknown',
    result TEXT DEFAULT '*',
    termination TEXT DEFAULT '',
    white_name TEXT NOT NULL,
    black_name TEXT NOT NULL,
    white_elo INTEGER,
    black_elo INTEGER,
    white_player_id INTEGER,
    black_player_id INTEGER,
    eco TEXT DEFAULT '',
    opening_name TEXT DEFAULT '',
    pgn_text TEXT NOT NULL,
    total_plies INTEGER DEFAULT 0,
    has_clock_data INTEGER DEFAULT 0,
    analyzed INTEGER DEFAULT 0,
    analysis_depth INTEGER DEFAULT 0,
    white_accuracy REAL,
    black_accuracy REAL,
    white_acpl REAL,
    black_acpl REAL,
    blunders_white INTEGER DEFAULT 0,
    blunders_black INTEGER DEFAULT 0,
    mistakes_white INTEGER DEFAULT 0,
    mistakes_black INTEGER DEFAULT 0,
    inaccuracies_white INTEGER DEFAULT 0,
    inaccuracies_black INTEGER DEFAULT 0,
    book_plies INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(white_player_id) REFERENCES players(id) ON DELETE SET NULL,
    FOREIGN KEY(black_player_id) REFERENCES players(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS game_moves (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id INTEGER NOT NULL,
    ply INTEGER NOT NULL,
    san TEXT NOT NULL,
    uci TEXT NOT NULL,
    fen_before TEXT NOT NULL,
    fen_after TEXT NOT NULL,
    clock_sec REAL,
    time_spent_sec REAL,
    eval_cp INTEGER,
    mate_in INTEGER,
    best_move_uci TEXT,
    best_move_san TEXT,
    cp_loss INTEGER,
    classification TEXT DEFAULT '',
    pv_json TEXT DEFAULT '[]',
    is_book INTEGER DEFAULT 0,
    opening_name TEXT DEFAULT '',
    UNIQUE(game_id, ply),
    FOREIGN KEY(game_id) REFERENCES games(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_games_white_player ON games(white_player_id);
CREATE INDEX IF NOT EXISTS idx_games_black_player ON games(black_player_id);
CREATE INDEX IF NOT EXISTS idx_games_eco ON games(eco);
CREATE INDEX IF NOT EXISTS idx_games_date ON games(date_played);
CREATE INDEX IF NOT EXISTS idx_games_analyzed ON games(analyzed);
CREATE INDEX IF NOT EXISTS idx_moves_game_ply ON game_moves(game_id, ply);
'''

def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH, timeout=30.0) as conn:
        conn.executescript(SCHEMA_SQL)
        conn.commit()

@contextmanager
def get_db() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
