import React, { useEffect, useState } from "react";
import { Save, Cpu, Key, ArrowUp, ArrowDown, RefreshCw, Sparkles } from "lucide-react";
import { api } from "../api";
import CollapsibleCard from "../components/CollapsibleCard";

export default function SettingsPage({ onSettingsChanged }) {
  const [cfg, setCfg] = useState(null);
  const [loadErr, setLoadErr] = useState("");
  const [sfStatus, setSfStatus] = useState(null);
  const [ollamaModels, setOllamaModels] = useState([]);
  const [savedMsg, setSavedMsg] = useState("");

  function fetchCfg() {
    setLoadErr("");
    api.getSettings().then(setCfg).catch((err) => setLoadErr(err.message || "Failed to load settings"));
  }

  useEffect(() => {
    fetchCfg();
  }, []);

  async function save() {
    const updated = await api.saveSettings(cfg);
    setCfg(updated);
    if (onSettingsChanged) onSettingsChanged(updated);
    setSavedMsg("Settings saved locally!");
    setTimeout(() => setSavedMsg(""), 2500);
  }

  async function testSf() {
    await save();
    const res = await api.testEngine();
    setSfStatus(res);
  }

  async function detectOllama() {
    const res = await api.getOllamaModels();
    setOllamaModels(res.models || []);
  }

  function addOllamaToFleet(modelName) {
    const id = `ollama:${modelName}`;
    if (cfg.fleet.some((f) => f.id === id)) return;
    setCfg({
      ...cfg,
      fleet: [
        ...cfg.fleet,
        { id, provider: "ollama", model: modelName, label: `Ollama Local: ${modelName}`, tier: "local", enabled: true },
      ],
    });
  }

  function moveFleet(idx, dir) {
    const next = [...cfg.fleet];
    const target = idx + dir;
    if (target < 0 || target >= next.length) return;
    [next[idx], next[target]] = [next[target], next[idx]];
    setCfg({ ...cfg, fleet: next });
  }

  if (loadErr) return (
    <div className="mx-auto max-w-2xl p-6">
      <div className="rounded-xl border border-red-500/40 bg-red-950/40 p-4 text-sm text-red-200 space-y-2">
        <div>Could not load settings: {loadErr}</div>
        <button onClick={fetchCfg} className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs text-white hover:bg-slate-700">Retry</button>
      </div>
    </div>
  );
  if (!cfg) return <div className="p-6 text-sm text-slate-400">Loading settings...</div>;

  return (
    <div className="mx-auto max-w-4xl space-y-4 p-4">
      <CollapsibleCard
        title="Local Stockfish Engine & Background Queue"
        icon={Cpu}
        iconClass="text-emerald-400"
        defaultOpen={true}
        headerRight={
          <button onClick={testSf} className="rounded-lg bg-slate-800 px-3 py-1 text-xs text-emerald-300 hover:bg-slate-700">
            Test Stockfish
          </button>
        }
      >
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 text-xs">
          <label className="space-y-1">
            <span className="text-slate-400">Stockfish Binary Path</span>
            <input
              value={cfg.stockfish_path || ""}
              onChange={(e) => setCfg({ ...cfg, stockfish_path: e.target.value })}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white"
            />
          </label>
          <label className="space-y-1">
            <span className="text-slate-400">Optional Polyglot Book (.bin) Path</span>
            <input
              value={cfg.polyglot_book_path || ""}
              onChange={(e) => setCfg({ ...cfg, polyglot_book_path: e.target.value })}
              placeholder="/path/to/book.bin (optional)"
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white"
            />
          </label>
          <label className="space-y-1">
            <span className="text-slate-400">Background Queue Depth (Balanced = 12)</span>
            <input
              type="number"
              min={8}
              max={18}
              value={cfg.stockfish_bg_depth ?? 12}
              onChange={(e) => setCfg({ ...cfg, stockfish_bg_depth: Number(e.target.value) })}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white"
            />
          </label>
          <label className="space-y-1">
            <span className="text-slate-400">Threads (Interactive Analysis)</span>
            <input
              type="number"
              value={cfg.stockfish_threads}
              onChange={(e) => setCfg({ ...cfg, stockfish_threads: Number(e.target.value) })}
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white"
            />
          </label>
        </div>

        <label className="mt-3 flex items-center gap-2 text-xs text-slate-200 cursor-pointer">
          <input
            type="checkbox"
            checked={cfg.auto_analyze_on_sync !== false}
            onChange={(e) => setCfg({ ...cfg, auto_analyze_on_sync: e.target.checked })}
          />
          Automatically start background Stockfish analysis whenever accounts are synced
        </label>

        {sfStatus && (
          <div className={`mt-3 rounded-lg p-2.5 text-xs ${sfStatus.ok ? "bg-emerald-950/40 text-emerald-300" : "bg-red-950/40 text-red-300"}`}>
            {sfStatus.ok ? `Connected: ${sfStatus.name} (${sfStatus.path})` : `Error: ${sfStatus.error}`}
          </div>
        )}
      </CollapsibleCard>

      <CollapsibleCard title="API Keys (Cloud AI Fleet + Lichess Explorer) & Ollama" icon={Key} iconClass="text-amber-400" defaultOpen={true}>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 text-xs">
          <label className="space-y-1">
            <span className="text-slate-400">Google AI Studio (Gemini) API Key</span>
            <input
              type="password"
              value={cfg.api_keys?.gemini || ""}
              onChange={(e) => setCfg({ ...cfg, api_keys: { ...cfg.api_keys, gemini: e.target.value } })}
              placeholder="AIza..."
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white"
            />
          </label>
          <label className="space-y-1">
            <span className="text-slate-400">Groq API Key</span>
            <input
              type="password"
              value={cfg.api_keys?.groq || ""}
              onChange={(e) => setCfg({ ...cfg, api_keys: { ...cfg.api_keys, groq: e.target.value } })}
              placeholder="gsk_..."
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white"
            />
          </label>
          <label className="space-y-1">
            <span className="text-slate-400">OpenRouter API Key</span>
            <input
              type="password"
              value={cfg.api_keys?.openrouter || ""}
              onChange={(e) => setCfg({ ...cfg, api_keys: { ...cfg.api_keys, openrouter: e.target.value } })}
              placeholder="sk-or-..."
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white"
            />
          </label>
          <label className="space-y-1">
            <span className="text-slate-400">Lichess API Token (for Live Opening Explorer win rates)</span>
            <input
              type="password"
              value={cfg.api_keys?.lichess || ""}
              onChange={(e) => setCfg({ ...cfg, api_keys: { ...cfg.api_keys, lichess: e.target.value } })}
              placeholder="lip_... (optional, free on lichess.org)"
              className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white"
            />
          </label>
          <label className="space-y-1 sm:col-span-2">
            <span className="text-slate-400">Local Ollama URL (Last Fallback)</span>
            <div className="flex gap-1.5">
              <input
                value={cfg.ollama_base_url || "http://localhost:11434"}
                onChange={(e) => setCfg({ ...cfg, ollama_base_url: e.target.value })}
                className="flex-1 rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white"
              />
              <button onClick={detectOllama} className="rounded bg-slate-800 px-3 py-1 hover:bg-slate-700" title="Detect local Ollama models">
                <RefreshCw className="h-3.5 w-3.5" />
              </button>
            </div>
          </label>
        </div>

        {ollamaModels.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs">
            <span className="text-slate-400">Detected local Ollama models:</span>
            {ollamaModels.map((m) => (
              <button
                key={m}
                onClick={() => addOllamaToFleet(m)}
                className="rounded-full border border-emerald-500/40 bg-emerald-950/40 px-2.5 py-0.5 text-[11px] text-emerald-300 hover:bg-emerald-900/50"
              >
                + Add {m}
              </button>
            ))}
          </div>
        )}
      </CollapsibleCard>

      <CollapsibleCard title="AI Model Fleet Fallback Order" icon={Sparkles} iconClass="text-amber-400" defaultOpen={false}>
        <div className="space-y-1.5">
          {cfg.fleet.map((m, idx) => (
            <div key={m.id} className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs">
              <div className="flex items-center gap-2.5">
                <input
                  type="checkbox"
                  checked={m.enabled !== false}
                  onChange={(e) => {
                    const next = [...cfg.fleet];
                    next[idx] = { ...m, enabled: e.target.checked };
                    setCfg({ ...cfg, fleet: next });
                  }}
                />
                <span className="text-slate-500 font-mono w-5">#{idx + 1}</span>
                <span className="font-medium text-white">{m.label}</span>
                <span className="font-mono text-[11px] text-slate-400">({m.provider}:{m.model})</span>
              </div>
              <div className="flex gap-1">
                <button onClick={() => moveFleet(idx, -1)} className="rounded p-1 hover:bg-slate-800"><ArrowUp className="h-3.5 w-3.5" /></button>
                <button onClick={() => moveFleet(idx, 1)} className="rounded p-1 hover:bg-slate-800"><ArrowDown className="h-3.5 w-3.5" /></button>
              </div>
            </div>
          ))}
        </div>
      </CollapsibleCard>

      <div className="flex items-center gap-3">
        <button onClick={save} className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-5 py-2 text-xs font-semibold text-white hover:bg-emerald-500">
          <Save className="h-4 w-4" /> Save Settings
        </button>
        {savedMsg && <span className="text-xs text-emerald-400">{savedMsg}</span>}
      </div>
    </div>
  );
}
