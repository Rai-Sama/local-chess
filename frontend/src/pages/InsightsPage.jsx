import React, { useEffect, useState } from "react";
import {
  RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar,
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid,
} from "recharts";
import { Clock, ShieldAlert, Compass, Trophy, Brain } from "lucide-react";
import { api } from "../api";
import AiChatPanel from "../components/AiChatPanel";

export default function InsightsPage({ selectedModel, onModelMeta }) {
  const [players, setPlayers] = useState([]);
  const [playerId, setPlayerId] = useState("");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.listPlayers().then((list) => {
      setPlayers(list);
      if (list.length > 0) setPlayerId(String(list[0].id));
    }).catch(() => {});
  }, []);

  useEffect(() => {
    if (!playerId) return;
    setLoading(true);
    api.getInsights(playerId).then(setData).finally(() => setLoading(false));
  }, [playerId]);

  return (
    <div className="mx-auto max-w-[1600px] space-y-4 p-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900 p-3">
        <div className="flex items-center gap-3">
          <span className="text-sm font-semibold text-white">Select Player for Cumulative ML Insights:</span>
          <select
            value={playerId}
            onChange={(e) => setPlayerId(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
          >
            {players.map((p) => (
              <option key={p.id} value={p.id}>{p.display_name} ({p.game_count} games)</option>
            ))}
          </select>
        </div>
        {data?.accounts?.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {data.accounts.map((a) => (
              <span key={a.id} className="rounded-full bg-slate-800 px-2.5 py-0.5 text-[11px] text-slate-300">
                {a.platform}: {a.username}
              </span>
            ))}
          </div>
        )}
      </div>

      {loading && <div className="text-sm text-slate-400">Computing ML insights...</div>}
      {data && data.total_games === 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-6 text-sm text-slate-400">
          {data.message}
        </div>
      )}

      {data && data.total_games > 0 && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="lg:col-span-8 space-y-4">
            {/* KPI Row */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl border border-slate-800 bg-slate-900 p-3">
                <div className="text-[11px] text-slate-400">Total Games</div>
                <div className="text-xl font-bold text-white">{data.total_games}</div>
                <div className="text-[11px] text-slate-400">{data.analyzed_games} Stockfish analyzed</div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-900 p-3">
                <div className="text-[11px] text-slate-400">W / D / L</div>
                <div className="text-xl font-bold text-emerald-400">{data.record.win_rate_pct}%</div>
                <div className="text-[11px] text-slate-400">
                  {data.record.wins}W · {data.record.draws}D · {data.record.losses}L
                </div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-900 p-3">
                <div className="text-[11px] text-slate-400">Avg Accuracy</div>
                <div className="text-xl font-bold text-sky-400">
                  {data.accuracy.avg_accuracy != null ? `${data.accuracy.avg_accuracy}%` : "N/A"}
                </div>
                <div className="text-[11px] text-slate-400">
                  ACPL: {data.accuracy.avg_acpl ?? "Run Stockfish"}
                </div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-900 p-3">
                <div className="text-[11px] text-slate-400">ML Playstyle</div>
                <div className="text-sm font-bold text-amber-300 mt-1">{data.playstyle.archetype}</div>
              </div>
            </div>

            {/* Playstyle Radar + Rating Trend */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
                <div className="mb-1 flex items-center gap-1.5 text-xs font-semibold text-white">
                  <Brain className="h-4 w-4 text-amber-400" /> Playstyle Radar (ML Profile)
                </div>
                <p className="mb-2 text-[11px] text-slate-400">{data.playstyle.summary}</p>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <RadarChart data={data.playstyle.radar}>
                      <PolarGrid stroke="#334155" />
                      <PolarAngleAxis dataKey="metric" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                      <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
                      <Radar dataKey="value" stroke="#10b981" fill="#10b981" fillOpacity={0.35} />
                    </RadarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
                <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-white">
                  <Trophy className="h-4 w-4 text-emerald-400" /> Rating Trend
                </div>
                <div className="h-60">
                  {data.rating_history.length > 1 ? (
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={data.rating_history}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="date" tick={{ fill: "#64748b", fontSize: 10 }} />
                        <YAxis domain={["auto", "auto"]} tick={{ fill: "#94a3b8", fontSize: 11 }} />
                        <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", fontSize: 12 }} />
                        <Line type="monotone" dataKey="elo" stroke="#38bdf8" strokeWidth={2} dot={false} />
                      </LineChart>
                    </ResponsiveContainer>
                  ) : (
                    <div className="flex h-full items-center justify-center text-xs text-slate-500">
                      Need at least 2 rated games for trend chart.
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* Time Management + ML Game Clusters */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-slate-800 bg-slate-900 p-4 space-y-2">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-white">
                  <Clock className="h-4 w-4 text-sky-400" /> Time Management Analytics
                </div>
                <div className="grid grid-cols-3 gap-2 text-center text-xs">
                  <div className="rounded-lg bg-slate-950 p-2">
                    <div className="text-[10px] text-slate-400">Opening</div>
                    <div className="font-bold text-white">{data.time_management.avg_sec_opening ?? "-"}s</div>
                  </div>
                  <div className="rounded-lg bg-slate-950 p-2">
                    <div className="text-[10px] text-slate-400">Middlegame</div>
                    <div className="font-bold text-white">{data.time_management.avg_sec_middlegame ?? "-"}s</div>
                  </div>
                  <div className="rounded-lg bg-slate-950 p-2">
                    <div className="text-[10px] text-slate-400">Endgame</div>
                    <div className="font-bold text-white">{data.time_management.avg_sec_endgame ?? "-"}s</div>
                  </div>
                </div>
                <div className="space-y-1 text-xs text-slate-300 pt-1">
                  <div>
                    Time-Trouble Blunder Multiplier (&lt;60s):{" "}
                    <strong className="text-amber-300">
                      {data.time_management.time_trouble_blunder_multiplier != null
                        ? `${data.time_management.time_trouble_blunder_multiplier}x`
                        : "Need more analyzed clock games"}
                    </strong>
                  </div>
                  <div>
                    Rush Errors (&lt;2s move with &ge;150cp loss):{" "}
                    <strong className="text-red-400">{data.time_management.rush_errors_under_2s}</strong>
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-900 p-4 space-y-2">
                <div className="text-xs font-semibold text-white">ML Game Clusters (K-Means)</div>
                {data.ml_game_clusters.length === 0 ? (
                  <p className="text-xs text-slate-500">Import at least 6 games to activate K-Means game clustering.</p>
                ) : (
                  <div className="space-y-1.5">
                    {data.ml_game_clusters.map((c, idx) => (
                      <div key={idx} className="rounded-lg bg-slate-950 p-2 text-xs">
                        <div className="flex justify-between font-semibold text-slate-100">
                          <span>{c.cluster}</span>
                          <span className="text-emerald-400">{c.game_count} games</span>
                        </div>
                        <div className="text-[11px] text-slate-400">
                          Score: {c.win_score_pct}% · Avg Acc: {c.avg_accuracy}% · Blunders: {c.avg_blunders}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Recommendations: Counters & New Openings */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-slate-800 bg-slate-900 p-4 space-y-2">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-white">
                  <ShieldAlert className="h-4 w-4 text-red-400" /> Suggested Counters to Opening Leaks
                </div>
                {data.recommendations.counters_to_leaks.length === 0 ? (
                  <p className="text-xs text-slate-500">No recurring opening leaks (&lt;48% over 2+ games) detected yet.</p>
                ) : (
                  data.recommendations.counters_to_leaks.map((lk, i) => (
                    <div key={i} className="rounded-lg bg-slate-950 p-2.5 text-xs space-y-1">
                      <div className="font-semibold text-red-300">
                        {lk.eco} {lk.struggling_opening} ({lk.color}) — {lk.score_pct}% in {lk.games}g
                      </div>
                      {lk.suggested_counters.map((sc, j) => (
                        <div key={j} className="text-[11px] text-slate-300">
                          → <strong className="text-emerald-300">{sc.counter}</strong>: {sc.reason}
                        </div>
                      ))}
                    </div>
                  ))
                )}
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-900 p-4 space-y-2">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-white">
                  <Compass className="h-4 w-4 text-emerald-400" /> Recommended New Openings for Your Style
                </div>
                <div className="space-y-1.5">
                  {data.recommendations.new_openings_for_style.map((op, i) => (
                    <div key={i} className="rounded-lg bg-slate-950 p-2 text-xs">
                      <div className="font-semibold text-sky-300">{op.eco} · {op.name}</div>
                      <div className="font-mono text-[11px] text-slate-400">{op.moves}</div>
                      <div className="text-[11px] text-slate-300 mt-0.5">{op.why}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Openings & Opponents Tables */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
                <div className="mb-2 text-xs font-semibold text-white">Opening Performance</div>
                <div className="max-h-64 overflow-y-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="text-slate-400 border-b border-slate-800">
                      <tr><th className="py-1">Opening</th><th>Color</th><th>G</th><th>Score</th></tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {data.openings.map((o, i) => (
                        <tr key={i}>
                          <td className="py-1.5 pr-2 text-slate-200">{o.eco} {o.name}</td>
                          <td className="capitalize text-slate-400">{o.color}</td>
                          <td>{o.games}</td>
                          <td className={o.score_pct >= 50 ? "text-emerald-400" : "text-red-400"}>{o.score_pct}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
                <div className="mb-2 text-xs font-semibold text-white">Head-to-Head Opponents</div>
                <div className="max-h-64 overflow-y-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="text-slate-400 border-b border-slate-800">
                      <tr><th className="py-1">Opponent</th><th>W-D-L</th><th>Score</th></tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {data.opponents.map((o, i) => (
                        <tr key={i}>
                          <td className="py-1.5 pr-2 text-slate-200">{o.opponent}</td>
                          <td className="text-slate-400">{o.wins}-{o.draws}-{o.losses}</td>
                          <td className={o.score_pct >= 50 ? "text-emerald-400" : "text-red-400"}>{o.score_pct}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </div>

          {/* Right: AI Player Coach */}
          <div className="lg:col-span-4 h-[780px] sticky top-16">
            <AiChatPanel
              title="AI Personal Coach (ML-Grounded)"
              selectedModel={selectedModel}
              onModelMeta={onModelMeta}
              quickPrompts={[
                "Give me a 2-week training plan based on my ML insights",
                "Analyze my time-management leaks and how to fix them",
                "Which opening should I drop or counter first?",
              ]}
              onAsk={(q, history, model_id) =>
                api.aiCoachPlayer({ player_id: Number(playerId), question: q, model_id, history })
              }
            />
          </div>
        </div>
      )}
    </div>
  );
}
