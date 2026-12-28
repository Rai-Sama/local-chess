import sys
from pathlib import Path
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import config
import database
from services.llm_fleet import LLMFleet, LLMFleetError
from services.ml_insights import compute_player_insights
from services.pgn_importer import import_pgn_text, parse_clock_seconds, parse_time_control
from services.stockfish_service import cp_to_win_pct


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_chess.db"
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.init_db()
    return db_file


def test_cp_to_win_pct_checkmate_white_and_black():
    # White delivers checkmate -> mate_in=0, cp=+10000 -> 100.0%
    assert cp_to_win_pct(10000, 0) == 100.0
    # Black delivers checkmate -> mate_in=0, cp=-10000 -> 0.0%
    assert cp_to_win_pct(-10000, 0) == 0.0
    # Forced mate in N
    assert cp_to_win_pct(10000, 3) == 100.0
    assert cp_to_win_pct(-10000, -2) == 0.0
    # Equal position
    assert cp_to_win_pct(0, None) == pytest.approx(50.0, abs=0.1)


def test_clock_and_time_control_parsing():
    assert parse_clock_seconds("{[%clk 0:09:58.5]}") == 598.5
    assert parse_clock_seconds("no clock here") is None
    assert parse_time_control("600+0") == (600.0, 0.0, "rapid")
    assert parse_time_control("180+2") == (180.0, 2.0, "blitz")
    assert parse_time_control("60+0") == (60.0, 0.0, "bullet")
    assert parse_time_control("-") == (None, 0.0, "unknown")


def test_import_pgn_dedup_and_variant_skip(temp_db):
    pgn = '''
[Event "Rated Blitz"]
[Site "Lichess"]
[Date "2026.12.20"]
[White "Alice"]
[Black "Bob"]
[Result "1-0"]
[TimeControl "180+2"]

1. e4 {[%clk 0:03:00]} 1... e5 {[%clk 0:02:59]} 2. Nf3 {[%clk 0:02:58]} 1-0

[Event "Rated Antichess"]
[Site "Lichess"]
[Date "2026.12.21"]
[White "Alice"]
[Black "Bob"]
[Result "0-1"]
[Variant "Antichess"]
[TimeControl "180+0"]

1. e3 b5 2. Bxb5 0-1
'''
    r1 = import_pgn_text(pgn, source="lichess")
    assert r1["imported"] == 1
    assert r1["skipped_variants"] == 1
    assert r1["duplicates"] == 0

    r2 = import_pgn_text(pgn, source="lichess")
    assert r2["imported"] == 0
    assert r2["duplicates"] == 1


def test_insights_ignores_quarantined_games(temp_db):
    with database.get_db() as conn:
        pid = conn.execute("INSERT INTO players (display_name) VALUES (?)", ("Alice",)).lastrowid
        conn.execute(
            "INSERT INTO player_accounts (player_id, platform, username) VALUES (?, ?, ?)",
            (pid, "lichess", "Alice"),
        )

    pgn = '''
[Event "Rated Rapid"]
[Site "Lichess"]
[Date "2026.12.20"]
[White "Alice"]
[Black "Human1"]
[Result "1-0"]
[TimeControl "600+0"]

1. e4 e5 2. Nf3 Nc6 1-0

[Event "Rated Rapid"]
[Site "Lichess"]
[Date "2026.12.21"]
[White "Human2"]
[Black "Alice"]
[Result "1-0"]
[TimeControl "600+0"]

1. d4 d5 2. c4 e6 1-0
'''
    res = import_pgn_text(pgn, source="lichess")
    assert res["imported"] == 2
    g1, g2 = res["game_ids"]

    # Mark game 1 legitimately analyzed (1) and game 2 quarantined (-1)
    with database.get_db() as conn:
        conn.execute("UPDATE games SET analyzed = 1, white_accuracy = 88.0, white_acpl = 25.0, blunders_white = 0 WHERE id = ?", (g1,))
        conn.execute("UPDATE games SET analyzed = -1, black_accuracy = NULL, blunders_black = 0 WHERE id = ?", (g2,))

    ins = compute_player_insights(pid)
    assert ins["total_games"] == 2
    # Quarantined game (-1) MUST NOT be counted as analyzed!
    assert ins["analyzed_games"] == 1
    assert ins["sides"]["combined"]["analyzed_games"] == 1
    assert ins["sides"]["black"]["analyzed_games"] == 0


def test_security_mask_and_stockfish_path_validation():
    assert config.mask_api_key("AIzaSySecretKey1234") == "••••••••1234"
    assert config.is_masked_key("••••••••1234") is True
    assert config.mask_api_key("") == ""

    with pytest.raises(ValueError):
        config.validate_stockfish_path("/bin/sh")
    assert config.validate_stockfish_path("/usr/games/stockfish").endswith("stockfish")


def test_llm_fleet_null_content_raises_clean_error():
    with pytest.raises(LLMFleetError):
        LLMFleet._extract_openai_content({"choices": [{"message": {"content": None}}]})
    assert LLMFleet._extract_openai_content({"choices": [{"message": {"content": "  Nf3 is strong  "}}]}) == "Nf3 is strong"
