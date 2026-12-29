import React, { useEffect, useMemo, useState } from "react";
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid,
} from "recharts";
import { TrendingUp, Eye, EyeOff } from "lucide-react";

function applyRollingAvg(points, windowSize) {
  if (!windowSize || windowSize <= 1) return points.map((p) => p.elo);
  return points.map((_, idx) => {
    const start = Math.max(0, idx - windowSize + 1);
    let sum = 0;
    for (let j = start; j <= idx; j++) sum += points[j].elo;
    return Math.round(sum / (idx - start + 1));
  });
}

export default function RatingProgressCard({ accounts = [], seriesByAccount = {}, timeClass = "all" }) {
  const [hidden, setHidden] = useState({});
  const [smoothWindow, setSmoothWindow] = useState(5); // 1 = raw, 5 = 5-game avg, 10 = 10-game avg

  useEffect(() => {
    setHidden({});
  }, [accounts.map((a) => a.key).join(",")]);

  function toggleAccount(key) {
    setHidden((prev) => ({ ...prev, [key]: !prev[key] }));
  }

  const visibleAccounts = useMemo(
    () => accounts.filter((a) => !hidden[a.key]),
    [accounts, hidden]
  );

  // Build unified chronological timeline with separate series keys per account
  const chartData = useMemo(() => {
    if (!visibleAccounts.length) return [];

    // Precompute smoothed series for each visible account
    const smoothedByAcct = {};
    for (const a of visibleAccounts) {
      const pts = seriesByAccount[a.key] || [];
      const vals = applyRollingAvg(pts, smoothWindow);
      smoothedByAcct[a.key] = pts.map((p, i) => ({ ...p, smoothElo: vals[i] }));
    }

    // Group by date (keeping last rating of each day per account so lines stay clean across multiple accounts)
    const byDate = new Map();
    for (const a of visibleAccounts) {
      for (const pt of smoothedByAcct[a.key]) {
        const d = pt.date || "Unknown";
        if (!byDate.has(d)) byDate.set(d, { date: d });
        byDate.get(d)[a.key] = pt.smoothElo;
      }
    }

    return Array.from(byDate.values()).sort((a, b) => a.date.localeCompare(b.date));
  }, [visibleAccounts, seriesByAccount, smoothWindow]);

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2 text-sm font-bold text-white">
            <TrendingUp className="h-4 w-4 text-sky-400" />
            Per-Account Rating Progress ({timeClass.toUpperCase()})
          </div>
          <p className="text-[11px] text-slate-400">
            Accounts are plotted separately so Chess.com and Lichess rating scales never distort each other. Click pills below to hide/unhide.
          </p>
        </div>

        <div className="flex rounded-lg border border-slate-700 bg-slate-950 p-0.5 text-[11px]">
          {[
            { w: 1, label: "Raw" },
            { w: 5, label: "5-Game Avg" },
            { w: 10, label: "10-Game Avg" },
          ].map((opt) => (
            <button
              key={opt.w}
              onClick={() => setSmoothWindow(opt.w)}
              className={`rounded px-2.5 py-1 font-medium transition ${
                smoothWindow === opt.w ? "bg-sky-600 text-white" : "text-slate-400 hover:text-white"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Account Hide/Unhide Toggle Pills */}
      {accounts.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {accounts.map((a) => {
            const isHidden = !!hidden[a.key];
            return (
              <button
                key={a.key}
                onClick={() => toggleAccount(a.key)}
                className={`flex items-center gap-2 rounded-full border px-3 py-1 text-xs transition ${
                  isHidden
                    ? "border-slate-800 bg-slate-950 text-slate-500 opacity-60"
                    : "border-slate-700 bg-slate-950 text-slate-100 hover:border-slate-500"
                }`}
              >
                <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: isHidden ? "#475569" : a.color }} />
                <span className="font-semibold">{a.label}</span>
                <span className="text-[11px] text-slate-400">
                  {a.latest_elo} ({a.delta_elo >= 0 ? `+${a.delta_elo}` : a.delta_elo})
                </span>
                {isHidden ? <EyeOff className="h-3 w-3 text-slate-500" /> : <Eye className="h-3 w-3 text-slate-400" />}
              </button>
            );
          })}
        </div>
      )}

      <div className="h-72">
        {chartData.length > 1 && visibleAccounts.length > 0 ? (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="date" tick={{ fill: "#64748b", fontSize: 10 }} minTickGap={25} />
              <YAxis domain={["auto", "auto"]} tick={{ fill: "#94a3b8", fontSize: 11 }} />
              <Tooltip
                contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", fontSize: 12 }}
                labelStyle={{ color: "#cbd5e1", fontWeight: 600 }}
              />
              {visibleAccounts.map((a) => (
                <Line
                  key={a.key}
                  type="monotone"
                  dataKey={a.key}
                  name={a.label}
                  stroke={a.color}
                  strokeWidth={2.2}
                  dot={false}
                  connectNulls={true}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <div className="flex h-full items-center justify-center text-xs text-slate-500">
            {visibleAccounts.length === 0
              ? "All accounts are hidden — click an account pill above to display its rating curve."
              : "Need at least 2 rated games on different dates for a rating trend."}
          </div>
        )}
      </div>
    </div>
  );
}
