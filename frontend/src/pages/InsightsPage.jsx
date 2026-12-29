import React, { useEffect, useState } from "react";
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Legend,
} from "recharts";
import {
  CheckCircle2, AlertTriangle, Cpu, Clock, BookOpen, Users, Activity,
  ArrowUpRight, Sparkles, Flame, ShieldAlert, Compass, Search, Target,
  TrendingUp, TrendingDown,
} from "lucide-react";
import { api } from "../api";
import RatingProgressCard from "../components/RatingProgressCard";
import BlunderDrillTab from "../components/BlunderDrillTab";

const GAME_TYPES = [
  { id: "all", label: "All Timed" },
  { id: "blitz", label: "Blitz" },
  { id: "rapid", label: "Rapid" },
  { id: "bullet", label: "Bullet" },
  { id: "classical", label: "Classical" },
  { id: "daily", label: "Daily" },
];

const SUB_TABS = [
  { id: "action", label: "Action Report", icon: CheckCircle2 },
  { id: "phases", label: "Phases & Ratings", icon: Activity },
  { id: "drills", label: "Blunder Drills", icon: Target },
  { id: "openings", label: "Openings & Recs", icon: BookOpen },
  { id: "time", label: "Time & Tilt", icon: Clock },
  { id: "opponents", label: "Opponents", icon: Users },
];

