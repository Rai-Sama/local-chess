import React, { useEffect, useMemo, useRef, useState } from "react";
import { Chess } from "chess.js";
import { Chessboard } from "react-chessboard";
import { RotateCcw, Undo2, Search, Cpu, BookOpen, Sparkles, Loader2 } from "lucide-react";
import { api } from "../api";

const ENGINE_ARROW_COLORS = [
  "rgba(16, 185, 129, 0.90)",
  "rgba(45, 212, 191, 0.72)",
  "rgba(251, 191, 36, 0.58)",
];

export default function OpeningExplorerPage({ onRegisterCoach, onOpenCoach }) {
  const [game, setGame] = useState(new Chess());
  const [movesSan, setMovesSan] = useState([]);
  const [database, setDatabase] = useState("lichess");
  const [explorer, setExplorer] = useState(null);
  const [catalog, setCatalog] = useState([]);
  const [searchQ, setSearchQ] = useState("");
  const [rightTab, setRightTab] = useState("book"); // book | catalog
  const [autoEval, setAutoEval] = useState(true);
  const [sfEval, setSfEval] = useState(null);
  const [sfLoading, setSfLoading] = useState(false);
  const reqIdRef = useRef(0);

  const fen = game.fen();

  useEffect(() => {
    api.openingCatalog(searchQ).then(setCatalog).catch(() => {});
  }, [searchQ]);

  useEffect(() => {
    let cancelled = false;
    api.exploreOpening(fen, database).then((d) => {
      if (!cancelled) setExplorer(d);
    }).catch(() => {});
    return () => { cancelled = true; };
  }, [fen, database]);

  useEffect(() => {
    if (!autoEval) return;
    const myId = ++reqIdRef.current;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setSfLoading(true);
      try {
        const res = await api.analyzePosition(fen, 15, 3, controller.signal);
        if (reqIdRef.current === myId) setSfEval(res);
      } catch {}
      finally {
        if (reqIdRef.current === myId) setSfLoading(false);
      }
    }, 180);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [fen, autoEval]);

  useEffect(() => {
    if (!onRegisterCoach) return;
    const opLabel = explorer?.opening ? `${explorer.opening.eco} ${explorer.opening.name}` : "Custom Opening Position";
    onRegisterCoach({
      title: "AI Opening Tutor",
      subtitle: opLabel,
      quickPrompts: [
        "Explain the main strategic plans and pawn breaks in this opening",
        "What are the top 3 traps to watch out for here?",
        "Quiz me on the best move and idea in this position",
      ],
      onAsk: (q, history, model_id) =>
        api.aiOpeningTutor({ fen, moves_san: movesSan, question: q, model_id, history }),
    });
  }, [fen, movesSan, explorer]);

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
    setRightTab("book");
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

  const arrows = useMemo(() => {
    const arr = [];
    if (sfEval?.fen === fen && sfEval.lines?.length > 0) {
      sfEval.lines.slice(0, 3).forEach((ln, idx) => {
        if (ln.best_move_uci && ln.best_move_uci.length >= 4) {
          arr.push([ln.best_move_uci.slice(0, 2), ln.best_move_uci.slice(2, 4), ENGINE_ARROW_COLORS[idx]]);
        }
      });
    }
    return arr;
  }, [sfEval, fen]);

  return (
    <div className="mx-auto max-w-[1520px] grid grid-cols-1 gap-5 p-4 lg:grid-cols-12 items-start">
      {/* Left: Large Interactive Board + Stockfish Strip */}
      <div className="lg:col-span-6 space-y-3">
        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-4">
          <div className="mx-auto max-w-[520px]">
            <Chessboard
              position={fen}
              onPieceDrop={onDrop}
              customArrows={arrows}
              customDarkSquareStyle={{ backgroundColor: "#334155" }}
              customLightSquareStyle={{ backgroundColor: "#cbd5e1" }}
            />
          </div>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <button onClick={undoMove} className="flex items-center gap-1 rounded-lg bg-slate-800 px-3 py-1.5 text-xs hover:bg-slate-700">
                <Undo2 className="h-3.5 w-3.5" /> Undo
              </button>
              <button onClick={resetBoard} className="flex items-center gap-1 rounded-lg bg-slate-800 px-3 py-1.5 text-xs hover:bg-slate-700">
                <RotateCcw className="h-3.5 w-3.5" /> Reset
              </button>
              <label className="ml-2 flex items-center gap-1.5 text-xs text-slate-300 cursor-pointer">
                <input type="checkbox" checked={autoEval} onChange={(e) => setAutoEval(e.target.checked)} className="accent-emerald-500" />
                Live Stockfish
              </label>
            </div>
            <button onClick={onOpenCoach} className="flex items-center gap-1.5 rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-amber-400">
              <Sparkles className="h-3.5 w-3.5" /> Ask Opening Tutor
            </button>
          </div>
          {movesSan.length > 0 && (
            <div className="mt-2.5 rounded-lg bg-slate-950 p-2.5 font-mono text-xs text-slate-200">
              {movesSan.join(" ")}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900 p-3.5 space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-white">
            <Cpu className="h-4 w-4 text-emerald-400" /> Stockfish 19 Lines
            {sfLoading && <Loader2 className="h-3.5 w-3.5 animate-spin text-emerald-400" />}
          </div>
          {sfEval?.fen === fen && sfEval.lines?.length > 0 ? (
            sfEval.lines.map((ln, idx) => (
              <div key={ln.multipv} className="flex items-center gap-2 rounded bg-slate-950 px-2.5 py-1.5 font-mono text-xs">
                <span className={`w-12 font-bold ${idx === 0 ? "text-emerald-400" : idx === 1 ? "text-teal-300" : "text-amber-300"}`}>
                  {ln.mate_in != null ? `M${ln.mate_in}` : `${ln.eval_cp >= 0 ? "+" : ""}${(ln.eval_cp / 100).toFixed(2)}`}
                </span>
                <span className="text-slate-200 truncate">{ln.pv_san.slice(0, 8).join(" ")}</span>
              </div>
            ))
          ) : (
            <div className="text-xs text-slate-500">Evaluating...</div>
          )}
        </div>
      </div>

      {/* Right: Spacious Tabbed Hybrid Book & ECO Catalog */}
      <div className="lg:col-span-6 rounded-2xl border border-slate-800 bg-slate-900 overflow-hidden">
        <div className="flex border-b border-slate-800 bg-slate-950/60">
          <button
            onClick={() => setRightTab("book")}
            className={`flex flex-1 items-center justify-center gap-2 py-3 text-xs font-semibold ${
              rightTab === "book" ? "border-b-2 border-emerald-500 text-white bg-slate-900" : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <BookOpen className="h-4 w-4" /> Hybrid Opening Book
          </button>
          <button
            onClick={() => setRightTab("catalog")}
            className={`flex flex-1 items-center justify-center gap-2 py-3 text-xs font-semibold ${
              rightTab === "catalog" ? "border-b-2 border-sky-500 text-white bg-slate-900" : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <Search className="h-4 w-4" /> Local ECO Catalog ({catalog.length})
          </button>
        </div>

        {rightTab === "book" && (
          <div className="p-4 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs text-slate-400">Click any move to play it on the board</span>
              <div className="flex rounded-lg border border-slate-700 bg-slate-950 p-0.5 text-xs">
                <button onClick={() => setDatabase("lichess")} className={`rounded px-2.5 py-1 ${database === "lichess" ? "bg-emerald-600 text-white" : "text-slate-400"}`}>
                  Lichess Club
                </button>
                <button onClick={() => setDatabase("masters")} className={`rounded px-2.5 py-1 ${database === "masters" ? "bg-emerald-600 text-white" : "text-slate-400"}`}>
                  Masters
                </button>
              </div>
            </div>

            {explorer?.online_error && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-950/30 p-2.5 text-xs text-amber-200">
                {explorer.online_error}
              </div>
            )}

            {explorer?.opening && (
              <div className="rounded-xl border border-sky-500/30 bg-sky-950/30 p-3.5 text-xs">
                <div className="text-sm font-bold text-sky-300">{explorer.opening.eco} · {explorer.opening.name}</div>
                {explorer.opening.ideas && <p className="mt-1 text-slate-300 leading-relaxed">{explorer.opening.ideas}</p>}
              </div>
            )}

            <div className="space-y-2 max-h-[460px] overflow-y-auto pr-1">
              {(explorer?.book_moves || []).map((m) => (
                <button
                  key={m.uci}
                  onClick={() => makeSanMove(m.san)}
                  className="w-full rounded-xl border border-slate-800 bg-slate-950 p-3 text-left hover:border-emerald-500/60 transition"
                >
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-bold text-white">{m.san}</span>
                    <span className="text-xs text-slate-400">
                      {m.games != null ? `${m.games.toLocaleString()} games (${m.play_pct}%)` : m.opening_name || "Local ECO"}
                    </span>
                  </div>
                  {m.white_pct != null && (
                    <div className="mt-2 flex h-2 overflow-hidden rounded-full bg-slate-800">
                      <div style={{ width: `${m.white_pct}%` }} className="bg-slate-100" title={`White ${m.white_pct}%`} />
                      <div style={{ width: `${m.draw_pct}%` }} className="bg-slate-500" title={`Draw ${m.draw_pct}%`} />
                      <div style={{ width: `${m.black_pct}%` }} className="bg-slate-900" title={`Black ${m.black_pct}%`} />
                    </div>
                  )}
                </button>
              ))}
            </div>
          </div>
        )}

        {rightTab === "catalog" && (
          <div className="p-4 space-y-3">
            <div className="flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2">
              <Search className="h-4 w-4 text-slate-400" />
              <input
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="Search ECO catalog (Sicilian, London, Caro-Kann, B90)..."
                className="flex-1 bg-transparent text-xs text-white outline-none"
              />
            </div>
            <div className="max-h-[500px] overflow-y-auto space-y-1.5 pr-1">
              {catalog.map((c, idx) => (
                <button
                  key={idx}
                  onClick={() => loadCatalogLine(c.moves)}
                  className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2.5 text-left hover:border-sky-500/60"
                >
                  <div className="flex justify-between text-xs">
                    <span className="font-semibold text-sky-300">{c.eco} · {c.name}</span>
                    <span className="text-[10px] uppercase text-slate-500">{c.style}</span>
                  </div>
                  <div className="mt-0.5 font-mono text-[11px] text-slate-400">{c.moves}</div>
                  {c.ideas && <div className="mt-1 text-[11px] text-slate-400">{c.ideas}</div>}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
