import React, { useEffect, useMemo, useRef, useState } from "react";
import { Chess } from "chess.js";
import { Chessboard } from "react-chessboard";
import {
  ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight,
  RotateCw, Play, Cpu, BookOpen, ListOrdered, Loader2, Sparkles, X,
  GitBranch, Undo2, CornerUpLeft,
} from "lucide-react";
import { api } from "../api";
import EvalBar from "../components/EvalBar";

const CLS_BADGE = {
  book: "bg-amber-700/30 text-amber-300 border border-amber-600/40",
  best: "bg-emerald-500/20 text-emerald-300",
  excellent: "bg-teal-500/20 text-teal-300",
  good: "bg-lime-500/20 text-lime-300",
  inaccuracy: "bg-amber-500/20 text-amber-300",
  mistake: "bg-orange-500/20 text-orange-300",
  blunder: "bg-red-500/25 text-red-300",
};

const CLS_MOVE_TEXT = {
  book: "text-amber-300 font-medium",
  best: "text-emerald-400 font-bold",
  excellent: "text-teal-300 font-semibold",
  good: "text-lime-300",
  inaccuracy: "text-amber-300 font-semibold",
  mistake: "text-orange-400 font-bold",
  blunder: "text-red-400 font-extrabold",
};

const BOARD_BADGE_META = {
  best: { symbol: "★", bg: "#10b981", fg: "#ffffff", label: "Best Move" },
  excellent: { symbol: "✓", bg: "#14b8a6", fg: "#ffffff", label: "Excellent" },
  good: { symbol: "✓", bg: "#84cc16", fg: "#0f172a", label: "Good" },
  book: { symbol: "📖", bg: "#b45309", fg: "#ffffff", label: "Book Move" },
  inaccuracy: { symbol: "?!", bg: "#eab308", fg: "#0f172a", label: "Inaccuracy" },
  mistake: { symbol: "?", bg: "#f97316", fg: "#ffffff", label: "Mistake" },
  blunder: { symbol: "??", bg: "#ef4444", fg: "#ffffff", label: "Blunder" },
};

const ENGINE_ARROW_COLORS = [
  "rgba(16, 185, 129, 0.90)", // #1 Best move (Emerald)
  "rgba(45, 212, 191, 0.72)", // #2 Second best (Teal)
  "rgba(251, 191, 36, 0.58)", // #3 Third best (Amber)
];

function uciToArrow(uci, color) {
  if (!uci || uci.length < 4) return null;
  return [uci.slice(0, 2), uci.slice(2, 4), color];
}

function squareToPercentCoords(square, orientation) {
  if (!square || square.length < 2) return null;
  const fileIdx = square.charCodeAt(0) - 97; // a=0..h=7
  const rankIdx = parseInt(square[1], 10) - 1; // 1=0..8=7
  if (fileIdx < 0 || fileIdx > 7 || rankIdx < 0 || rankIdx > 7) return null;
  const col = orientation === "white" ? fileIdx : 7 - fileIdx;
  const row = orientation === "white" ? 7 - rankIdx : rankIdx;
  return { leftPct: (col + 1) * 12.5, topPct: row * 12.5 };
}

function buildMovesFromSanString(movesStr) {
  const chess = new Chess();
  const out = [];
  const tokens = (movesStr || "").split(/\s+/).filter(Boolean);
  for (let i = 0; i < tokens.length; i++) {
    const fen_before = chess.fen();
    try {
      const mv = chess.move(tokens[i]);
      if (!mv) break;
      out.push({
        id: `study-${i + 1}`,
        ply: i + 1,
        san: mv.san,
        uci: mv.from + mv.to + (mv.promotion || ""),
        fen_before,
        fen_after: chess.fen(),
        classification: "book",
      });
    } catch {
      break;
    }
  }
  return out;
}