function DeltaBadge({ value, suffix = "%", invert = false }) {
  if (value == null) return <span className="text-[11px] text-slate-500">—</span>;
  const good = invert ? value < 0 : value > 0;
  const neutral = value === 0;
  const cls = neutral
    ? "bg-slate-800 text-slate-300"
    : good
      ? "bg-emerald-500/20 text-emerald-300"
      : "bg-red-500/20 text-red-300";
  const Icon = value >= 0 ? TrendingUp : TrendingDown;
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${cls}`}>
      <Icon className="h-3 w-3" />
      {value > 0 ? `+${value}` : value}{suffix}
    </span>
  );
}

export default function InsightsPage({
  queueStatus,
  onRefreshQueue,
  onOpenGameAtPly,
  onOpenStudyLine,
  onRegisterCoach,
  onOpenCoach,
}) {
  const [players, setPlayers] = useState([]);
  const [playerId, setPlayerId] = useState("");
  const [accountFilter, setAccountFilter] = useState("all");
  const [timeClass, setTimeClass] = useState("all");
  const [includeUnknown, setIncludeUnknown] = useState(false);
  const [dateRange, setDateRange] = useState("all");
  const [colorView, setColorView] = useState("combined");
  const [subTab, setSubTab] = useState("action");
  const [oppSearch, setOppSearch] = useState("");

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.listPlayers().then((list) => {
      setPlayers(list);
      if (list.length > 0) setPlayerId(String(list[0].id));
    }).catch(() => {});
  }, []);

  // Reset account filter when switching players
  useEffect(() => {
    setAccountFilter("all");
  }, [playerId]);

  function fetchInsights() {
    if (!playerId) return;
    setLoading(true);
    api
      .getInsights(playerId, {
        time_class: timeClass,
        include_unknown: includeUnknown,
        date_range: dateRange,
        account: accountFilter,
      })
      .then(setData)
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    fetchInsights();
  }, [playerId, timeClass, includeUnknown, dateRange, accountFilter]);

  useEffect(() => {
    if (!onRegisterCoach || !playerId) return;
    const pName = data?.player?.display_name || "Player";
    const acctLabel = accountFilter === "all" ? "All Accounts" : accountFilter;
    onRegisterCoach({
      title: "AI Diagnostic Chess Coach",
      subtitle: `${pName} · ${acctLabel} · ${timeClass.toUpperCase()} · ${dateRange === "all" ? "All Time" : dateRange}`,
      quickPrompts: [
        "Give me a prioritized 2-week training plan based on my blunder breakdown and recent vs baseline trend",
        "Why am I losing more as Black vs White, and what openings should I fix first?",
        "Analyze my recurring early deviations and blown winning positions",
        "How can I fix my time-trouble blunders and post-loss tilt?",
      ],
      onAsk: (q, history, model_id) =>
        api.aiCoachPlayer({
          player_id: Number(playerId),
          time_class: timeClass,
          include_unknown: includeUnknown,
          date_range: dateRange,
          account: accountFilter,
          question: q,
          model_id,
          history,
        }),
    });
  }, [playerId, timeClass, includeUnknown, dateRange, accountFilter, data?.player?.display_name]);

  const unanalyzed = data ? Math.max(0, (data.total_games || 0) - (data.analyzed_games || 0)) : 0;
  const activeSide = data?.sides?.[colorView] || data?.sides?.combined;
  const rvb = data?.recent_vs_baseline;

  const phaseChartData = (data?.sides?.combined?.phases || []).map((cp, idx) => ({
    label: cp.label,
    Combined: cp.avg_cpl ?? 0,
    White: data?.sides?.white?.phases?.[idx]?.avg_cpl ?? 0,
    Black: data?.sides?.black?.phases?.[idx]?.avg_cpl ?? 0,
  }));

  const filteredOpps = (data?.opponents || []).filter(
    (o) => !oppSearch.trim() || o.opponent.toLowerCase().includes(oppSearch.toLowerCase())
  );

  return (
    <div className="mx-auto max-w-[1520px] space-y-4 p-4">
      {/* Top Filter Bar */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900 p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={playerId}
              onChange={(e) => setPlayerId(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm font-semibold text-white"
            >
              {players.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.display_name} ({p.game_count}g · {p.analyzed_count} analyzed)
                </option>
              ))}
            </select>

            <select
              value={accountFilter}
              onChange={(e) => setAccountFilter(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200"
              title="Filter insights to a specific account or view all linked accounts"
            >
              <option value="all">All Linked Accounts</option>
              {(data?.available_accounts || []).map((a) => (
                <option key={a.key} value={a.key}>
                  {a.label} ({a.games}g)
                </option>
              ))}
            </select>

            <select
              value={dateRange}
              onChange={(e) => setDateRange(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200"
            >
              <option value="all">All Time</option>
              <option value="30d">Last 30 Days</option>
              <option value="90d">Last 90 Days</option>
              <option value="365d">Last 1 Year</option>
            </select>

            <label className="flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={includeUnknown}
                onChange={(e) => setIncludeUnknown(e.target.checked)}
                className="accent-emerald-500"
              />
              <span>
                Include Unknown / Bot
                {data?.excluded_unknown_count > 0 && !includeUnknown && (
                  <span className="ml-1 text-amber-400">({data.excluded_unknown_count} excluded)</span>
                )}
              </span>
            </label>
          </div>

          <div className="flex items-center gap-2">
            {unanalyzed > 0 && (
              <button
                onClick={() => api.queueStart(Number(playerId), null).then(onRefreshQueue)}
                disabled={queueStatus?.running}
                className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
              >
                <Cpu className="h-3.5 w-3.5" />
                {queueStatus?.running ? "Stockfish Running..." : `Analyze ${unanalyzed} Unanalyzed`}
              </button>
            )}
            <button
              onClick={onOpenCoach}
              className="flex items-center gap-1.5 rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-amber-400"
            >
              <Sparkles className="h-3.5 w-3.5" /> Ask AI Coach
            </button>
          </div>
        </div>

        {/* Game Type Pills + Color Split Switcher */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-800/80 pt-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {GAME_TYPES.map((gt) => {
              const cnt =
                gt.id === "all"
                  ? Object.entries(data?.time_class_counts || {})
                      .filter(([k]) => includeUnknown || k !== "unknown")
                      .reduce((s, [, v]) => s + v, 0)
                  : data?.time_class_counts?.[gt.id] || 0;
              const active = timeClass === gt.id;
              return (
                <button
                  key={gt.id}
                  onClick={() => setTimeClass(gt.id)}
                  className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                    active
                      ? "bg-emerald-600 text-white"
                      : "bg-slate-950 border border-slate-800 text-slate-300 hover:border-slate-600"
                  }`}
                >
                  {gt.label} <span className="ml-1 opacity-75">({cnt})</span>
                </button>
              );
            })}
          </div>

          <div className="flex rounded-lg border border-slate-700 bg-slate-950 p-0.5 text-xs">
            {[
              { id: "combined", label: "Combined" },
              { id: "white", label: "White Only" },
              { id: "black", label: "Black Only" },
            ].map((c) => (
              <button
                key={c.id}
                onClick={() => setColorView(c.id)}
                className={`rounded-md px-3 py-1 font-medium transition ${
                  colorView === c.id ? "bg-sky-600 text-white" : "text-slate-400 hover:text-white"
                }`}
              >
                {c.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {loading && <div className="p-4 text-sm text-slate-400">Computing diagnostic insights...</div>}
      {data && data.total_games === 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-6 text-sm text-slate-400">
          {data.message}
        </div>
      )}

      {data && data.total_games > 0 && activeSide && (
        <>
          {/* Summary Strip */}
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">{colorView} Games</div>
              <div className="mt-1 text-2xl font-bold text-white">{activeSide.games.toLocaleString()}</div>
              <div className="text-xs text-slate-400">{activeSide.analyzed_games} Stockfish analyzed</div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">Score (W / D / L)</div>
              <div className="mt-1 text-2xl font-bold text-emerald-400">{activeSide.score_pct}%</div>
              <div className="text-xs text-slate-400">{activeSide.wins}W · {activeSide.draws}D · {activeSide.losses}L</div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">White vs Black Score</div>
              <div className="mt-1 flex items-baseline gap-2">
                <span className="text-lg font-bold text-slate-100">W: {data.sides.white.score_pct}%</span>
                <span className="text-slate-600">/</span>
                <span className="text-lg font-bold text-sky-300">B: {data.sides.black.score_pct}%</span>
              </div>
              <div className="text-xs text-slate-400">{data.sides.white.games}W · {data.sides.black.games}B</div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">Accuracy / ACPL</div>
              <div className="mt-1 text-2xl font-bold text-sky-400">
                {activeSide.avg_accuracy != null ? `${activeSide.avg_accuracy}%` : "N/A"}
              </div>
              <div className="text-xs text-slate-400">
                ACPL: {activeSide.avg_acpl ?? "Run Stockfish"} · Blunders/g: {activeSide.blunders_per_game ?? "-"}
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">+3.0 Conversion / Saves</div>
              <div className="mt-1 text-2xl font-bold text-amber-300">
                {activeSide.advantage_capitalization.conversion_pct != null
                  ? `${activeSide.advantage_capitalization.conversion_pct}%`
                  : "N/A"}
              </div>
              <div className="text-xs text-slate-400">
                Saved (-3.0): {activeSide.resourcefulness.save_pct != null ? `${activeSide.resourcefulness.save_pct}%` : "-"}
              </div>
            </div>
          </div>

          {/* 6 Sub-Tabs */}
          <div className="flex flex-wrap gap-1 border-b border-slate-800 pb-2">
            {SUB_TABS.map((t) => {
              const Icon = t.icon;
              const active = subTab === t.id;
              return (
                <button
                  key={t.id}
                  onClick={() => setSubTab(t.id)}
                  className={`flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold transition ${
                    active
                      ? "bg-slate-800 text-white border border-slate-700"
                      : "text-slate-400 hover:bg-slate-900 hover:text-slate-200"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {t.label}
                  {t.id === "drills" && data.blunder_puzzles?.length > 0 && (
                    <span className="rounded-full bg-emerald-500/20 px-1.5 py-0.5 text-[10px] text-emerald-300">
                      {data.blunder_puzzles.length}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          {/* SUB-TAB 1: ACTION REPORT */}
          {subTab === "action" && (
            <div className="space-y-4">
              {/* Recent vs Baseline Trend Strip */}
              {rvb && (
                <div className="rounded-2xl border border-slate-800 bg-slate-900 p-4">
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                    <div className="text-xs font-bold text-white">
                      Recent Form vs. Historical Baseline (Last {rvb.window_games} Games vs. Prior {rvb.baseline_games})
                    </div>
                    <span className="text-[11px] text-slate-400">Are you actually improving right now?</span>
                  </div>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
                    <div className="rounded-xl bg-slate-950 p-3 border border-slate-800">
                      <div className="text-slate-400">Recent Score</div>
                      <div className="mt-1 flex items-center justify-between">
                        <span className="text-lg font-bold text-white">{rvb.recent.score_pct ?? "-"}%</span>
                        <DeltaBadge value={rvb.deltas.score_pct} suffix="%" />
                      </div>
                      <div className="text-[10px] text-slate-500 mt-0.5">Baseline: {rvb.baseline.score_pct ?? "-"}%</div>
                    </div>
                    <div className="rounded-xl bg-slate-950 p-3 border border-slate-800">
                      <div className="text-slate-400">Recent Accuracy</div>
                      <div className="mt-1 flex items-center justify-between">
                        <span className="text-lg font-bold text-white">{rvb.recent.avg_accuracy != null ? `${rvb.recent.avg_accuracy}%` : "-"}</span>
                        <DeltaBadge value={rvb.deltas.avg_accuracy} suffix="%" />
                      </div>
                      <div className="text-[10px] text-slate-500 mt-0.5">Baseline: {rvb.baseline.avg_accuracy != null ? `${rvb.baseline.avg_accuracy}%` : "-"}</div>
                    </div>
                    <div className="rounded-xl bg-slate-950 p-3 border border-slate-800">
                      <div className="text-slate-400">Blunders / Game</div>
                      <div className="mt-1 flex items-center justify-between">
                        <span className="text-lg font-bold text-white">{rvb.recent.blunders_per_game ?? "-"}</span>
                        <DeltaBadge value={rvb.deltas.blunders_per_game} suffix="" invert={true} />
                      </div>
                      <div className="text-[10px] text-slate-500 mt-0.5">Baseline: {rvb.baseline.blunders_per_game ?? "-"}</div>
                    </div>
                    <div className="rounded-xl bg-slate-950 p-3 border border-slate-800">
                      <div className="text-slate-400">+3.0 Conversion</div>
                      <div className="mt-1 flex items-center justify-between">
                        <span className="text-lg font-bold text-white">{rvb.recent.conversion_pct != null ? `${rvb.recent.conversion_pct}%` : "-"}</span>
                        <DeltaBadge value={rvb.deltas.conversion_pct} suffix="%" />
                      </div>
                      <div className="text-[10px] text-slate-500 mt-0.5">Baseline: {rvb.baseline.conversion_pct != null ? `${rvb.baseline.conversion_pct}%` : "-"}</div>
                    </div>
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="rounded-2xl border border-emerald-500/30 bg-slate-900 p-5 space-y-3">
                  <div className="flex items-center gap-2 text-sm font-bold text-emerald-400">
                    <CheckCircle2 className="h-5 w-5" /> What's Going Right
                  </div>
                  {data.action_report.going_right.length === 0 ? (
                    <p className="text-xs text-slate-400">Analyze more games with Stockfish to surface strengths.</p>
                  ) : (
                    data.action_report.going_right.map((item, i) => (
                      <div key={i} className="rounded-xl bg-slate-950 p-3.5 border border-slate-800">
                        <div className="text-xs font-bold text-white">{item.title}</div>
                        <p className="mt-1 text-xs text-slate-300 leading-relaxed">{item.detail}</p>
                      </div>
                    ))
                  )}
                </div>

                <div className="rounded-2xl border border-red-500/30 bg-slate-900 p-5 space-y-3">
                  <div className="flex items-center gap-2 text-sm font-bold text-red-400">
                    <AlertTriangle className="h-5 w-5" /> What Needs Work (Priority Leaks)
                  </div>
                  {data.action_report.needs_work.length === 0 ? (
                    <p className="text-xs text-slate-400">No major leaks flagged in this filter yet.</p>
                  ) : (
                    data.action_report.needs_work.map((item, i) => (
                      <div key={i} className="rounded-xl bg-slate-950 p-3.5 border border-slate-800">
                        <div className="text-xs font-bold text-red-200">{item.title}</div>
                        <p className="mt-1 text-xs text-slate-300 leading-relaxed">{item.detail}</p>
                      </div>
                    ))
                  )}
                </div>
              </div>

              {/* Blunder Type Breakdown ("Why You Blunder") + Recurring Early Deviations */}
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-white">Why You Blunder (Blunder Breakdown)</h3>
                    <span className="text-[11px] text-slate-400">Click any category sample to review</span>
                  </div>
                  <div className="space-y-2.5">
                    {(data.blunder_breakdown || []).map((b) => (
                      <div key={b.key} className="rounded-xl border border-slate-800 bg-slate-950 p-3 space-y-1.5">
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-semibold text-white">{b.label}</span>
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-amber-300">{b.count} ({b.pct}%)</span>
                            {b.sample && (
                              <button
                                onClick={() => onOpenGameAtPly(b.sample.game_id, b.sample.ply, b.sample.color)}
                                className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-emerald-300 hover:bg-slate-700"
                              >
                                Inspect →
                              </button>
                            )}
                          </div>
                        </div>
                        <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                          <div className="h-full bg-red-500/80" style={{ width: `${b.pct}%` }} />
                        </div>
                        <div className="text-[11px] text-slate-400">{b.advice}</div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-white">Recurring Early Deviations (Drop &ge;1.5 by Move 12)</h3>
                    <span className="text-[11px] text-slate-400">Click to drill line or inspect</span>
                  </div>
                  {(!data.early_deviations || data.early_deviations.length === 0) ? (
                    <p className="text-xs text-slate-500">No recurring early opening collapses (&ge;2 occurrences) found in analyzed games.</p>
                  ) : (
                    <div className="space-y-2">
                      {data.early_deviations.map((ed, i) => (
                        <div key={i} className="rounded-xl border border-slate-800 bg-slate-950 p-3 flex items-center justify-between gap-2">
                          <div className="text-xs space-y-0.5">
                            <div className="font-semibold text-sky-300">
                              {ed.eco} {ed.name} <span className="capitalize text-slate-400">({ed.color})</span>
                            </div>
                            <div className="text-[11px] text-slate-400">
                              {ed.count} times · avg Move {ed.avg_move_num} · avg −{(ed.avg_cp_loss / 100).toFixed(1)} eval
                            </div>
                          </div>
                          <div className="flex items-center gap-1.5 shrink-0">
                            <button
                              onClick={() => onOpenStudyLine({ title: ed.name, eco: ed.eco, forSide: ed.color, moves: ed.moves })}
                              className="rounded-md border border-slate-700 bg-slate-900 px-2 py-1 text-[11px] text-sky-300 hover:bg-slate-800"
                            >
                              Study Line
                            </button>
                            {ed.worst_game && (
                              <button
                                onClick={() => onOpenGameAtPly(ed.worst_game.game_id, ed.worst_game.ply, ed.color)}
                                className="rounded-md bg-emerald-600 px-2 py-1 text-[11px] font-medium text-white hover:bg-emerald-500"
                              >
                                Worst Game →
                              </button>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Clickable Evidence: Blown Winning Positions & Worst Blunders */}
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-white">Blown Winning Positions (Reached &ge; +3.0)</h3>
                    <span className="text-[11px] text-slate-400">Click to jump to blunder</span>
                  </div>
                  {data.action_report.blown_wins.length === 0 ? (
                    <p className="text-xs text-slate-500">None found in analyzed games for this filter.</p>
                  ) : (
                    <div className="space-y-2">
                      {data.action_report.blown_wins.map((g, i) => (
                        <button
                          key={i}
                          onClick={() => onOpenGameAtPly(g.game_id, g.ply, g.color)}
                          className="flex w-full items-center justify-between rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2.5 text-left hover:border-emerald-500/60 transition"
                        >
                          <div className="space-y-0.5">
                            <div className="text-xs font-semibold text-white">
                              vs {g.opponent} <span className="capitalize text-slate-400">({g.color}, {g.result})</span>
                            </div>
                            <div className="text-[11px] text-slate-400">
                              Move {g.move_num}: played <strong className="text-red-400">{g.san}</strong>
                              {g.best_move_san ? <> (best <strong className="text-emerald-400">{g.best_move_san}</strong>)</> : null}
                              {" · "}−{(g.cp_loss / 100).toFixed(1)} eval
                            </div>
                          </div>
                          <ArrowUpRight className="h-4 w-4 shrink-0 text-emerald-400" />
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-white">Biggest Single-Move Blunders</h3>
                    <span className="text-[11px] text-slate-400">Click to inspect exact ply</span>
                  </div>
                  {data.action_report.worst_blunders.length === 0 ? (
                    <p className="text-xs text-slate-500">Run Stockfish analysis to detect biggest blunders.</p>
                  ) : (
                    <div className="space-y-2">
                      {data.action_report.worst_blunders.map((g, i) => (
                        <button
                          key={i}
                          onClick={() => onOpenGameAtPly(g.game_id, g.ply, g.color)}
                          className="flex w-full items-center justify-between rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2.5 text-left hover:border-emerald-500/60 transition"
                        >
                          <div className="space-y-0.5">
                            <div className="text-xs font-semibold text-white">
                              vs {g.opponent} <span className="capitalize text-slate-400">({g.color}, {g.date})</span>
                            </div>
                            <div className="text-[11px] text-slate-400">
                              Move {g.move_num}: <strong className="text-red-400">{g.san}</strong>
                              {g.best_move_san ? <> → best <strong className="text-emerald-400">{g.best_move_san}</strong></> : null}
                              {" · "}−{(g.cp_loss / 100).toFixed(1)}
                            </div>
                          </div>
                          <ArrowUpRight className="h-4 w-4 shrink-0 text-emerald-400" />
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* SUB-TAB 2: PHASES & PER-ACCOUNT RATINGS */}
          {subTab === "phases" && (
            <div className="space-y-4">
              <RatingProgressCard
                accounts={data.rating_accounts || []}
                seriesByAccount={data.rating_series_by_account || {}}
                timeClass={timeClass}
              />

              <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-3">
                <div>
                  <h3 className="text-sm font-bold text-white">Average Centipawn Loss by Game Phase (Lower is Better)</h3>
                  <p className="text-xs text-slate-400">Compare your Opening, Post-Theory Transition, Middlegame, and Endgame across White & Black.</p>
                </div>
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={phaseChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                      <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                      <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", fontSize: 12 }} />
                      <Legend />
                      <Bar dataKey="White" fill="#e2e8f0" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="Black" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="Combined" fill="#10b981" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <div className="grid grid-cols-2 gap-3 pt-2 sm:grid-cols-6">
                  {activeSide.phases.map((p) => (
                    <div key={p.phase} className="rounded-xl bg-slate-950 p-3 border border-slate-800">
                      <div className="text-[11px] text-slate-400">{p.label}</div>
                      <div className="mt-1 text-lg font-bold text-white">{p.avg_cpl ?? "-"} <span className="text-[10px] font-normal text-slate-400">CPL</span></div>
                      <div className="text-[11px] text-amber-300">Blunders/100m: {p.blunders_per_100 ?? "-"}</div>
                    </div>
                  ))}
                  <div className="rounded-xl bg-slate-950 p-3 border border-slate-800">
                    <div className="text-[11px] text-slate-400">Avg 1st Blunder</div>
                    <div className="mt-1 text-lg font-bold text-amber-300">
                      {activeSide.avg_first_blunder_move ? `Move ${activeSide.avg_first_blunder_move}` : "N/A"}
                    </div>
                  </div>
                  <div className="rounded-xl bg-slate-950 p-3 border border-slate-800">
                    <div className="text-[11px] text-slate-400">Mistakes / Game</div>
                    <div className="mt-1 text-lg font-bold text-white">{activeSide.mistakes_per_game ?? "N/A"}</div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* SUB-TAB 3: BLUNDER DRILLS (FIX YOUR OWN BLUNDERS) */}
          {subTab === "drills" && (
            <BlunderDrillTab
              puzzles={data.blunder_puzzles || []}
              onOpenGameAtPly={onOpenGameAtPly}
            />
          )}

          {/* SUB-TAB 4: OPENINGS & SIDE-TAGGED RECOMMENDATIONS */}
          {subTab === "openings" && (
            <div className="space-y-5">
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {[
                  { side: "white", title: "Your Openings as White", list: data.openings.white },
                  { side: "black", title: "Your Openings as Black", list: data.openings.black },
                ].map((grp) => (
                  <div key={grp.side} className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-3">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-bold text-white">{grp.title}</h3>
                      <span className="text-[11px] text-slate-400">Click any opening to analyze line</span>
                    </div>
                    <div className="max-h-72 overflow-y-auto">
                      <table className="w-full text-left text-xs">
                        <thead className="border-b border-slate-800 text-slate-400">
                          <tr><th className="py-1.5">Opening</th><th>Games</th><th>Score</th><th>Acc</th><th /></tr>
                        </thead>
                        <tbody className="divide-y divide-slate-800/60">
                          {grp.list.map((o, i) => (
                            <tr
                              key={i}
                              onClick={() => onOpenStudyLine({ title: o.name, eco: o.eco, forSide: grp.side, moves: o.moves })}
                              className="cursor-pointer hover:bg-slate-800/60"
                            >
                              <td className="py-2 pr-2 font-medium text-sky-300">
                                {o.eco} {o.name}
                                {o.low_sample && (
                                  <span className="ml-1.5 rounded bg-slate-800 px-1.5 py-0.5 text-[9px] text-slate-400">
                                    low sample
                                  </span>
                                )}
                              </td>
                              <td>{o.games}</td>
                              <td className={o.score_pct >= 50 ? "text-emerald-400 font-semibold" : "text-red-400 font-semibold"}>
                                {o.score_pct}%
                              </td>
                              <td className="text-slate-400">{o.avg_accuracy != null ? `${o.avg_accuracy}%` : "-"}</td>
                              <td className="text-right"><ArrowUpRight className="h-3.5 w-3.5 inline text-emerald-400" /></td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ))}
              </div>

              <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-3">
                <div className="flex items-center gap-2 text-sm font-bold text-white">
                  <ShieldAlert className="h-4 w-4 text-red-400" /> Targeted Counters for Your Struggling Openings
                </div>
                {data.recommendations.counters_to_leaks.length === 0 ? (
                  <p className="text-xs text-slate-500">No recurring opening leaks (&lt;48% over 3+ games) detected in this filter.</p>
                ) : (
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    {data.recommendations.counters_to_leaks.map((lk, i) => (
                      <div key={i} className="rounded-xl border border-slate-800 bg-slate-950 p-4 space-y-2">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-red-300">
                            {lk.eco} {lk.struggling_opening} — {lk.score_pct}% ({lk.games}g)
                          </span>
                          <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                            lk.for_side === "white" ? "bg-slate-200 text-slate-900" : "bg-sky-500/20 text-sky-300"
                          }`}>
                            For {lk.for_side}
                          </span>
                        </div>
                        {lk.suggested_counters.map((sc, j) => (
                          <button
                            key={j}
                            onClick={() =>
                              onOpenStudyLine({
                                title: sc.counter,
                                eco: sc.eco,
                                forSide: sc.for_side || lk.for_side,
                                moves: sc.moves || lk.moves,
                              })
                            }
                            className="flex w-full items-start justify-between gap-2 rounded-lg border border-slate-800 bg-slate-900/80 p-2.5 text-left hover:border-emerald-500/60 transition"
                          >
                            <div className="text-xs">
                              <div className="font-semibold text-emerald-300">{sc.counter}</div>
                              <div className="mt-0.5 text-[11px] text-slate-400">{sc.reason}</div>
                            </div>
                            <ArrowUpRight className="h-4 w-4 shrink-0 text-emerald-400 mt-0.5" />
                          </button>
                        ))}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {[
                  { side: "white", badge: "FOR WHITE", list: data.recommendations.new_openings_white },
                  { side: "black", badge: "FOR BLACK", list: data.recommendations.new_openings_black },
                ].map((grp) => (
                  <div key={grp.side} className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-3">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2 text-sm font-bold text-white">
                        <Compass className="h-4 w-4 text-emerald-400" />
                        Recommended Openings {grp.side === "white" ? "for White" : "for Black"}
                      </div>
                      <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                        grp.side === "white" ? "bg-slate-200 text-slate-900" : "bg-sky-500/20 text-sky-300"
                      }`}>
                        {grp.badge}
                      </span>
                    </div>
                    <div className="space-y-2">
                      {grp.list.map((op, i) => (
                        <button
                          key={i}
                          onClick={() => onOpenStudyLine({ title: op.name, eco: op.eco, forSide: grp.side, moves: op.moves })}
                          className="flex w-full items-start justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950 p-3.5 text-left hover:border-emerald-500/60 transition"
                        >
                          <div>
                            <div className="text-xs font-bold text-sky-300">
                              {op.eco} · {op.name} {op.against ? <span className="text-slate-400 font-normal">(vs {op.against})</span> : null}
                            </div>
                            <div className="mt-0.5 font-mono text-[11px] text-slate-400">{op.moves}</div>
                            <div className="mt-1 text-xs text-slate-300">{op.why}</div>
                          </div>
                          <ArrowUpRight className="h-4 w-4 shrink-0 text-emerald-400 mt-1" />
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* SUB-TAB 5: TIME & TILT */}
          {subTab === "time" && (
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
              <div className="lg:col-span-7 rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-4">
                <div>
                  <h3 className="text-sm font-bold text-white">Blunder Rate (%) by Remaining Clock</h3>
                  <p className="text-xs text-slate-400">See exactly how much your accuracy degrades under time pressure.</p>
                </div>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.time_management.clock_buckets}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                      <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} unit="%" />
                      <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", fontSize: 12 }} />
                      <Bar dataKey="blunder_rate_pct" name="Blunder Rate %" fill="#f59e0b" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <div className="grid grid-cols-3 gap-3 text-center text-xs">
                  <div className="rounded-xl bg-slate-950 p-3 border border-slate-800">
                    <div className="text-slate-400">Avg Opening Move</div>
                    <div className="mt-1 text-lg font-bold text-white">{data.time_management.avg_sec_opening ?? "-"}s</div>
                  </div>
                  <div className="rounded-xl bg-slate-950 p-3 border border-slate-800">
                    <div className="text-slate-400">Avg Middlegame</div>
                    <div className="mt-1 text-lg font-bold text-white">{data.time_management.avg_sec_middlegame ?? "-"}s</div>
                  </div>
                  <div className="rounded-xl bg-slate-950 p-3 border border-slate-800">
                    <div className="text-slate-400">Avg Endgame</div>
                    <div className="mt-1 text-lg font-bold text-white">{data.time_management.avg_sec_endgame ?? "-"}s</div>
                  </div>
                </div>
              </div>

              <div className="lg:col-span-5 space-y-4">
                <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-3">
                  <div className="flex items-center gap-2 text-sm font-bold text-white">
                    <Flame className="h-4 w-4 text-orange-400" /> Tilt & Momentum Detector
                  </div>
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div className="rounded-xl bg-slate-950 p-3.5 border border-slate-800">
                      <div className="text-slate-400">Win Rate After a Win</div>
                      <div className="mt-1 text-2xl font-bold text-emerald-400">
                        {data.time_management.tilt.win_rate_after_win != null ? `${data.time_management.tilt.win_rate_after_win}%` : "N/A"}
                      </div>
                      <div className="text-[11px] text-slate-500">{data.time_management.tilt.games_after_win} games</div>
                    </div>
                    <div className="rounded-xl bg-slate-950 p-3.5 border border-slate-800">
                      <div className="text-slate-400">Win Rate After a Loss</div>
                      <div className="mt-1 text-2xl font-bold text-amber-300">
                        {data.time_management.tilt.win_rate_after_loss != null ? `${data.time_management.tilt.win_rate_after_loss}%` : "N/A"}
                      </div>
                      <div className="text-[11px] text-slate-500">{data.time_management.tilt.games_after_loss} games</div>
                    </div>
                  </div>
                  <div className="text-xs text-slate-300">
                    Rush Errors (&lt;2s move losing &ge;1.5 eval): <strong className="text-red-400">{data.time_management.rush_errors_under_2s}</strong>
                  </div>
                </div>

                <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-2.5">
                  <h3 className="text-sm font-bold text-white">Time-Trouble Collapses (Click to Review)</h3>
                  {data.time_management.time_collapses.length === 0 ? (
                    <p className="text-xs text-slate-500">No low-clock blunders recorded yet.</p>
                  ) : (
                    data.time_management.time_collapses.map((g, i) => (
                      <button
                        key={i}
                        onClick={() => onOpenGameAtPly(g.game_id, g.ply, g.color)}
                        className="flex w-full items-center justify-between rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-left text-xs hover:border-emerald-500/60"
                      >
                        <div>
                          <div className="font-semibold text-white">vs {g.opponent} ({g.clock_sec}s left)</div>
                          <div className="text-[11px] text-slate-400">
                            Move {g.move_num}: <strong className="text-red-400">{g.san}</strong> (best {g.best_move_san || "?"})
                          </div>
                        </div>
                        <ArrowUpRight className="h-4 w-4 text-emerald-400" />
                      </button>
                    ))
                  )}
                </div>
              </div>
            </div>
          )}

          {/* SUB-TAB 6: OPPONENTS */}
          {subTab === "opponents" && (
            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-white">Head-to-Head Opponent Records</h3>
                <div className="flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5">
                  <Search className="h-3.5 w-3.5 text-slate-400" />
                  <input
                    value={oppSearch}
                    onChange={(e) => setOppSearch(e.target.value)}
                    placeholder="Filter opponent..."
                    className="bg-transparent text-xs text-white outline-none"
                  />
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800 text-slate-400">
                    <tr><th className="py-2">Opponent</th><th>Games</th><th>W - D - L</th><th>Score</th></tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {filteredOpps.map((o, i) => (
                      <tr key={i} className="hover:bg-slate-800/40">
                        <td className="py-2 font-medium text-white">{o.opponent}</td>
                        <td>{o.games}</td>
                        <td className="text-slate-300">{o.wins} - {o.draws} - {o.losses}</td>
                        <td className={o.score_pct >= 50 ? "text-emerald-400 font-semibold" : "text-red-400 font-semibold"}>
                          {o.score_pct}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
