import React, { useEffect, useState } from "react";
import { UserPlus, Link2, RefreshCw, Upload, Trash2, Play, Loader2 } from "lucide-react";
import { api } from "../api";

export default function PlayersImportPage({ onOpenGame }) {
  const [players, setPlayers] = useState([]);
  const [games, setGames] = useState([]);
  const [newName, setNewName] = useState("");
  const [newNotes, setNewNotes] = useState("");

  const [acctForms, setAcctForms] = useState({});
  const [syncingId, setSyncingId] = useState(null);
  const [syncMsg, setSyncMsg] = useState("");

  const [pgnText, setPgnText] = useState("");
  const [assignPlayerId, setAssignPlayerId] = useState("");
  const [assignSide, setAssignSide] = useState("auto");
  const [importMsg, setImportMsg] = useState("");

  const [filterPlayerId, setFilterPlayerId] = useState("");
  const [batchLoading, setBatchLoading] = useState(false);

  async function refresh() {
    const [p, g] = await Promise.all([
      api.listPlayers(),
      api.listGames({ player_id: filterPlayerId || undefined, limit: 150 }),
    ]);
    setPlayers(p);
    setGames(g);
  }

  useEffect(() => { refresh().catch(() => {}); }, [filterPlayerId]);

  async function handleCreatePlayer(e) {
    e.preventDefault();
    if (!newName.trim()) return;
    await api.createPlayer(newName.trim(), newNotes.trim());
    setNewName("");
    setNewNotes("");
    refresh();
  }

  async function handleAddAccount(playerId) {
    const f = acctForms[playerId] || { platform: "chesscom", username: "" };
    if (!f.username?.trim()) return;
    await api.addAccount(playerId, f.platform || "chesscom", f.username.trim());
    setAcctForms((prev) => ({ ...prev, [playerId]: { platform: f.platform || "chesscom", username: "" } }));
    refresh();
  }

  async function handleSync(playerId) {
    setSyncingId(playerId);
    setSyncMsg("");
    try {
      const res = await api.syncPlayer(playerId, 12, 200);
      const summary = res.results
        .map((r) => (r.error ? `${r.platform}:${r.username} ERR: ${r.error}` : `${r.platform}:${r.username} +${r.imported} new (${r.duplicates} dupes)`))
        .join(" | ");
      setSyncMsg(summary);
      refresh();
    } catch (err) {
      setSyncMsg(`Sync error: ${err.message}`);
    } finally {
      setSyncingId(null);
    }
  }

  async function handleImportPgn() {
    if (!pgnText.trim()) return;
    setImportMsg("Importing...");
    try {
      const res = await api.importPgn(pgnText, assignPlayerId ? Number(assignPlayerId) : null, assignSide);
      setImportMsg(`Imported ${res.imported} game(s), skipped ${res.duplicates} duplicate(s).`);
      setPgnText("");
      refresh();
    } catch (err) {
      setImportMsg(`Error: ${err.message}`);
    }
  }

  async function handleFileUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setImportMsg("Uploading PGN file...");
    try {
      const res = await api.importPgnFile(file, assignPlayerId ? Number(assignPlayerId) : null, assignSide);
      setImportMsg(`Imported ${res.imported} game(s) from ${file.name} (${res.duplicates} dupes).`);
      refresh();
    } catch (err) {
      setImportMsg(`Error: ${err.message}`);
    }
  }

  async function handleBatchAnalyze() {
    const unanalyzed = games.filter((g) => !g.analyzed).slice(0, 10).map((g) => g.id);
    if (unanalyzed.length === 0) return;
    setBatchLoading(true);
    try {
      await api.batchAnalyze(unanalyzed, 14);
      refresh();
    } finally {
      setBatchLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-[1500px] space-y-6 p-4">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Player Manager & Multi-Account Sync */}
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-4 space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <UserPlus className="h-4 w-4 text-emerald-400" /> Players & Multi-Account Mapping
          </div>
          <p className="text-xs text-slate-400">
            Map multiple Chess.com and Lichess usernames to a single player profile for unified insights.
          </p>

          <form onSubmit={handleCreatePlayer} className="flex flex-wrap gap-2">
            <input
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Player Name (e.g., Anshuman)"
              className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            />
            <input
              value={newNotes}
              onChange={(e) => setNewNotes(e.target.value)}
              placeholder="Notes (optional)"
              className="w-40 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            />
            <button type="submit" className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500">
              Add Player
            </button>
          </form>

          {syncMsg && (
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/40 p-2.5 text-xs text-emerald-200">
              {syncMsg}
            </div>
          )}

          <div className="space-y-3 max-h-[380px] overflow-y-auto pr-1">
            {players.map((p) => {
              const f = acctForms[p.id] || { platform: "chesscom", username: "" };
              return (
                <div key={p.id} className="rounded-lg border border-slate-800 bg-slate-950 p-3 space-y-2">
                  <div className="flex items-center justify-between">
                    <div>
                      <span className="font-semibold text-sm text-white">{p.display_name}</span>
                      <span className="ml-2 text-xs text-slate-400">({p.game_count} games)</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => handleSync(p.id)}
                        disabled={syncingId === p.id || p.accounts.length === 0}
                        className="flex items-center gap-1 rounded-md bg-sky-600 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-sky-500 disabled:opacity-40"
                      >
                        {syncingId === p.id ? <Loader2 className="h-3 w-3 animate-spin" /> : <RefreshCw className="h-3 w-3" />}
                        Sync Accounts
                      </button>
                      <button
                        onClick={() => api.deletePlayer(p.id).then(refresh)}
                        className="rounded p-1 text-slate-500 hover:bg-slate-800 hover:text-red-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {p.accounts.map((a) => (
                      <span key={a.id} className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-slate-900 px-2.5 py-0.5 text-[11px] text-slate-200">
                        <span className="uppercase text-[10px] font-bold text-emerald-400">{a.platform}</span>
                        {a.username}
                        <button onClick={() => api.removeAccount(p.id, a.id).then(refresh)} className="text-slate-500 hover:text-red-400">×</button>
                      </span>
                    ))}
                  </div>

                  <div className="flex gap-1.5 pt-1">
                    <select
                      value={f.platform}
                      onChange={(e) => setAcctForms((prev) => ({ ...prev, [p.id]: { ...f, platform: e.target.value } }))}
                      className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs"
                    >
                      <option value="chesscom">Chess.com</option>
                      <option value="lichess">Lichess</option>
                      <option value="otb">OTB</option>
                    </select>
                    <input
                      value={f.username}
                      onChange={(e) => setAcctForms((prev) => ({ ...prev, [p.id]: { ...f, username: e.target.value } }))}
                      placeholder="Link username..."
                      className="flex-1 rounded border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-white"
                    />
                    <button
                      onClick={() => handleAddAccount(p.id)}
                      className="flex items-center gap-1 rounded bg-slate-800 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-700"
                    >
                      <Link2 className="h-3 w-3" /> Link
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* PGN Import Box */}
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-4 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <Upload className="h-4 w-4 text-sky-400" /> Import Games (PGN Paste or File)
          </div>
          <div className="grid grid-cols-2 gap-2">
            <select
              value={assignPlayerId}
              onChange={(e) => setAssignPlayerId(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100"
            >
              <option value="">Auto-match player by username</option>
              {players.map((p) => <option key={p.id} value={p.id}>Assign to: {p.display_name}</option>)}
            </select>
            <select
              value={assignSide}
              onChange={(e) => setAssignSide(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100"
            >
              <option value="auto">Side: Auto-detect</option>
              <option value="white">Player is White</option>
              <option value="black">Player is Black</option>
            </select>
          </div>
          <textarea
            value={pgnText}
            onChange={(e) => setPgnText(e.target.value)}
            rows={9}
            placeholder="Paste one or more PGNs here (Chess.com / Lichess PGNs with [%clk ...] tags enable time-management insights)..."
            className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 font-mono text-xs text-slate-200"
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label className="cursor-pointer rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-700">
              Upload .pgn File
              <input type="file" accept=".pgn,.txt" onChange={handleFileUpload} className="hidden" />
            </label>
            <button
              onClick={handleImportPgn}
              className="rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-emerald-500"
            >
              Import PGN Text
            </button>
          </div>
          {importMsg && <div className="text-xs text-emerald-300">{importMsg}</div>}
        </div>
      </div>

      {/* Stored Games Table */}
      <div className="rounded-xl border border-slate-800 bg-slate-900 p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-3">
            <h3 className="text-sm font-semibold text-white">Stored Local Games ({games.length})</h3>
            <select
              value={filterPlayerId}
              onChange={(e) => setFilterPlayerId(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs"
            >
              <option value="">All Players</option>
              {players.map((p) => <option key={p.id} value={p.id}>{p.display_name}</option>)}
            </select>
          </div>
          <button
            onClick={handleBatchAnalyze}
            disabled={batchLoading}
            className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
          >
            {batchLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
            Batch Analyze Next 10 Unanalyzed (Stockfish)
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2 pr-3">Date</th>
                <th className="py-2 pr-3">White</th>
                <th className="py-2 pr-3">Black</th>
                <th className="py-2 pr-3">Res</th>
                <th className="py-2 pr-3">Opening</th>
                <th className="py-2 pr-3">TC</th>
                <th className="py-2 pr-3">Accuracy</th>
                <th className="py-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {games.map((g) => (
                <tr key={g.id} className="hover:bg-slate-800/40">
                  <td className="py-2 pr-3 text-slate-400">{g.date_played}</td>
                  <td className="py-2 pr-3 font-medium text-white">{g.white_name}</td>
                  <td className="py-2 pr-3 font-medium text-white">{g.black_name}</td>
                  <td className="py-2 pr-3 font-mono">{g.result}</td>
                  <td className="py-2 pr-3 text-sky-300">{g.eco} {g.opening_name}</td>
                  <td className="py-2 pr-3 text-slate-400">{g.time_class}</td>
                  <td className="py-2 pr-3">
                    {g.analyzed ? (
                      <span className="text-emerald-400">{g.white_accuracy}% / {g.black_accuracy}%</span>
                    ) : (
                      <span className="text-slate-500">Unanalyzed</span>
                    )}
                  </td>
                  <td className="py-2 text-right space-x-2">
                    <button
                      onClick={() => onOpenGame(g.id)}
                      className="rounded bg-slate-800 px-2.5 py-1 text-[11px] text-emerald-300 hover:bg-slate-700"
                    >
                      Open
                    </button>
                    <button
                      onClick={() => api.deleteGame(g.id).then(refresh)}
                      className="rounded p-1 text-slate-500 hover:text-red-400"
                    >
                      <Trash2 className="h-3.5 w-3.5 inline" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
