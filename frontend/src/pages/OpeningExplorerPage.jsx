import React, { useEffect, useState } from "react";
import { Chess } from "chess.js";
import { Chessboard } from "react-chessboard";
import { RotateCcw, Undo2, Search, Cpu } from "lucide-react";
import { api } from "../api";
import AiChatPanel from "../components/AiChatPanel";

export default function OpeningExplorerPage({ selectedModel, onModelMeta }) {
  const [game, setGame] = useState(new Chess());
  const [movesSan, setMovesSan] = useState([]);
  const [database, setDatabase] = useState("lichess");
  const [explorer, setExplorer] = useState(null);
  const [catalog, setCatalog] = useState([]);
  const [searchQ, setSearchQ] = useState("");
  const [sfEval, setSfEval] = useState(null);

  const fen = game.fen();

  useEffect(() => {
    api.openingCatalog(searchQ).then(setCatalog).catch(() => {});
  }, [searchQ]);

  useEffect(() => {
    let cancelled = false;
    setSfEval(null);
    api.exploreOpening(fen, database).then((d) => {
      if (!cancelled) setExplorer(d);
    }).catch(() => {});
    return () => { cancelled = true; };
  }, [fen, database]);

  function makeSanMove(san) {
    const next = new Chess(game.fen());
    const mv = next.move(san);
    if (!mv) return false;
    setGame(next);
    setMovesSan((prev) => [...prev, mv.san]);
    return true;
  }

  function onDrop(sourceSquare, targetSquare) {
    const next = new Chess(game.fen());
    try {
      const mv = next.move({ from: sourceSquare, to: targetSquare, promotion: "q" });
      if (!mv) return false;
      setGame(next);
      setMovesSan((prev) => [...prev, mv.san]);
      return true;
    } catch {
      return false;
    }
  }

  function loadCatalogLine(movesStr) {
    const next = new Chess();
    const list = [];
    for (const san of movesStr.split(" ").filter(Boolean)) {
      const mv = next.move(san);
      if (mv) list.push(mv.san);
    }
    setGame(next);
    setMovesSan(list);
  }

  function undoMove() {
    const next = new Chess();
    const trimmed = movesSan.slice(0, -1);
    for (const san of trimmed) next.move(san);
    setGame(next);
    setMovesSan(trimmed);
  }

  function resetBoard() {
    setGame(new Chess());
    setMovesSan([]);
  }

  async function evalNow() {
    const res = await api.analyzePosition(fen, 15, 2);
    setSfEval(res);
  }

  return (
    <div className="mx-auto grid max-w-[1600px] grid-cols-1 gap-4 p-4 lg:grid-cols-12">
      {/* Left: Board + ECO Catalog */}
      <div className="lg:col-span-4 space-y-3">
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-3">
          <Chessboard
            position={fen}
            onPieceDrop={onDrop}
            customDarkSquareStyle={{ backgroundColor: "#334155" }}
            customLightSquareStyle={{ backgroundColor: "#cbd5e1" }}
          />
          <div className="mt-2.5 flex items-center justify-between gap-2">
            <div className="flex gap-1.5">
              <button onClick={undoMove} className="flex items-center gap-1 rounded bg-slate-800 px-2.5 py-1 text-xs hover:bg-slate-700">
                <Undo2 className="h-3.5 w-3.5" /> Undo
              </button>
              <button onClick={resetBoard} className="flex items-center gap-1 rounded bg-slate-800 px-2.5 py-1 text-xs hover:bg-slate-700">
                <RotateCcw className="h-3.5 w-3.5" /> Reset
              </button>
            </div>
            <button onClick={evalNow} className="flex items-center gap-1 rounded bg-emerald-600 px-2.5 py-1 text-xs text-white hover:bg-emerald-500">
              <Cpu className="h-3.5 w-3.5" /> Stockfish Eval
            </button>
          </div>
          {movesSan.length > 0 && (
            <div className="mt-2 rounded bg-slate-950 p-2 font-mono text-xs text-slate-300">
              {movesSan.join(" ")}
            </div>
          )}
          {sfEval?.lines?.[0] && (
            <div className="mt-2 rounded bg-emerald-950/40 border border-emerald-700/40 p-2 font-mono text-xs text-emerald-300">
              SF19: {sfEval.lines[0].mate_in != null ? `M${sfEval.lines[0].mate_in}` : `${(sfEval.lines[0].eval_cp / 100).toFixed(2)}`} — {sfEval.lines[0].pv_san.slice(0, 6).join(" ")}
            </div>
          )}
        </div>

        {/* Searchable Local ECO Catalog */}
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-3 space-y-2">
          <div className="flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5">
            <Search className="h-3.5 w-3.5 text-slate-400" />
            <input
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
              placeholder="Search ECO catalog (e.g., Sicilian, London, B90)..."
              className="flex-1 bg-transparent text-xs text-white outline-none"
            />
          </div>
          <div className="max-h-56 overflow-y-auto space-y-1">
            {catalog.map((c, idx) => (
              <button
                key={idx}
                onClick={() => loadCatalogLine(c.moves)}
                className="w-full rounded-lg bg-slate-950/70 px-2.5 py-1.5 text-left text-xs hover:bg-slate-800"
              >
                <div className="flex justify-between">
                  <span className="font-semibold text-sky-300">{c.eco} · {c.name}</span>
                  <span className="text-[10px] uppercase text-slate-500">{c.style}</span>
                </div>
                <div className="font-mono text-[10px] text-slate-400">{c.moves}</div>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Middle: Hybrid Explorer Moves & Win Rates */}
      <div className="lg:col-span-4 rounded-xl border border-slate-800 bg-slate-900 p-4 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-white">Hybrid Opening Book</h3>
          <div className="flex rounded-lg border border-slate-700 bg-slate-950 p-0.5 text-xs">
            <button
              onClick={() => setDatabase("lichess")}
              className={`rounded px-2.5 py-1 ${database === "lichess" ? "bg-emerald-600 text-white" : "text-slate-400"}`}
            >
              Lichess Club
            </button>
            <button
              onClick={() => setDatabase("masters")}
              className={`rounded px-2.5 py-1 ${database === "masters" ? "bg-emerald-600 text-white" : "text-slate-400"}`}
            >
              Masters
            </button>
          </div>
        </div>

        {explorer?.opening && (
          <div className="rounded-lg border border-sky-500/30 bg-sky-950/30 p-3 text-xs">
            <div className="font-bold text-sky-300">{explorer.opening.eco} · {explorer.opening.name}</div>
            {explorer.opening.ideas && <p className="mt-1 text-slate-300">{explorer.opening.ideas}</p>}
          </div>
        )}

        <div className="space-y-1.5">
          {(explorer?.book_moves || []).map((m) => (
            <button
              key={m.uci}
              onClick={() => makeSanMove(m.san)}
              className="w-full rounded-lg border border-slate-800 bg-slate-950 p-2.5 text-left hover:border-emerald-500/60"
            >
              <div className="flex items-center justify-between text-xs">
                <span className="font-bold text-white">{m.san}</span>
                <span className="text-[11px] text-slate-400">
                  {m.games != null ? `${m.games.toLocaleString()} games (${m.play_pct}%)` : m.opening_name || "Local ECO"}
                </span>
              </div>
              {m.white_pct != null && (
                <div className="mt-1.5 flex h-2 overflow-hidden rounded-full bg-slate-800">
                  <div style={{ width: `${m.white_pct}%` }} className="bg-slate-100" title={`White ${m.white_pct}%`} />
                  <div style={{ width: `${m.draw_pct}%` }} className="bg-slate-500" title={`Draw ${m.draw_pct}%`} />
                  <div style={{ width: `${m.black_pct}%` }} className="bg-slate-900" title={`Black ${m.black_pct}%`} />
                </div>
              )}
            </button>
          ))}
          {(!explorer?.book_moves || explorer.book_moves.length === 0) && (
            <p className="text-xs text-slate-500">No further book continuations found. Ask the AI Tutor or run Stockfish!</p>
          )}
        </div>
      </div>

      {/* Right: AI Opening Tutor */}
      <div className="lg:col-span-4 h-[720px]">
        <AiChatPanel
          title="AI Opening Tutor"
          selectedModel={selectedModel}
          onModelMeta={onModelMeta}
          quickPrompts={[
            "Explain the main plans and pawn breaks in this opening",
            "What are the top 3 traps to watch out for here?",
            "Quiz me on the best move and idea in this position",
          ]}
          onAsk={(q, history, model_id) =>
            api.aiOpeningTutor({ fen, moves_san: movesSan, question: q, model_id, history })
          }
        />
      </div>
    </div>
  );
}
