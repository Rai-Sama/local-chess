import asyncio
import json
from typing import Any, Dict, List, Optional
from services.llm_fleet import llm_fleet
from services.ml_insights import compute_player_insights
from services.opening_service import opening_service
from services.stockfish_service import stockfish_service

COACH_SYSTEM_PROMPT = '''You are a sharp, encouraging FIDE-titled Chess Coach inside a local Linux chess analysis app.
You are ALWAYS grounded in real tool outputs from Stockfish 19, a Hybrid Opening Book (ECO + Lichess Explorer), and a diagnostic player profiler.
Rules:
- Never hallucinate engine evaluations or statistics; cite the exact centipawn/mate scores, phase CPLs, White vs Black splits, and metrics provided in context.
- Keep explanations concrete, practical, and easy to follow using standard algebraic notation (SAN).
- Explicitly separate White vs Black advice whenever discussing openings or repertoire.
- Format cleanly in Markdown with short headings, bullet points, and bold moves.'''


async def explain_position_or_move(
    fen: str,
    played_move: Optional[str] = None,
    question: Optional[str] = None,
    model_id: Optional[str] = None,
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    tools_used = []
    context_parts = [f"Current FEN: {fen}"]

    book = await opening_service.get_explorer_data(fen)
    tools_used.append("get_opening_info")
    if book.get("opening"):
        op = book["opening"]
        context_parts.append(f"Opening: {op.get('eco', '')} {op.get('name', '')} — {op.get('ideas', '')}")
    if book.get("book_moves"):
        top_bm = ", ".join(
            f"{m['san']} ({m['play_pct']}% played, W:{m['white_pct']}%/D:{m['draw_pct']}%/B:{m['black_pct']}%)"
            if m.get("play_pct") is not None else f"{m['san']} (local ECO)"
            for m in book["book_moves"][:5]
        )
        context_parts.append(f"Book Moves: {top_bm}")

    try:
        sf = await asyncio.to_thread(stockfish_service.analyze_position, fen, 15, 3)
        tools_used.append("analyze_position_stockfish")
        lines_txt = []
        for ln in sf.get("lines", []):
            ev = f"Mate in {ln['mate_in']}" if ln.get("mate_in") is not None else f"{(ln['eval_cp'] or 0)/100:+.2f}"
            lines_txt.append(f"Line {ln['multipv']} ({ev}): {' '.join(ln['pv_san'][:6])}")
        context_parts.append("Stockfish Multi-PV:\n" + "\n".join(lines_txt))
    except Exception as exc:
        context_parts.append(f"Stockfish unavailable: {exc}")

    if played_move:
        context_parts.append(f"Move played in the game: {played_move}")

    user_prompt = question or (
        f"Explain the move {played_move} in this position compared to Stockfish's top recommendations and book theory."
        if played_move
        else "Explain the key plans, threats, and best candidate moves in this position."
    )

    msgs = list(history or [])
    msgs.append({
        "role": "user",
        "content": f"[MCP TOOL CONTEXT]\n{chr(10).join(context_parts)}\n\n[PLAYER QUESTION]\n{user_prompt}",
    })

    result = await llm_fleet.generate(msgs, system=COACH_SYSTEM_PROMPT, preferred_model_id=model_id)
    result["tools_used"] = tools_used
    return result


async def coach_player_insights(
    player_id: int,
    time_class: str = "all",
    include_unknown: bool = False,
    date_range: str = "all",
    account_filter: str = "all",
    question: Optional[str] = None,
    model_id: Optional[str] = None,
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    insights = await asyncio.to_thread(
        compute_player_insights,
        player_id,
        time_class,
        include_unknown,
        date_range,
        account_filter,
    )
    compact = {
        "player": insights.get("player", {}).get("display_name"),
        "filters": insights.get("filters"),
        "total_games": insights.get("total_games"),
        "analyzed_games": insights.get("analyzed_games"),
        "sides": insights.get("sides"),
        "recent_vs_baseline": insights.get("recent_vs_baseline"),
        "blunder_breakdown": [{"label": b["label"], "count": b["count"], "pct": b["pct"]} for b in (insights.get("blunder_breakdown") or [])],
        "early_deviations": insights.get("early_deviations"),
        "action_report": {
            "going_right": insights.get("action_report", {}).get("going_right"),
            "needs_work": insights.get("action_report", {}).get("needs_work"),
        },
        "time_management": {
            k: v for k, v in (insights.get("time_management") or {}).items() if k != "time_collapses"
        },
        "top_white_openings": (insights.get("openings") or {}).get("white", [])[:6],
        "top_black_openings": (insights.get("openings") or {}).get("black", [])[:6],
        "recommendations": insights.get("recommendations"),
    }

    user_prompt = question or (
        "Give me a concrete, prioritized coaching report based on these filtered stats: "
        "1) What is going right (White & Black), 2) My #1 rating leak by game phase & time control, "
        "and 3) Specific White vs Black opening fixes + a 2-week training plan."
    )
    msgs = list(history or [])
    msgs.append({
        "role": "user",
        "content": f"[DIAGNOSTIC PLAYER INSIGHTS JSON]\n{json.dumps(compact, indent=2)}\n\n[QUESTION]\n{user_prompt}",
    })

    result = await llm_fleet.generate(msgs, system=COACH_SYSTEM_PROMPT, preferred_model_id=model_id)
    result["tools_used"] = ["get_player_insights_diagnostic"]
    return result


async def opening_tutor_chat(
    fen: str,
    moves_san: List[str],
    question: str,
    model_id: Optional[str] = None,
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    book = await opening_service.get_explorer_data(fen)
    tools_used = ["get_opening_info"]
    sf_summary = ""
    try:
        sf = await asyncio.to_thread(stockfish_service.analyze_position, fen, 14, 2)
        tools_used.append("analyze_position_stockfish")
        if sf.get("lines"):
            top = sf["lines"][0]
            ev = f"Mate {top['mate_in']}" if top.get("mate_in") is not None else f"{(top['eval_cp'] or 0)/100:+.2f}"
            sf_summary = f"Stockfish Eval: {ev}, Best Line: {' '.join(top['pv_san'][:6])}"
    except Exception:
        pass

    op = book.get("opening") or {}
    bm_str = ", ".join(m["san"] for m in book.get("book_moves", [])[:6])
    ctx = (
        f"Opening Line Played: {' '.join(moves_san) or '(Starting Position)'}\n"
        f"FEN: {fen}\n"
        f"Identified Opening: {op.get('eco', '')} {op.get('name', 'Custom/Out of Book')}\n"
        f"Core Ideas: {op.get('ideas', 'N/A')}\n"
        f"Popular Book Continuations: {bm_str or 'None in book'}\n"
        f"{sf_summary}"
    )
    msgs = list(history or [])
    msgs.append({"role": "user", "content": f"[OPENING CONTEXT]\n{ctx}\n\n[STUDENT QUESTION]\n{question}"})
    result = await llm_fleet.generate(msgs, system=COACH_SYSTEM_PROMPT, preferred_model_id=model_id)
    result["tools_used"] = tools_used
    return result
