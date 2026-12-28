import React from "react";

export default function EvalBar({ evalCp = 0, mateIn = null, orientation = "white" }) {
  let whitePct = 50;
  let label = "0.0";

  if (mateIn !== null && mateIn !== undefined) {
    if (mateIn === 0) {
      whitePct = (evalCp || 0) > 0 ? 98 : 2;
      label = "#";
    } else {
      whitePct = mateIn > 0 ? 98 : 2;
      label = `M${Math.abs(mateIn)}`;
    }
  } else if (evalCp !== null && evalCp !== undefined) {
    const clamped = Math.max(-1000, Math.min(1000, evalCp));
    whitePct = 50 + (clamped / 1000) * 46;
    label = `${evalCp >= 0 ? "+" : ""}${(evalCp / 100).toFixed(1)}`;
  }

  const topPct = orientation === "white" ? 100 - whitePct : whitePct;
  const topIsBlack = orientation === "white";

  return (
    <div className="relative flex h-full w-7 flex-col overflow-hidden rounded-md border border-slate-700 bg-slate-900 select-none">
      <div
        className={`w-full transition-all duration-300 ${topIsBlack ? "bg-slate-800" : "bg-slate-100"}`}
        style={{ height: `${topPct}%` }}
      />
      <div className={`flex-1 w-full ${topIsBlack ? "bg-slate-100" : "bg-slate-800"}`} />
      <span
        className={`absolute left-1/2 -translate-x-1/2 text-[10px] font-bold ${
          whitePct >= 50 ? "bottom-1 text-slate-900" : "top-1 text-slate-100"
        }`}
      >
        {label}
      </span>
    </div>
  );
}
