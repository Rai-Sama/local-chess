import React, { useEffect, useMemo, useState } from "react";
import { Chess } from "chess.js";
import { Chessboard } from "react-chessboard";
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, RotateCw, Play, Cpu, BookOpen, Loader2 } from "lucide-react";
import { api } from "../api";
import EvalBar from "../components/EvalBar";
import AiChatPanel from "../components/AiChatPanel";

const CLS_BADGE = {
  book: "bg-sky-500/20 text-sky-300",
  best: "bg-emerald-500/20 text-emerald-300",
  excellent: "bg-teal-500/20 text-teal-300",
  good: "bg-slate-700 text-slate-200",
  inaccuracy: "bg-amber-500/20 text-amber-300",
  mistake: "bg-orange-500/20 text-orange-300",
  blunder: "bg-red-500/25 text-red-300",
};

function uciToArrow(uci, color) {
  if (!uci || uci.length < 4) return null;
  return [uci.slice(0, 2), uci.slice(2, 4), color];
}

export default function AnalyzePage({ initialGameId, selectedModel, onModelMeta }) {
  const [games, setGames] = useState([]);
  const [gameId, setGameId] = useState(initialGameId || "");
  const [gameData, setGameData] = useState(null);
  const [moves, setMoves] = useState([]);
  const [plyIdx, setPlyIdx] = useState(0); // 0 = startpos, 1..N = after ply
  const [orientation, setOrientation] = useState("white");

  const [sfLive, setSfLive] = useState(null);
  const [sfLoading, setSfLoading] = useState(false);
  const [sfError, setSfError] = useState("");
  const [fullAnalyzing, setFullAnalyzing] = useState(false);
  const [bookData, setBookData] = useState(null);
  const [depth, setDepth] = useState(16);

  useEffect(() => {
    api.listGames({ limit: 100 }).then((list) => {
      setGames(list);
      if (initialGameId) {
        setGameId(String(initialGameId));
      } else if (list.length > 0 && !gameId) {
        setGameId(String(list[0].id));
      }
    }).catch(() => {});
  }, [initialGameId]);

  useEffect(() => {
    if (!gameId) return;
    api.getGame(gameId).then((res) => {
      setGameData(res.game);
      setMoves(res.moves || []);
      setPlyIdx(0);
    }).catch(() => {});
  }, [gameId]);

  const currentFen = useMemo(() => {
    if (plyIdx === 0 || !moves[plyIdx - 1]) {
      return new Chess().fen();
    }
    return moves[plyIdx - 1].fen_after;
  }, [moves, plyIdx]);

  const currentMove = plyIdx > 0 ? moves[plyIdx - 1] : null;

  // Keyboard navigation
  useEffect(() => {
    const onKey = (e) => {
      if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA" || e.target.tagName === "SELECT") return;
      if (e.key === "ArrowLeft") setPlyIdx((p) => Math.max(0, p - 1));
      if (e.key === "ArrowRight") setPlyIdx((p) => Math.min(moves.length, p + 1));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [moves.length]);

  // Fetch hybrid book data on FEN change
  useEffect(() => {
    let cancelled = false;
    api.exploreOpening(currentFen, "lichess").then((d) => {
      if (!cancelled) setBookData(d);
    }).catch(() => {});
    return () => { cancelled = true; };
  }, [currentFen]);

  async function runLiveStockfish() {
    setSfLoading(true);
    setSfError("");
    try {
      const res = await api.analyzePosition(currentFen, depth, 3);
      setSfLive(res);
    } catch (err) {
      setSfError(err.message);
    } finally {
      setSfLoading(false);
    }
  }

  async function runFullGameAnalysis() {
    if (!gameId) return;
    setFullAnalyzing(true);
    setSfError("");
    try {
      await api.analyzeGame(gameId, Math.min(depth, 16));
      const res = await api.getGame(gameId);
      setGameData(res.game);
      setMoves(res.moves || []);
    } catch (err) {
      setSfError(err.message);
    } finally {
      setFullAnalyzing(false);
    }
  }

  // Board arrows: Green for Stockfish recommended move, Blue for top alternative book moves
  const arrows = useMemo(() => {
    const arr = [];
    const bestUci = sfLive?.fen === currentFen ? sfLive.best_move_uci : currentMove?.best_move_uci;
    if (bestUci) {
      const a = uciToArrow(bestUci, "rgba(16, 185, 129, 0.85)");
      if (a) arr.push(a);
    }
    if (bookData?.book_moves) {
      for (const bm of bookData.book_moves.slice(0, 2)) {
        if (bm.uci && bm.uci !== bestUci) {
          const a = uciToArrow(bm.uci, "rgba(56, 189, 248, 0.65)");
          if (a) arr.push(a);
        }
      }
    }
    return arr;
  }, [sfLive, currentFen, currentMove, bookData]);

  const evalCp = sfLive?.fen === currentFen ? sfLive.eval_cp : (currentMove?.eval_cp ?? 0);
  const mateIn = sfLive?.fen === currentFen ? sfLive.mate_in : (currentMove?.mate_in ?? null);

  return (
    <div className="mx-auto grid max-w-[1600px] grid-cols-1 gap-4 p-4 lg:grid-cols-12">
      {/* Left: Board + Controls */}
      <div className="lg:col-span-5 space-y-3">
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-800 bg-slate-900 p-2.5">
          <select
            value={gameId}
            onChange={(e) => setGameId(e.target.value)}
            className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100"
          >
            <option value="">-- Select a stored game --</option>
            {games.map((g) => (
              <option key={g.id} value={g.id}>
                #{g.id} {g.white_name} vs {g.black_name} ({g.result}) — {g.eco || "?"} {g.opening_name || ""}
              </option>
            ))}
          </select>
          <button
            onClick={runFullGameAnalysis}
            disabled={!gameId || fullAnalyzing}
            className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
          >
            {fullAnalyzing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
            {fullAnalyzing ? "Analyzing..." : "Analyze Full Game"}
          </button>
        </div>

        <div className="flex gap-2.5 rounded-xl border border-slate-800 bg-slate-900 p-3">
          <div className="h-[440px]">
            <EvalBar evalCp={evalCp} mateIn={mateIn} orientation={orientation} />
          </div>
          <div className="flex-1 max-w-[440px]">
            <Chessboard
              position={currentFen}
              boardOrientation={orientation}
              customArrows={arrows}
              arePiecesDraggable={false}
              customDarkSquareStyle={{ backgroundColor: "#334155" }}
              customLightSquareStyle={{ backgroundColor: "#cbd5e1" }}
            />
          </div>
        </div>

        <div className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-900 px-3 py-2">
          <div className="flex items-center gap-1">
            <button onClick={() => setPlyIdx(0)} className="rounded p-1.5 hover:bg-slate-800"><ChevronsLeft className="h-4 w-4" /></button>
            <button onClick={() => setPlyIdx((p) => Math.max(0, p - 1))} className="rounded p-1.5 hover:bg-slate-800"><ChevronLeft className="h-4 w-4" /></button>
            <span className="px-2 text-xs text-slate-300">Ply {plyIdx} / {moves.length}</span>
            <button onClick={() => setPlyIdx((p) => Math.min(moves.length, p + 1))} className="rounded p-1.5 hover:bg-slate-800"><ChevronRight className="h-4 w-4" /></button>
            <button onClick={() => setPlyIdx(moves.length)} className="rounded p-1.5 hover:bg-slate-800"><ChevronsRight className="h-4 w-4" /></button>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-[11px] text-emerald-400">● Green = Stockfish</span>
            <span className="text-[11px] text-sky-400">● Blue = Book</span>
            <button
              onClick={() => setOrientation((o) => (o === "white" ? "black" : "white"))}
              className="flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-xs hover:bg-slate-800"
            >
              <RotateCw className="h-3.5 w-3.5" /> Flip
            </button>
          </div>
        </div>

        {gameData && (
          <div className="grid grid-cols-2 gap-2 rounded-xl border border-slate-800 bg-slate-900 p-3 text-xs">
            <div>
              <div className="text-slate-400">White</div>
              <div className="font-semibold text-white">{gameData.white_name} ({gameData.white_elo || "?"})</div>
              {gameData.white_accuracy != null && (
                <div className="text-emerald-400">Acc: {gameData.white_accuracy}% · Blunders: {gameData.blunders_white}</div>
              )}
            </div>
            <div>
              <div className="text-slate-400">Black</div>
              <div className="font-semibold text-white">{gameData.black_name} ({gameData.black_elo || "?"})</div>
              {gameData.black_accuracy != null && (
                <div className="text-emerald-400">Acc: {gameData.black_accuracy}% · Blunders: {gameData.blunders_black}</div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Middle: Stockfish Multi-PV + Book Moves + Move List */}
      <div className="lg:col-span-3 space-y-3">
        {/* Live Stockfish Box */}
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-3 space-y-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-white">
              <Cpu className="h-4 w-4 text-emerald-400" /> Stockfish Engine
            </div>
            <div className="flex items-center gap-1.5">
              <select
                value={depth}
                onChange={(e) => setDepth(Number(e.target.value))}
                className="rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5 text-[11px]"
              >
                {[12, 14, 16, 18, 20].map((d) => <option key={d} value={d}>d={d}</option>)}
              </select>
              <button
                onClick={runLiveStockfish}
                disabled={sfLoading}
                className="rounded-md bg-emerald-600 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
              >
                {sfLoading ? "..." : "Evaluate"}
              </button>
            </div>
          </div>
          {sfError && <div className="text-[11px] text-red-400">{sfError}</div>}
          {sfLive?.fen === currentFen && sfLive.lines?.length > 0 ? (
            <div className="space-y-1.5 text-xs">
              {sfLive.lines.map((ln) => (
                <div key={ln.multipv} className="rounded-lg bg-slate-950 px-2.5 py-1.5 font-mono text-[11px]">
                  <span className="mr-2 font-bold text-emerald-400">
                    {ln.mate_in != null ? `M${ln.mate_in}` : `${ln.eval_cp >= 0 ? "+" : ""}${(ln.eval_cp / 100).toFixed(2)}`}
                  </span>
                  <span className="text-slate-200">{ln.pv_san.join(" ")}</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-[11px] text-slate-500">Click Evaluate for live multi-PV Stockfish lines on this board.</p>
          )}
        </div>

        {/* Hybrid Opening Book Box */}
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-3 space-y-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-white">
              <BookOpen className="h-4 w-4 text-sky-400" /> Opening & Book Moves
            </div>
            <span className="text-[10px] text-slate-400">
              {bookData?.online_used ? "Hybrid (ECO + Lichess)" : "Local ECO"}
            </span>
          </div>
          {bookData?.opening ? (
            <div className="rounded-lg bg-slate-950 p-2 text-xs">
              <div className="font-semibold text-sky-300">
                {bookData.opening.eco} · {bookData.opening.name}
              </div>
              {bookData.opening.ideas && <p className="mt-0.5 text-[11px] text-slate-400">{bookData.opening.ideas}</p>}
            </div>
          ) : (
            <div className="text-[11px] text-slate-500">Out of local opening book.</div>
          )}
          {bookData?.book_moves?.length > 0 && (
            <div className="space-y-1">
              {bookData.book_moves.slice(0, 5).map((bm) => (
                <div key={bm.uci} className="flex items-center justify-between rounded bg-slate-950/70 px-2 py-1 text-[11px]">
                  <span className="font-semibold text-slate-100">{bm.san}</span>
                  {bm.white_pct != null ? (
                    <span className="text-slate-400">
                      {bm.play_pct}% · W:{bm.white_pct}% D:{bm.draw_pct}% B:{bm.black_pct}%
                    </span>
                  ) : (
                    <span className="text-sky-400">{bm.opening_name || bm.source}</span>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Move List */}
        <div className="h-[290px] overflow-y-auto rounded-xl border border-slate-800 bg-slate-900 p-2.5">
          <div className="mb-1.5 text-xs font-semibold text-slate-300">Moves</div>
          <div className="space-y-1">
            {moves.map((m, i) => {
              const active = plyIdx === i + 1;
              const moveNum = Math.floor(i / 2) + 1;
              const isWhite = i % 2 === 0;
              return (
                <button
                  key={m.id}
                  onClick={() => setPlyIdx(i + 1)}
                  className={`flex w-full items-center justify-between rounded px-2 py-1 text-left text-xs ${
                    active ? "bg-emerald-600/30 border border-emerald-500/50 text-white" : "hover:bg-slate-800 text-slate-300"
                  }`}
                >
                  <span className="font-mono">
                    {isWhite ? `${moveNum}.` : `${moveNum}...`} <strong>{m.san}</strong>
                  </span>
                  <div className="flex items-center gap-1.5">
                    {m.time_spent_sec != null && (
                      <span className="text-[10px] text-slate-500">{m.time_spent_sec}s</span>
                    )}
                    {m.classification && (
                      <span className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${CLS_BADGE[m.classification] || "bg-slate-800"}`}>
                        {m.classification}
                      </span>
                    )}
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Right: AI Coach Panel */}
      <div className="lg:col-span-4 h-[680px]">
        <AiChatPanel
          title="AI Position & Move Coach"
          selectedModel={selectedModel}
          onModelMeta={onModelMeta}
          quickPrompts={[
            currentMove ? `Explain why ${currentMove.san} was ${currentMove.classification || "played"} and compare with Stockfish` : "Explain the best plan here",
            "What are the main tactical threats for both sides?",
            "Compare the alternative book moves here",
          ]}
          onAsk={(q, history, model_id) =>
            api.aiExplain({
              fen: currentFen,
              played_move: currentMove?.san || null,
              question: q,
              model_id,
              history,
            })
          }
        />
      </div>
    </div>
  );
}