export default function AnalyzePage({
  navTarget,
  onClearStudyLine,
  onRegisterCoach,
  onOpenCoach,
}) {
  const [games, setGames] = useState([]);
  const [gameId, setGameId] = useState("");
  const [studyLine, setStudyLine] = useState(null);
  const [gameData, setGameData] = useState(null);
  const [moves, setMoves] = useState([]);
  const [plyIdx, setPlyIdx] = useState(0);
  const [orientation, setOrientation] = useState("white");
  const [rightTab, setRightTab] = useState("moves");

  // Interactive "What-If" Variation state
  const [variationMoves, setVariationMoves] = useState([]);
  const [selectedSquare, setSelectedSquare] = useState(null);

  // Always-on Stockfish eval + Board badges toggle
  const [autoEval, setAutoEval] = useState(true);
  const [showBookArrows, setShowBookArrows] = useState(true);
  const [showBadges, setShowBadges] = useState(true);
  const [depth, setDepth] = useState(15);
  const [sfLive, setSfLive] = useState(null);
  const [sfLoading, setSfLoading] = useState(false);
  const [sfError, setSfError] = useState("");
  const [fullAnalyzing, setFullAnalyzing] = useState(false);
  const [bookData, setBookData] = useState(null);

  const reqIdRef = useRef(0);
  const inVariation = variationMoves.length > 0;

  useEffect(() => {
    api.listGames({ limit: 100 }).then((res) => {
      const list = res.items || [];
      setGames(list);
      if (!navTarget && list.length > 0 && !gameId && !studyLine) {
        setGameId(String(list[0].id));
      }
    }).catch(() => {});
  }, []);

  useEffect(() => {
    if (!navTarget) return;
    setVariationMoves([]);
    setSelectedSquare(null);
    if (navTarget.type === "study") {
      setStudyLine(navTarget);
      setGameId("");
      setGameData(null);
      const parsed = buildMovesFromSanString(navTarget.moves);
      setMoves(parsed);
      setPlyIdx(parsed.length > 0 ? Math.min(2, parsed.length) : 0);
      setOrientation(navTarget.forSide === "black" ? "black" : "white");
      setRightTab("moves");
    } else if (navTarget.type === "game" && navTarget.gameId) {
      const targetId = String(navTarget.gameId);
      setStudyLine(null);
      if (navTarget.color === "black" || navTarget.color === "white") {
        setOrientation(navTarget.color);
      }
      if (targetId === String(gameId) && navTarget.ply != null) {
        setPlyIdx(Math.min(moves.length, Math.max(0, navTarget.ply)));
      } else {
        setGameId(targetId);
      }
    }
  }, [navTarget]);

  useEffect(() => {
    if (!gameId || studyLine) return;
    setVariationMoves([]);
    setSelectedSquare(null);
    api.getGame(gameId).then((res) => {
      setGameData(res.game);
      const mvList = res.moves || [];
      setMoves(mvList);
      if (navTarget?.type === "game" && String(navTarget.gameId) === String(gameId) && navTarget.ply != null) {
        setPlyIdx(Math.min(mvList.length, Math.max(0, navTarget.ply)));
      } else {
        setPlyIdx(0);
      }
    }).catch(() => {});
  }, [gameId, studyLine]);

  const gameFen = useMemo(() => {
    if (plyIdx === 0 || !moves[plyIdx - 1]) return new Chess().fen();
    return moves[plyIdx - 1].fen_after;
  }, [moves, plyIdx]);

  const currentFen = inVariation
    ? variationMoves[variationMoves.length - 1].fen_after
    : gameFen;

  const currentMove = inVariation
    ? variationMoves[variationMoves.length - 1]
    : (plyIdx > 0 ? moves[plyIdx - 1] : null);

  function jumpToGamePly(nextPly) {
    setVariationMoves([]);
    setSelectedSquare(null);
    setPlyIdx(Math.min(moves.length, Math.max(0, nextPly)));
  }

  function tryBoardMove(fromSq, toSq) {
    const chess = new Chess(currentFen);
    let mv = null;
    try {
      mv = chess.move({ from: fromSq, to: toSq, promotion: "q" });
    } catch {
      return false;
    }
    if (!mv) return false;
    const uci = mv.from + mv.to + (mv.promotion || "");

    // If not in a variation and the move matches the actual next game move, step forward cleanly
    if (!inVariation && moves[plyIdx] && moves[plyIdx].uci === uci) {
      setSelectedSquare(null);
      setPlyIdx(plyIdx + 1);
      return true;
    }

    // Enter or continue What-If Variation mode
    setSelectedSquare(null);
    setVariationMoves((prev) => [
      ...prev,
      {
        san: mv.san,
        uci,
        fen_before: currentFen,
        fen_after: chess.fen(),
        classification: "",
      },
    ]);
    return true;
  }

  function onPieceDrop(sourceSquare, targetSquare) {
    return tryBoardMove(sourceSquare, targetSquare);
  }

  function onSquareClick(square) {
    if (selectedSquare) {
      if (selectedSquare === square) {
        setSelectedSquare(null);
        return;
      }
      if (tryBoardMove(selectedSquare, square)) return;
    }
    // Check if clicked square has a piece of the side to move
    const chess = new Chess(currentFen);
    const piece = chess.get(square);
    if (piece && piece.color === chess.turn()) {
      setSelectedSquare(square);
    } else {
      setSelectedSquare(null);
    }
  }

  // Keyboard navigation (handles variation undo + main game stepping)
  useEffect(() => {
    const onKey = (e) => {
      if (["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName)) return;
      if (e.key === "ArrowLeft") {
        if (variationMoves.length > 0) {
          setVariationMoves((prev) => prev.slice(0, -1));
        } else {
          setPlyIdx((p) => Math.max(0, p - 1));
        }
      }
      if (e.key === "ArrowRight" && variationMoves.length === 0) {
        setPlyIdx((p) => Math.min(moves.length, p + 1));
      }
      if (e.key === "Home") jumpToGamePly(0);
      if (e.key === "End") jumpToGamePly(moves.length);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [moves.length, variationMoves.length]);

  useEffect(() => {
    let cancelled = false;
    api.exploreOpening(currentFen, "lichess").then((d) => {
      if (!cancelled) setBookData(d);
    }).catch(() => {});
    return () => { cancelled = true; };
  }, [currentFen]);

  // Always-on Stockfish evaluation on every move (debounced + AbortController)
  useEffect(() => {
    if (!autoEval) return;
    const myId = ++reqIdRef.current;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setSfLoading(true);
      setSfError("");
      try {
        const res = await api.analyzePosition(currentFen, depth, 3, controller.signal);
        if (reqIdRef.current === myId) setSfLive(res);
      } catch (err) {
        if (err.name !== "AbortError" && reqIdRef.current === myId) {
          setSfError(err.message);
        }
      } finally {
        if (reqIdRef.current === myId) setSfLoading(false);
      }
    }, 180);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [currentFen, depth, autoEval]);

  useEffect(() => {
    if (!onRegisterCoach) return;
    const varSuffix = inVariation ? ` · What-If (${variationMoves.map((m) => m.san).join(" ")})` : "";
    const label = (studyLine
      ? `Study Line: ${studyLine.eco || ""} ${studyLine.title}`
      : gameData
        ? `${gameData.white_name} vs ${gameData.black_name} (Ply ${plyIdx})`
        : `Position (Ply ${plyIdx})`) + varSuffix;
    onRegisterCoach({
      title: "AI Position & Move Coach",
      subtitle: label,
      quickPrompts: [
        inVariation
          ? `Evaluate my What-If move ${currentMove?.san} compared to Stockfish's best line`
          : currentMove
            ? `Explain ${currentMove.san} here vs Stockfish's top 3 moves`
            : "Explain the key plans and best candidate moves here",
        "What are the main tactical threats for both sides?",
        "Compare the book continuations and long-term pawn structure",
      ],
      onAsk: (q, history, model_id) =>
        api.aiExplain({
          fen: currentFen,
          played_move: currentMove?.san || null,
          question: q,
          model_id,
          history,
        }),
    });
  }, [currentFen, currentMove, gameData, studyLine, plyIdx, inVariation, variationMoves]);

  async function runFullGameAnalysis() {
    if (!gameId) return;
    setFullAnalyzing(true);
    setSfError("");
    try {
      await api.analyzeGame(gameId, Math.max(depth, 16));
      const res = await api.getGame(gameId);
      setGameData(res.game);
      setMoves(res.moves || []);
    } catch (err) {
      setSfError(err.message);
    } finally {
      setFullAnalyzing(false);
    }
  }

  // Top 3 Stockfish arrows + optional book arrow
  const arrows = useMemo(() => {
    const arr = [];
    const seen = new Set();
    if (sfLive?.fen === currentFen && sfLive.lines?.length > 0) {
      sfLive.lines.slice(0, 3).forEach((ln, idx) => {
        if (ln.best_move_uci && !seen.has(ln.best_move_uci)) {
          seen.add(ln.best_move_uci);
          const a = uciToArrow(ln.best_move_uci, ENGINE_ARROW_COLORS[idx] || ENGINE_ARROW_COLORS[2]);
          if (a) arr.push(a);
        }
      });
    } else if (!inVariation && currentMove?.best_move_uci) {
      seen.add(currentMove.best_move_uci);
      const a = uciToArrow(currentMove.best_move_uci, ENGINE_ARROW_COLORS[0]);
      if (a) arr.push(a);
    }

    if (showBookArrows && bookData?.book_moves?.length > 0) {
      const topBook = bookData.book_moves[0];
      if (topBook?.uci && !seen.has(topBook.uci)) {
        const a = uciToArrow(topBook.uci, "rgba(56, 189, 248, 0.55)");
        if (a) arr.push(a);
      }
    }
    return arr;
  }, [sfLive, currentFen, currentMove, bookData, showBookArrows, inVariation]);

  // Square highlights: last move (from/to) + click-to-move legal targets
  const customSquareStyles = useMemo(() => {
    const styles = {};
    if (currentMove?.uci && currentMove.uci.length >= 4) {
      const fromSq = currentMove.uci.slice(0, 2);
      const toSq = currentMove.uci.slice(2, 4);
      const meta = !inVariation ? BOARD_BADGE_META[currentMove.classification] : null;
      const hiColor = meta && ["blunder", "mistake", "inaccuracy"].includes(currentMove.classification)
        ? `${meta.bg}40`
        : "rgba(250, 204, 21, 0.28)";
      styles[fromSq] = { backgroundColor: hiColor };
      styles[toSq] = { backgroundColor: hiColor };
    }
    if (selectedSquare) {
      styles[selectedSquare] = { backgroundColor: "rgba(16, 185, 129, 0.45)" };
      try {
        const chess = new Chess(currentFen);
        const legals = chess.moves({ square: selectedSquare, verbose: true });
        for (const m of legals) {
          styles[m.to] = {
            ...styles[m.to],
            background: "radial-gradient(circle, rgba(16,185,129,0.55) 22%, transparent 25%)",
          };
        }
      } catch {}
    }
    return styles;
  }, [currentMove, selectedSquare, currentFen, inVariation]);

  // Animated Chess.com-style badge anchored to destination square
  const boardBadge = useMemo(() => {
    if (!showBadges || inVariation || !currentMove?.classification || !currentMove?.uci) return null;
    const meta = BOARD_BADGE_META[currentMove.classification];
    if (!meta) return null;
    const toSq = currentMove.uci.slice(2, 4);
    const coords = squareToPercentCoords(toSq, orientation);
    if (!coords) return null;
    return { ...meta, ...coords, key: `${currentMove.id || plyIdx}-${currentMove.classification}-${orientation}` };
  }, [showBadges, inVariation, currentMove, orientation, plyIdx]);

  const evalCp = sfLive?.fen === currentFen ? sfLive.eval_cp : (!inVariation ? (currentMove?.eval_cp ?? 0) : 0);
  const mateIn = sfLive?.fen === currentFen ? sfLive.mate_in : (!inVariation ? (currentMove?.mate_in ?? null) : null);

  return (
    <div className="mx-auto max-w-[1520px] space-y-4 p-4">
      {/* Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900 px-4 py-2.5">
        {studyLine ? (
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="rounded-full bg-sky-500/20 px-2.5 py-0.5 text-[11px] font-bold uppercase text-sky-300">
              Study Line · For {studyLine.forSide || "Both"}
            </span>
            <span className="text-sm font-semibold text-white">
              {studyLine.eco} {studyLine.title}
            </span>
            <button
              onClick={() => {
                setStudyLine(null);
                setVariationMoves([]);
                if (onClearStudyLine) onClearStudyLine();
                if (games.length > 0) setGameId(String(games[0].id));
              }}
              className="flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2 py-1 text-xs text-slate-300 hover:bg-slate-700"
            >
              <X className="h-3.5 w-3.5" /> Back to Stored Games
            </button>
          </div>
        ) : (
          <div className="flex flex-1 flex-wrap items-center gap-2.5">
            <select
              value={gameId}
              onChange={(e) => setGameId(e.target.value)}
              className="flex-1 min-w-[260px] max-w-2xl rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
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
              {fullAnalyzing ? "Analyzing..." : "Deep Analyze Full Game"}
            </button>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-3 text-xs">
          <label className="flex items-center gap-1.5 cursor-pointer text-slate-200">
            <input type="checkbox" checked={autoEval} onChange={(e) => setAutoEval(e.target.checked)} className="accent-emerald-500" />
            <span>Live Stockfish</span>
          </label>
          <select
            value={depth}
            onChange={(e) => setDepth(Number(e.target.value))}
            className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs"
          >
            {[12, 14, 15, 16, 18, 20].map((d) => <option key={d} value={d}>Depth {d}</option>)}
          </select>
          <button
            onClick={onOpenCoach}
            className="flex items-center gap-1.5 rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-amber-400"
          >
            <Sparkles className="h-3.5 w-3.5" /> Explain Move / Position
          </button>
        </div>
      </div>

      {/* What-If Variation Banner */}
      {inVariation && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-500/40 bg-amber-950/35 px-4 py-2 text-xs text-amber-200">
          <div className="flex items-center gap-2 min-w-0">
            <GitBranch className="h-4 w-4 shrink-0 text-amber-400" />
            <span className="font-semibold text-amber-300">What-If Variation (from Ply {plyIdx}):</span>
            <span className="truncate font-mono text-amber-100">
              {variationMoves.map((m) => m.san).join(" ")}
            </span>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={() => setVariationMoves((prev) => prev.slice(0, -1))}
              className="flex items-center gap-1 rounded-md border border-amber-500/40 bg-slate-900 px-2.5 py-1 text-xs text-amber-200 hover:bg-slate-800"
            >
              <Undo2 className="h-3.5 w-3.5" /> Undo Move
            </button>
            <button
              onClick={() => { setVariationMoves([]); setSelectedSquare(null); }}
              className="flex items-center gap-1 rounded-md bg-amber-500 px-2.5 py-1 text-xs font-semibold text-slate-950 hover:bg-amber-400"
            >
              <CornerUpLeft className="h-3.5 w-3.5" /> Return to Game
            </button>
          </div>
        </div>
      )}

      {/* Main 2-Column Workspace */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12 items-start">
        {/* Left: Interactive Board + Eval Bar + Animated Badge Overlay */}
        <div className="lg:col-span-6 space-y-3">
          <div className="flex gap-3 rounded-2xl border border-slate-800 bg-slate-900 p-4">
            <div className="h-[520px]">
              <EvalBar evalCp={evalCp} mateIn={mateIn} orientation={orientation} />
            </div>
            <div className="relative flex-1 max-w-[520px]">
              <Chessboard
                position={currentFen}
                boardOrientation={orientation}
                customArrows={arrows}
                customSquareStyles={customSquareStyles}
                arePiecesDraggable={true}
                onPieceDrop={onPieceDrop}
                onSquareClick={onSquareClick}
                customDarkSquareStyle={{ backgroundColor: "#334155" }}
                customLightSquareStyle={{ backgroundColor: "#cbd5e1" }}
              />
              {boardBadge && (
                <div
                  key={boardBadge.key}
                  title={boardBadge.label}
                  className="pointer-events-none absolute z-20 flex h-7 w-7 -translate-x-1/2 -translate-y-1/3 items-center justify-center rounded-full border-2 border-slate-950 text-xs font-extrabold shadow-lg animate-badge-pop"
                  style={{
                    left: `${boardBadge.leftPct}%`,
                    top: `${boardBadge.topPct}%`,
                    backgroundColor: boardBadge.bg,
                    color: boardBadge.fg,
                  }}
                >
                  {boardBadge.symbol}
                </div>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-900 px-4 py-2.5">
            <div className="flex items-center gap-1">
              <button onClick={() => jumpToGamePly(0)} className="rounded-lg p-1.5 hover:bg-slate-800" title="Start"><ChevronsLeft className="h-4 w-4" /></button>
              <button
                onClick={() => (inVariation ? setVariationMoves((p) => p.slice(0, -1)) : jumpToGamePly(plyIdx - 1))}
                className="rounded-lg p-1.5 hover:bg-slate-800"
                title="Prev (Left Arrow)"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <span className="px-3 text-xs font-medium text-slate-200">
                {inVariation ? `Var +${variationMoves.length}` : `Ply ${plyIdx} / ${moves.length}`}
              </span>
              <button
                onClick={() => jumpToGamePly(plyIdx + 1)}
                disabled={inVariation}
                className="rounded-lg p-1.5 hover:bg-slate-800 disabled:opacity-40"
                title="Next (Right Arrow)"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
              <button onClick={() => jumpToGamePly(moves.length)} className="rounded-lg p-1.5 hover:bg-slate-800" title="End"><ChevronsRight className="h-4 w-4" /></button>
            </div>

            <div className="flex flex-wrap items-center gap-3 text-[11px]">
              <span className="text-emerald-400 font-medium">● #1</span>
              <span className="text-teal-300">● #2</span>
              <span className="text-amber-300">● #3</span>
              <label className="flex items-center gap-1 cursor-pointer text-sky-300">
                <input type="checkbox" checked={showBookArrows} onChange={(e) => setShowBookArrows(e.target.checked)} />
                Book
              </label>
              <label className="flex items-center gap-1 cursor-pointer text-slate-200">
                <input type="checkbox" checked={showBadges} onChange={(e) => setShowBadges(e.target.checked)} />
                Badges
              </label>
              <button
                onClick={() => setOrientation((o) => (o === "white" ? "black" : "white"))}
                className="flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-800"
              >
                <RotateCw className="h-3.5 w-3.5" /> Flip
              </button>
            </div>
          </div>

          <div className="text-[11px] text-slate-400 px-1">
            Tip: Drag or click any piece on the board to try a <strong>What-If</strong> move and see live Stockfish analysis.
          </div>

          {gameData && (
            <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-800 bg-slate-900 p-3.5 text-xs">
              <div>
                <div className="text-[11px] text-slate-400">White</div>
                <div className="font-semibold text-white text-sm">{gameData.white_name} ({gameData.white_elo || "?"})</div>
                {gameData.white_accuracy != null && (
                  <div className="mt-0.5 text-emerald-400">
                    Accuracy: {gameData.white_accuracy}% · Blunders: {gameData.blunders_white}
                  </div>
                )}
              </div>
              <div>
                <div className="text-[11px] text-slate-400">Black</div>
                <div className="font-semibold text-white text-sm">{gameData.black_name} ({gameData.black_elo || "?"})</div>
                {gameData.black_accuracy != null && (
                  <div className="mt-0.5 text-emerald-400">
                    Accuracy: {gameData.black_accuracy}% · Blunders: {gameData.blunders_black}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Right: Stockfish Top-3 + Color-Coded Move List / Opening Book */}
        <div className="lg:col-span-6 space-y-3">
          <div className="rounded-xl border border-slate-800 bg-slate-900 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs font-semibold text-white">
                <Cpu className="h-4 w-4 text-emerald-400" />
                Stockfish 19 Top Lines {sfLoading && <Loader2 className="h-3.5 w-3.5 animate-spin text-emerald-400" />}
              </div>
              {bookData?.opening && (
                <span className="rounded-full bg-sky-500/15 px-2.5 py-0.5 text-[11px] font-medium text-sky-300">
                  {bookData.opening.eco} · {bookData.opening.name}
                </span>
              )}
            </div>
            {sfError && <div className="text-xs text-red-400">{sfError}</div>}
            {sfLive?.fen === currentFen && sfLive.lines?.length > 0 ? (
              <div className="space-y-1.5">
                {sfLive.lines.map((ln, idx) => (
                  <div key={ln.multipv} className="flex items-center gap-2.5 rounded-lg bg-slate-950 px-3 py-2 font-mono text-xs">
                    <span className={`w-14 shrink-0 font-bold ${idx === 0 ? "text-emerald-400" : idx === 1 ? "text-teal-300" : "text-amber-300"}`}>
                      {ln.mate_in != null ? `M${ln.mate_in}` : `${ln.eval_cp >= 0 ? "+" : ""}${(ln.eval_cp / 100).toFixed(2)}`}
                    </span>
                    <span className="text-slate-200 truncate">{ln.pv_san.join(" ")}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-xs text-slate-500">
                {autoEval ? "Evaluating position..." : "Live Stockfish paused. Toggle Live Stockfish above."}
              </div>
            )}
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900 overflow-hidden">
            <div className="flex border-b border-slate-800 bg-slate-950/60">
              <button
                onClick={() => setRightTab("moves")}
                className={`flex flex-1 items-center justify-center gap-2 py-2.5 text-xs font-semibold transition ${
                  rightTab === "moves"
                    ? "border-b-2 border-emerald-500 text-white bg-slate-900"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                <ListOrdered className="h-4 w-4" /> Move List ({moves.length} plies)
              </button>
              <button
                onClick={() => setRightTab("book")}
                className={`flex flex-1 items-center justify-center gap-2 py-2.5 text-xs font-semibold transition ${
                  rightTab === "book"
                    ? "border-b-2 border-sky-500 text-white bg-slate-900"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                <BookOpen className="h-4 w-4" /> Opening Book ({bookData?.book_moves?.length || 0})
              </button>
            </div>

            {rightTab === "moves" && (
              <div className="max-h-[450px] overflow-y-auto p-3 space-y-1">
                {moves.length === 0 && (
                  <p className="p-4 text-xs text-slate-500">Select a game or click an opening from Insights to load moves.</p>
                )}
                {moves.map((m, i) => {
                  const active = !inVariation && plyIdx === i + 1;
                  const moveNum = Math.floor(i / 2) + 1;
                  const isWhite = i % 2 === 0;
                  const sanColor = CLS_MOVE_TEXT[m.classification] || "text-white font-semibold";
                  const symbol = BOARD_BADGE_META[m.classification]?.symbol;
                  return (
                    <button
                      key={m.id}
                      onClick={() => jumpToGamePly(i + 1)}
                      className={`flex w-full items-center justify-between rounded-lg px-3 py-1.5 text-left text-xs transition ${
                        active
                          ? "bg-emerald-600/30 border border-emerald-500/60 text-white"
                          : "hover:bg-slate-800 text-slate-300"
                      }`}
                    >
                      <div className="flex items-center gap-3 font-mono">
                        <span className="w-10 text-slate-500">{isWhite ? `${moveNum}.` : `${moveNum}...`}</span>
                        <span className={`text-sm ${sanColor}`}>
                          {m.san}{symbol && ["blunder", "mistake", "inaccuracy"].includes(m.classification) ? symbol : ""}
                        </span>
                        {m.best_move_san && ["blunder", "mistake"].includes(m.classification) && (
                          <span className="text-[11px] text-emerald-400">best: {m.best_move_san}</span>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        {m.time_spent_sec != null && (
                          <span className="text-[11px] text-slate-500">{m.time_spent_sec}s</span>
                        )}
                        {m.classification && (
                          <span className={`rounded px-2 py-0.5 text-[10px] font-semibold ${CLS_BADGE[m.classification] || "bg-slate-800"}`}>
                            {m.classification}
                          </span>
                        )}
                      </div>
                    </button>
                  );
                })}
              </div>
            )}

            {rightTab === "book" && (
              <div className="max-h-[450px] overflow-y-auto p-4 space-y-3">
                {bookData?.opening && (
                  <div className="rounded-lg border border-sky-500/30 bg-sky-950/30 p-3 text-xs">
                    <div className="font-bold text-sky-300">{bookData.opening.eco} · {bookData.opening.name}</div>
                    {bookData.opening.ideas && <p className="mt-1 text-slate-300">{bookData.opening.ideas}</p>}
                  </div>
                )}
                {bookData?.online_error && (
                  <div className="rounded-lg border border-amber-500/30 bg-amber-950/30 p-2.5 text-xs text-amber-200">
                    {bookData.online_error}
                  </div>
                )}
                {bookData?.book_moves?.length > 0 ? (
                  <div className="space-y-1.5">
                    {bookData.book_moves.map((bm) => (
                      <div key={bm.uci} className="rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-white">{bm.san}</span>
                          <span className="text-slate-400">
                            {bm.play_pct != null ? `${bm.play_pct}% · W:${bm.white_pct}% D:${bm.draw_pct}% B:${bm.black_pct}%` : bm.opening_name || bm.source}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">Out of opening book.</p>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
