import React from "react";
import { Cpu, Users, BarChart3, BookOpen, Settings, Sparkles, Pause, Play, Square, MessageSquare } from "lucide-react";

const TABS = [
  { id: "analyze", label: "Analysis", icon: Cpu },
  { id: "players", label: "Players & Import", icon: Users },
  { id: "insights", label: "Insights", icon: BarChart3 },
  { id: "openings", label: "Openings", icon: BookOpen },
  { id: "settings", label: "Settings", icon: Settings },
];

function fmtEta(sec) {
  if (sec == null) return "";
  if (sec < 60) return `${sec}s`;
  const m = Math.floor(sec / 60);
  if (m < 60) return `${m}m`;
  return `${Math.floor(m / 60)}h ${m % 60}m`;
}

export default function Navbar({
  activeTab,
  setActiveTab,
  fleet,
  selectedModel,
  onSelectModel,
  lastModelMeta,
  queueStatus,
  onQueuePause,
  onQueueResume,
  onQueueStop,
  onOpenCoach,
  canOpenCoach,
}) {
  const showQueue = queueStatus && (queueStatus.running || queueStatus.paused);
  const pct = queueStatus?.total_games
    ? Math.round((queueStatus.analyzed_games / queueStatus.total_games) * 100)
    : 0;

  return (
    <header className="sticky top-0 z-30 border-b border-slate-800 bg-slate-900/95 backdrop-blur">
      <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-3 px-4 py-2.5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-600 font-bold text-white shadow">
            ♞
          </div>
          <span className="text-sm font-bold tracking-tight text-white">Local Chess Coach</span>
        </div>

        <nav className="flex flex-wrap items-center gap-1">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? "bg-emerald-600 text-white shadow-sm"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </nav>

        <div className="flex flex-wrap items-center gap-2">
          {showQueue && (
            <div className="flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-950/40 px-2.5 py-1 text-[11px] text-emerald-200">
              <Cpu className={`h-3.5 w-3.5 text-emerald-400 ${queueStatus.paused ? "" : "animate-pulse"}`} />
              <span>
                SF d={queueStatus.depth}: {queueStatus.analyzed_games}/{queueStatus.total_games} ({pct}%)
                {queueStatus.eta_seconds ? ` · ETA ${fmtEta(queueStatus.eta_seconds)}` : ""}
              </span>
              {queueStatus.paused ? (
                <button onClick={onQueueResume} className="rounded bg-emerald-600 p-0.5 text-white hover:bg-emerald-500" title="Resume">
                  <Play className="h-3 w-3" />
                </button>
              ) : (
                <button onClick={onQueuePause} className="rounded bg-slate-800 p-0.5 text-amber-300 hover:bg-slate-700" title="Pause">
                  <Pause className="h-3 w-3" />
                </button>
              )}
              <button onClick={onQueueStop} className="rounded bg-slate-800 p-0.5 text-red-400 hover:bg-slate-700" title="Stop">
                <Square className="h-3 w-3" />
              </button>
            </div>
          )}

          <div className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1">
            <Sparkles className="h-3.5 w-3.5 text-amber-400" />
            <select
              value={selectedModel}
              onChange={(e) => onSelectModel(e.target.value)}
              className="bg-transparent text-xs font-medium text-slate-100 outline-none max-w-[180px]"
              title="Switch AI model or use automatic fleet fallback"
            >
              <option value="auto" className="bg-slate-900">Auto (Fleet Fallback)</option>
              {(fleet || []).map((m) => (
                <option key={m.id} value={m.id} className="bg-slate-900">{m.label}</option>
              ))}
            </select>
          </div>

          {canOpenCoach && (
            <button
              onClick={onOpenCoach}
              className="flex items-center gap-1.5 rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-amber-400 shadow-sm"
            >
              <MessageSquare className="h-3.5 w-3.5" />
              Ask AI Coach
            </button>
          )}

          {lastModelMeta && (
            <span
              className={`hidden items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium 2xl:inline-flex ${
                lastModelMeta.was_fallback
                  ? "border border-amber-500/40 bg-amber-500/10 text-amber-300"
                  : "border border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
              }`}
            >
              {lastModelMeta.model}
            </span>
          )}
        </div>
      </div>
    </header>
  );
}
