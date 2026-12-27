import React from "react";
import { Cpu, Users, BarChart3, BookOpen, Settings, Sparkles } from "lucide-react";

const TABS = [
  { id: "analyze", label: "Game Analysis", icon: Cpu },
  { id: "players", label: "Players & Import", icon: Users },
  { id: "insights", label: "Player Insights", icon: BarChart3 },
  { id: "openings", label: "Opening Explorer", icon: BookOpen },
  { id: "settings", label: "Settings", icon: Settings },
];

export default function Navbar({
  activeTab,
  setActiveTab,
  fleet,
  selectedModel,
  onSelectModel,
  lastModelMeta,
}) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-800 bg-slate-900/95 backdrop-blur">
      <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-3 px-4 py-2.5">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-600 font-bold text-white shadow">
            ♞
          </div>
          <div>
            <h1 className="text-sm font-bold tracking-tight text-white">Local Chess Coach</h1>
            <p className="text-[11px] text-slate-400">Stockfish 19 · ML Insights · MCP AI Fleet</p>
          </div>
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

        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1">
            <Sparkles className="h-3.5 w-3.5 text-amber-400" />
            <span className="text-[11px] text-slate-400">Model:</span>
            <select
              value={selectedModel}
              onChange={(e) => onSelectModel(e.target.value)}
              className="bg-transparent text-xs font-medium text-slate-100 outline-none"
              title="Switch AI model or use automatic fleet fallback"
            >
              <option value="auto" className="bg-slate-900">
                Auto (Fleet Fallback)
              </option>
              {(fleet || []).map((m) => (
                <option key={m.id} value={m.id} className="bg-slate-900">
                  {m.label}
                </option>
              ))}
            </select>
          </div>
          {lastModelMeta && (
            <span
              className={`hidden items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium xl:inline-flex ${
                lastModelMeta.was_fallback
                  ? "border border-amber-500/40 bg-amber-500/10 text-amber-300"
                  : "border border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
              }`}
              title={`Last answered by ${lastModelMeta.provider}:${lastModelMeta.model} (${lastModelMeta.latency_ms}ms)`}
            >
              {lastModelMeta.was_fallback ? "Fallback: " : "Active: "}
              {lastModelMeta.model}
            </span>
          )}
        </div>
      </div>
    </header>
  );
}
