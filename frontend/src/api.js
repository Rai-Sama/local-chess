async function req(path, opts = {}) {
  const res = await fetch(path, {
    headers: opts.body instanceof FormData ? {} : { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      msg = data.detail || data.error || msg;
    } catch {}
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  getSettings: () => req("/api/settings"),
  saveSettings: (body) => req("/api/settings", { method: "PUT", body: JSON.stringify(body) }),
  testEngine: () => req("/api/analysis/engine/test"),
  getOllamaModels: () => req("/api/ai/ollama/models"),

  listPlayers: () => req("/api/players"),
  createPlayer: (display_name, notes = "") =>
    req("/api/players", { method: "POST", body: JSON.stringify({ display_name, notes }) }),
  deletePlayer: (id) => req(`/api/players/${id}`, { method: "DELETE" }),
  addAccount: (playerId, platform, username) =>
    req(`/api/players/${playerId}/accounts`, { method: "POST", body: JSON.stringify({ platform, username }) }),
  removeAccount: (playerId, accountId) =>
    req(`/api/players/${playerId}/accounts/${accountId}`, { method: "DELETE" }),
  syncPlayer: (playerId, max_months = 12, max_lichess_games = 200) =>
    req(`/api/players/${playerId}/sync`, {
      method: "POST",
      body: JSON.stringify({ max_months, max_lichess_games }),
    }),

  listGames: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    ).toString();
    return req(`/api/games${qs ? `?${qs}` : ""}`);
  },
  getGame: (id) => req(`/api/games/${id}`),
  deleteGame: (id) => req(`/api/games/${id}`, { method: "DELETE" }),
  importPgn: (pgn_text, assign_player_id = null, assign_side = "auto") =>
    req("/api/games/import/pgn", {
      method: "POST",
      body: JSON.stringify({ pgn_text, assign_player_id, assign_side }),
    }),
  importPgnFile: (file, assign_player_id = null, assign_side = "auto") => {
    const fd = new FormData();
    fd.append("file", file);
    if (assign_player_id) fd.append("assign_player_id", String(assign_player_id));
    fd.append("assign_side", assign_side);
    return req("/api/games/import/file", { method: "POST", body: fd });
  },

  analyzePosition: (fen, depth = 16, multipv = 3) =>
    req("/api/analysis/position", { method: "POST", body: JSON.stringify({ fen, depth, multipv }) }),
  analyzeGame: (gameId, depth = 14) =>
    req(`/api/analysis/game/${gameId}?depth=${depth}`, { method: "POST" }),
  batchAnalyze: (game_ids, depth = 14) =>
    req("/api/analysis/batch", { method: "POST", body: JSON.stringify({ game_ids, depth }) }),

  exploreOpening: (fen, database = "lichess") =>
    req(`/api/openings/explore?fen=${encodeURIComponent(fen)}&database=${database}`),
  openingCatalog: (q = "") => req(`/api/openings/catalog?q=${encodeURIComponent(q)}`),

  getInsights: (playerId) => req(`/api/insights/${playerId}`),

  aiExplain: (payload) => req("/api/ai/explain", { method: "POST", body: JSON.stringify(payload) }),
  aiCoachPlayer: (payload) => req("/api/ai/coach-player", { method: "POST", body: JSON.stringify(payload) }),
  aiOpeningTutor: (payload) => req("/api/ai/opening-tutor", { method: "POST", body: JSON.stringify(payload) }),
};
