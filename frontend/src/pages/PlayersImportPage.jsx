import React, { useEffect, useState } from "react";
import { UserPlus, Link2, RefreshCw, Upload, Trash2, Play, Pause, Square, Cpu, Search, Loader2, Database } from "lucide-react";
import { api } from "../api";
import CollapsibleCard from "../components/CollapsibleCard";

const PAGE_SIZE = 50;

export default function PlayersImportPage({ onOpenGame, queueStatus, onRefreshQueue }) {
  const [players, setPlayers] = useState([]);
  const [games, setGames] = useState([]);
  const [totalGames, setTotalGames] = useState(0);
  const [page, setPage] = useState(0);

  const [newName, setNewName] = useState("");
  const [newNotes, setNewNotes] = useState("");
  const [acctForms, setAcctForms] = useState({});
  const [syncModes, setSyncModes] = useState({});
  const [syncingId, setSyncingId] = useState(null);
  const [syncMsg, setSyncMsg] = useState("");

  const [pgnText, setPgnText] = useState("");
  const [assignPlayerId, setAssignPlayerId] = useState("");
  const [assignSide, setAssignSide] = useState("auto");
  const [importMsg, setImportMsg] = useState("");

  const [filterPlayerId, setFilterPlayerId] = useState("");
  const [filterAnalyzed, setFilterAnalyzed] = useState("");
  const [searchQ, setSearchQ] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(searchQ.trim()), 250);
    return () => clearTimeout(t);
  }, [searchQ]);

  async function refreshPlayers() {
    const p = await api.listPlayers();
    setPlayers(p);
  }

  async function refreshGames() {
    const gRes = await api.listGames({
      player_id: filterPlayerId || undefined,
      analyzed: filterAnalyzed !== "" ? Number(filterAnalyzed) : undefined,
      search: debouncedSearch || undefined,
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
    });
    setGames(gRes.items || []);
    setTotalGames(gRes.total || 0);
  }

  async function refresh() {
    await Promise.all([refreshPlayers(), refreshGames()]);
  }

  useEffect(() => {
    refreshPlayers().catch(() => {});
  }, []);

  useEffect(() => {
    refreshGames().catch(() => {});
  }, [filterPlayerId, filterAnalyzed, debouncedSearch, page]);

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
    const mode = syncModes[playerId] || "incremental";
    setSyncingId(playerId);
    setSyncMsg(`Syncing (${mode})... This may take a minute on an initial All-Time pull of 2,000+ games.`);
    try {
      const res = await api.syncPlayer(playerId, mode);
      const summary = res.results
        .map((r) =>
          r.error
            ? `${r.platform}:${r.username} ERR: ${r.error}`
            : `${r.platform}:${r.username} [${r.mode}] +${r.imported} new (${r.duplicates} dupes)`
        )
        .join(" | ");
      setSyncMsg(summary + (res.queue_started ? " — Background Stockfish analysis started automatically!" : ""));
      setPage(0);
      refresh();
      if (onRefreshQueue) onRefreshQueue();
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
      setPage(0);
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
      setPage(0);
      refresh();
    } catch (err) {
      setImportMsg(`Error: ${err.message}`);
    }
  }

  async function startQueue(pid = null) {
    await api.queueStart(pid ? Number(pid) : null, null);
    if (onRefreshQueue) onRefreshQueue();
  }

  const totalPages = Math.max(1, Math.ceil(totalGames / PAGE_SIZE));
  const qPct = queueStatus?.total_games
    ? Math.round((queueStatus.analyzed_games / queueStatus.total_games) * 100)
    : 0;

  return (
    <div className="mx-auto max-w-[1520px] space-y-4 p-4">
      {/* Background Stockfish Queue Control Card */}
      <CollapsibleCard
        title="Background Stockfish Analysis Queue (Balanced Depth 12)"
        icon={Cpu}
        iconClass="text-emerald-400"
        badge={
          queueStatus
            ? `${queueStatus.analyzed_games}/${queueStatus.total_games} analyzed (${qPct}%)`
            : "Idle"
        }
        defaultOpen={true}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1 text-xs text-slate-300">
            <p>
              Runs newest games first at <strong>Depth 12</strong> (capped at half your CPU cores so your laptop stays cool).
              Unlocks full accuracy, ACPL, blunder counts, and time-trouble insights across all synced games.
            </p>
            {queueStatus?.current_game && (
              <p className="text-emerald-300">
                Currently analyzing #{queueStatus.current_game.id}: {queueStatus.current_game.white_name} vs {queueStatus.current_game.black_name}
                {queueStatus.avg_sec_per_game ? ` (~${queueStatus.avg_sec_per_game}s/game)` : ""}
              </p>
            )}
            {queueStatus?.last_error && <p className="text-red-400">Last error: {queueStatus.last_error}</p>}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {!queueStatus?.running ? (
              <button
                onClick={() => startQueue(filterPlayerId || null)}
                disabled={queueStatus?.remaining_unanalyzed === 0}
                className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-emerald-500 disabled:opacity-40"
              >
                <Play className="h-3.5 w-3.5" />
                Analyze {queueStatus?.remaining_unanalyzed || 0} Unanalyzed Games
              </button>
            ) : queueStatus.paused ? (
              <button
                onClick={() => api.queueResume().then(onRefreshQueue)}
                className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-emerald-500"
              >
                <Play className="h-3.5 w-3.5" /> Resume
              </button>
            ) : (
              <button
                onClick={() => api.queuePause().then(onRefreshQueue)}
                className="flex items-center gap-1.5 rounded-lg bg-amber-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-amber-500"
              >
                <Pause className="h-3.5 w-3.5" /> Pause
              </button>
            )}
            {queueStatus?.running && (
              <button
                onClick={() => api.queueStop().then(onRefreshQueue)}
                className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs text-red-300 hover:bg-slate-700"
              >
                <Square className="h-3.5 w-3.5" /> Stop
              </button>
            )}
          </div>
        </div>
        {queueStatus && queueStatus.total_games > 0 && (
          <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-slate-800">
            <div className="h-full bg-emerald-500 transition-all duration-500" style={{ width: `${qPct}%` }} />
          </div>
        )}
      </CollapsibleCard>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Players & Multi-Account Sync */}
        <CollapsibleCard
          title="Players & Multi-Account Sync"
          icon={UserPlus}
          iconClass="text-emerald-400"
          badge={`${players.length} players`}
          defaultOpen={true}
        >
          <div className="space-y-3">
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
                className="w-36 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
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
                const mode = syncModes[p.id] || "incremental";
                return (
                  <div key={p.id} className="rounded-lg border border-slate-800 bg-slate-950 p-3 space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-semibold text-sm text-white">{p.display_name}</span>
                        <span className="ml-2 text-xs text-slate-400">
                          {p.game_count} games ({p.analyzed_count} analyzed)
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <select
                          value={mode}
                          onChange={(e) => setSyncModes((prev) => ({ ...prev, [p.id]: e.target.value }))}
                          className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-[11px] text-slate-200"
                        >
                          <option value="incremental">Smart (Since Last Game)</option>
                          <option value="all_time">All-Time History</option>
                          <option value="recent_3m">Recent 3 Months</option>
                          <option value="recent_12m">Recent 12 Months</option>
                        </select>
                        <button
                          onClick={() => handleSync(p.id)}
                          disabled={syncingId === p.id || p.accounts.length === 0}
                          className="flex items-center gap-1 rounded-md bg-sky-600 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-sky-500 disabled:opacity-40"
                        >
                          {syncingId === p.id ? <Loader2 className="h-3 w-3 animate-spin" /> : <RefreshCw className="h-3 w-3" />}
                          Sync
                        </button>
                        <button
                          onClick={() => { if (window.confirm(`Delete player "${p.display_name}" and unlink their accounts?`)) api.deletePlayer(p.id).then(refresh); }}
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

                    <div className="flex gap-1.5">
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
        </CollapsibleCard>

        {/* PGN Import (Collapsible) */}
        <CollapsibleCard
          title="Manual PGN Import (Paste or .pgn File)"
          icon={Upload}
          iconClass="text-sky-400"
          defaultOpen={false}
        >
          <div className="space-y-3">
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
              rows={7}
              placeholder="Paste one or more PGNs here..."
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
        </CollapsibleCard>
      </div>

      {/* Stored Local Games Table (Paginated) */}
      <CollapsibleCard
        title="Stored Local Games"
        icon={Database}
        iconClass="text-sky-400"
        badge={`${totalGames.toLocaleString()} total`}
        defaultOpen={true}
      >
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={filterPlayerId}
              onChange={(e) => { setFilterPlayerId(e.target.value); setPage(0); }}
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs"
            >
              <option value="">All Players</option>
              {players.map((p) => <option key={p.id} value={p.id}>{p.display_name}</option>)}
            </select>
            <select
              value={filterAnalyzed}
              onChange={(e) => { setFilterAnalyzed(e.target.value); setPage(0); }}
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs"
            >
              <option value="">All Statuses</option>
              <option value="1">Analyzed Only</option>
              <option value="0">Unanalyzed Only</option>
              <option value="-1">Failed / Skipped Only</option>
            </select>
            <div className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5">
              <Search className="h-3.5 w-3.5 text-slate-400" />
              <input
                value={searchQ}
                onChange={(e) => { setSearchQ(e.target.value); setPage(0); }}
                placeholder="Search player, opening, ECO..."
                className="bg-transparent text-xs text-white outline-none w-48"
              />
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs text-slate-400">
            <span>
              Showing {totalGames === 0 ? 0 : page * PAGE_SIZE + 1}–{Math.min((page + 1) * PAGE_SIZE, totalGames)} of {totalGames.toLocaleString()}
            </span>
            <button
              onClick={() => setPage((p) => Math.max(0, p - 1))}
              disabled={page === 0}
              className="rounded border border-slate-700 px-2 py-1 hover:bg-slate-800 disabled:opacity-40"
            >
              Prev
            </button>
            <button
              onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
              disabled={page + 1 >= totalPages}
              className="rounded border border-slate-700 px-2 py-1 hover:bg-slate-800 disabled:opacity-40"
            >
              Next
            </button>
          </div>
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
                    {g.analyzed === 1 ? (
                      <span className="text-emerald-400">{g.white_accuracy ?? "-"}% / {g.black_accuracy ?? "-"}%</span>
                    ) : g.analyzed === -1 ? (
                      <span className="rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] font-medium text-amber-300">Skipped / Variant</span>
                    ) : (
                      <span className="text-slate-500">Queued / Unanalyzed</span>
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
                      onClick={() => { if (window.confirm(`Delete game #${g.id} (${g.white_name} vs ${g.black_name}) permanently?`)) api.deleteGame(g.id).then(refresh); }}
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
      </CollapsibleCard>
    </div>
  );
}
