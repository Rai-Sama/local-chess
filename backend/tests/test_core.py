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


def test_v5_per_account_ratings_and_blunder_drills(temp_db):
    with database.get_db() as conn:
        pid = conn.execute("INSERT INTO players (display_name) VALUES (?)", ("Anshuman",)).lastrowid
        conn.execute("INSERT INTO player_accounts (player_id, platform, username) VALUES (?, ?, ?)", (pid, "chesscom", "AnshuCC"))
        conn.execute("INSERT INTO player_accounts (player_id, platform, username) VALUES (?, ?, ?)", (pid, "lichess", "AnshuLi"))

    pgn_cc = '''
[Event "Live Chess"]
[Site "Chess.com"]
[Date "2026.12.10"]
[White "AnshuCC"]
[Black "Opp1"]
[Result "0-1"]
[WhiteElo "1250"]
[BlackElo "1260"]
[TimeControl "180+0"]

1. e4 {[%clk 0:02:59]} 1... e5 {[%clk 0:02:58]} 2. Qh5 {[%clk 0:00:20]} 2... Nc6 {[%clk 0:02:55]} 0-1
'''
    pgn_li = '''
[Event "Rated Blitz"]
[Site "Lichess"]
[Date "2026.12.11"]
[White "Opp2"]
[Black "AnshuLi"]
[Result "0-1"]
[WhiteElo "1620"]
[BlackElo "1640"]
[TimeControl "180+2"]

1. d4 {[%clk 0:03:00]} 1... d5 {[%clk 0:02:59]} 0-1
'''
    r1 = import_pgn_text(pgn_cc, source="chesscom")
    r2 = import_pgn_text(pgn_li, source="lichess")
    g_cc = r1["game_ids"][0]
    g_li = r2["game_ids"][0]

    # Simulate Stockfish analysis marking ply 3 (2. Qh5 with 20s left) as a blunder
    with database.get_db() as conn:
        conn.execute("UPDATE games SET analyzed = 1, white_accuracy = 55.0, blunders_white = 1 WHERE id = ?", (g_cc,))
        conn.execute(
            "UPDATE game_moves SET classification = 'blunder', cp_loss = 320, best_move_uci = 'g1f3', best_move_san = 'Nf3' WHERE game_id = ? AND ply = 3",
            (g_cc,),
        )
        conn.execute("UPDATE games SET analyzed = 1, black_accuracy = 92.0, blunders_black = 0 WHERE id = ?", (g_li,))

    ins = compute_player_insights(pid)
    # Two separate rating accounts (Chess.com ~1250 vs Lichess ~1640)
    assert len(ins["rating_accounts"]) == 2
    assert "chesscom:anshucc" in ins["rating_series_by_account"]
    assert "lichess:anshuli" in ins["rating_series_by_account"]

    # Account filter isolates just Lichess
    ins_li = compute_player_insights(pid, account_filter="lichess:anshuli")
    assert ins_li["total_games"] == 1
    assert len(ins_li["rating_accounts"]) == 1

    # Blunder breakdown classifies <30s clock blunder as time_scramble & generates a blunder puzzle
    ts_bucket = next(b for b in ins["blunder_breakdown"] if b["key"] == "time_scramble")
    assert ts_bucket["count"] == 1
    assert len(ins["blunder_puzzles"]) == 1
    assert ins["blunder_puzzles"][0]["best_move_san"] == "Nf3"
