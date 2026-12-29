import React, { useEffect, useMemo, useState } from "react";
import { Chess } from "chess.js";
import { Chessboard } from "react-chessboard";
import { CheckCircle2, XCircle, Lightbulb, Eye, ArrowRight, RotateCcw, ArrowUpRight, Target } from "lucide-react";

export default function BlunderDrillTab({ puzzles = [], onOpenGameAtPly }) {
  const [idx, setIdx] = useState(0);
  const [fen, setFen] = useState("");
  const [status, setStatus] = useState("idle"); // idle | wrong | same_blunder | solved | revealed
  const [hintShown, setHintShown] = useState(false);
  const [selectedSq, setSelectedSq] = useState(null);
  const [solvedSet, setSolvedSet] = useState({});

  const puzzle = puzzles[idx] || null;

  useEffect(() => {
    setIdx(0);
    setSolvedSet({});
  }, [puzzles.length]);

  useEffect(() => {
    if (!puzzle) return;
    setFen(puzzle.fen_before);
    setStatus("idle");
    setHintShown(false);
    setSelectedSq(null);
  }, [idx, puzzle?.fen_before]);

  function tryMove(fromSq, toSq) {
    if (!puzzle || status === "solved" || status === "revealed") return false;
    const chess = new Chess(puzzle.fen_before);
    let mv = null;
    try {
      mv = chess.move({ from: fromSq, to: toSq, promotion: "q" });
    } catch {
      return false;
    }
    if (!mv) return false;
    const uci = mv.from + mv.to + (mv.promotion || "");
    setSelectedSq(null);

    if (uci === puzzle.best_move_uci || mv.san === puzzle.best_move_san) {
      setFen(chess.fen());
      setStatus("solved");
      setSolvedSet((prev) => ({ ...prev, [puzzle.fen_before]: true }));
      return true;
    }
    if (uci === puzzle.played_uci || mv.san === puzzle.played_san) {
      setStatus("same_blunder");
      return false;
    }
    setStatus("wrong");
    return false;
  }

  function onSquareClick(sq) {
    if (!puzzle || status === "solved" || status === "revealed") return;
    if (selectedSq) {
      if (selectedSq === sq) { setSelectedSq(null); return; }
      if (tryMove(selectedSq, sq)) return;
    }
    const chess = new Chess(puzzle.fen_before);
    const p = chess.get(sq);
    if (p && p.color === chess.turn()) setSelectedSq(sq);
    else setSelectedSq(null);
  }

  function revealSolution() {
    if (!puzzle) return;
    const chess = new Chess(puzzle.fen_before);
    try {
      chess.move({
        from: puzzle.best_move_uci.slice(0, 2),
        to: puzzle.best_move_uci.slice(2, 4),
        promotion: puzzle.best_move_uci[4] || "q",
      });
      setFen(chess.fen());
    } catch {}
    setStatus("revealed");
  }

  const arrows = useMemo(() => {
    if (!puzzle) return [];
    const arr = [];
    if (status === "solved" || status === "revealed") {
      arr.push([puzzle.best_move_uci.slice(0, 2), puzzle.best_move_uci.slice(2, 4), "rgba(16, 185, 129, 0.9)"]);
    } else if (hintShown) {
      arr.push([puzzle.best_move_uci.slice(0, 2), puzzle.best_move_uci.slice(0, 2), "rgba(251, 191, 36, 0.85)"]);
    }
    return arr;
  }, [puzzle, status, hintShown]);

  const squareStyles = useMemo(() => {
    const styles = {};
    if (puzzle && hintShown && status !== "solved" && status !== "revealed") {
      styles[puzzle.best_move_uci.slice(0, 2)] = { backgroundColor: "rgba(251, 191, 36, 0.55)" };
    }
    if (selectedSq) {
      styles[selectedSq] = { backgroundColor: "rgba(16, 185, 129, 0.5)" };
    }
    return styles;
  }, [puzzle, hintShown, status, selectedSq]);

  if (!puzzles.length) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-slate-900 p-8 text-center text-sm text-slate-400">
        No severe blunder puzzles (&ge; 2.5 eval drop) available for this filter yet. Run Stockfish analysis on more games to unlock personalized blunder drills.
      </div>
    );
  }

  const solvedCount = Object.keys(solvedSet).length;

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12 items-start">
      <div className="lg:col-span-6 rounded-2xl border border-slate-800 bg-slate-900 p-4">
        <div className="mx-auto max-w-[500px]">
          <Chessboard
            position={fen || puzzle.fen_before}
            boardOrientation={puzzle.color}
            onPieceDrop={(s, t) => tryMove(s, t)}
            onSquareClick={onSquareClick}
            customArrows={arrows}
            customSquareStyles={squareStyles}
            customDarkSquareStyle={{ backgroundColor: "#334155" }}
            customLightSquareStyle={{ backgroundColor: "#cbd5e1" }}
          />
        </div>
      </div>

      <div className="lg:col-span-6 space-y-4">
        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-bold text-white">
              <Target className="h-5 w-5 text-emerald-400" />
              Fix Your Blunder ({idx + 1} / {puzzles.length})
            </div>
            <span className="rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-300">
              Solved: {solvedCount} / {puzzles.length}
            </span>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-950 p-4 text-xs space-y-1.5">
            <div className="text-slate-400">
              Game vs <strong className="text-white">{puzzle.opponent}</strong> · {puzzle.date} · {puzzle.opening}
            </div>
            <div className="text-sm text-slate-200">
              Playing as <strong className="capitalize text-white">{puzzle.color}</strong> on Move <strong>{puzzle.move_num}</strong>, you blundered{" "}
              <strong className="text-red-400">{puzzle.played_san}??</strong> (−{(puzzle.cp_loss / 100).toFixed(1)} eval).
            </div>
            <div className="text-emerald-300 font-medium">Find Stockfish's best move on the board!</div>
          </div>

          {status === "solved" && (
            <div className="flex items-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-950/40 p-3.5 text-sm font-semibold text-emerald-300">
              <CheckCircle2 className="h-5 w-5 shrink-0" />
              Spot on! {puzzle.best_move_san} was the best move.
            </div>
          )}
          {status === "same_blunder" && (
            <div className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-red-950/40 p-3.5 text-xs text-red-300">
              <XCircle className="h-4 w-4 shrink-0" />
              That's the exact blunder ({puzzle.played_san}??) you played in the game! Try another move.
            </div>
          )}
          {status === "wrong" && (
            <div className="flex items-center gap-2 rounded-xl border border-amber-500/40 bg-amber-950/40 p-3.5 text-xs text-amber-200">
              <XCircle className="h-4 w-4 shrink-0" />
              Not Stockfish's top move. Look closer at tactics/king safety, or use Hint.
            </div>
          )}
          {status === "revealed" && (
            <div className="rounded-xl border border-sky-500/40 bg-sky-950/40 p-3.5 text-xs text-sky-200">
              Solution: <strong className="text-emerald-300 text-sm">{puzzle.best_move_san}</strong> (instead of {puzzle.played_san}??).
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2 pt-1">
            <button
              onClick={() => setHintShown(true)}
              disabled={status === "solved" || status === "revealed"}
              className="flex items-center gap-1.5 rounded-lg border border-amber-500/40 bg-amber-950/30 px-3 py-2 text-xs font-medium text-amber-200 hover:bg-amber-900/40 disabled:opacity-40"
            >
              <Lightbulb className="h-3.5 w-3.5" /> Hint (Highlight Piece)
            </button>
            <button
              onClick={revealSolution}
              disabled={status === "solved" || status === "revealed"}
              className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs text-slate-200 hover:bg-slate-700 disabled:opacity-40"
            >
              <Eye className="h-3.5 w-3.5" /> Reveal
            </button>
            <button
              onClick={() => { setFen(puzzle.fen_before); setStatus("idle"); setHintShown(false); }}
              className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs text-slate-200 hover:bg-slate-700"
            >
              <RotateCcw className="h-3.5 w-3.5" /> Retry
            </button>
            <button
              onClick={() => onOpenGameAtPly(puzzle.game_id, puzzle.ply, puzzle.color)}
              className="flex items-center gap-1.5 rounded-lg border border-sky-500/40 bg-sky-950/30 px-3 py-2 text-xs text-sky-300 hover:bg-sky-900/40"
            >
              <ArrowUpRight className="h-3.5 w-3.5" /> Open Full Game
            </button>
          </div>

          <div className="flex items-center justify-between border-t border-slate-800 pt-3">
            <button
              onClick={() => setIdx((i) => Math.max(0, i - 1))}
              disabled={idx === 0}
              className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-800 disabled:opacity-40"
            >
              Previous Puzzle
            </button>
            <button
              onClick={() => setIdx((i) => (i + 1) % puzzles.length)}
              className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
            >
              Next Puzzle <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
