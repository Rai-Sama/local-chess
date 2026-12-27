import React, { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Send, Sparkles, Wrench, Loader2, Maximize2, Minimize2, Trash2, AlertTriangle } from "lucide-react";

export default function AiChatPanel({
  title = "AI Chess Coach",
  quickPrompts = [],
  onAsk,
  selectedModel,
  onModelMeta,
}) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState(false);
  const [openFallbackIdx, setOpenFallbackIdx] = useState(null);

  async function send(text) {
    const q = (text ?? input).trim();
    if (!q || loading) return;
    setInput("");
    setError("");
    const nextHist = [...messages, { role: "user", content: q }];
    setMessages(nextHist);
    setLoading(true);
    try {
      const historyForApi = nextHist.slice(-6, -1).map((m) => ({ role: m.role, content: m.content }));
      const res = await onAsk(q, historyForApi, selectedModel);
      if (onModelMeta) onModelMeta(res);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.text,
          meta: {
            provider: res.provider,
            model: res.model,
            label: res.label,
            was_fallback: res.was_fallback,
            fallback_attempts: res.fallback_attempts || [],
            latency_ms: res.latency_ms,
            tools_used: res.tools_used || [],
          },
        },
      ]);
    } catch (err) {
      setError(err.message || "AI request failed");
    } finally {
      setLoading(false);
    }
  }

  const containerCls = expanded
    ? "fixed inset-y-4 right-4 z-50 flex w-[min(92vw,780px)] flex-col rounded-2xl border border-emerald-500/40 bg-slate-900 shadow-2xl"
    : "flex h-full min-h-[540px] flex-col rounded-xl border border-slate-800 bg-slate-900";

  return (
    <>
      {expanded && (
        <div
          onClick={() => setExpanded(false)}
          className="fixed inset-0 z-40 bg-black/60 backdrop-blur-xs"
        />
      )}
      <div className={containerCls}>
        <div className="flex items-center justify-between gap-2 border-b border-slate-800 px-3.5 py-2.5">
          <div className="flex items-center gap-2 min-w-0">
            <Sparkles className="h-4 w-4 shrink-0 text-amber-400" />
            <h3 className="truncate text-sm font-semibold text-white">{title}</h3>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <span className="hidden sm:inline text-[11px] text-slate-400">
              {selectedModel === "auto" ? "Fleet Auto" : selectedModel}
            </span>
            {messages.length > 0 && (
              <button
                onClick={() => setMessages([])}
                className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-200"
                title="Clear chat"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            )}
            <button
              onClick={() => setExpanded((e) => !e)}
              className="flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2 py-1 text-[11px] text-slate-200 hover:bg-slate-700"
              title={expanded ? "Dock panel" : "Expand wide reading mode"}
            >
              {expanded ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
              <span>{expanded ? "Dock" : "Wide"}</span>
            </button>
          </div>
        </div>

        {quickPrompts.length > 0 && (
          <div className="flex flex-wrap gap-1.5 border-b border-slate-800/80 px-3 py-2">
            {quickPrompts.map((qp) => (
              <button
                key={qp}
                onClick={() => send(qp)}
                disabled={loading}
                className="rounded-md border border-slate-700 bg-slate-800/70 px-2.5 py-1 text-[11px] text-slate-200 hover:border-emerald-500/60 hover:bg-slate-800 disabled:opacity-50"
              >
                {qp}
              </button>
            ))}
          </div>
        )}

        <div className="flex-1 space-y-3 overflow-y-auto p-3.5 text-[13px]">
          {messages.length === 0 && (
            <p className="text-xs text-slate-500 leading-relaxed">
              Click a quick prompt above or ask anything. Use the <strong>Wide</strong> button in the top-right for spacious reading mode. Every reply is grounded in local Stockfish 19, hybrid opening theory, and ML insights.
            </p>
          )}
          {messages.map((m, idx) => (
            <div
              key={idx}
              className={`rounded-xl p-3.5 ${
                m.role === "user"
                  ? "ml-6 bg-emerald-900/35 border border-emerald-700/40 text-emerald-50"
                  : "bg-slate-950 border border-slate-800 text-slate-200"
              }`}
            >
              {m.meta && (
                <div className="mb-2.5 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        m.meta.was_fallback
                          ? "bg-amber-500/20 text-amber-300 border border-amber-500/40"
                          : "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                      }`}
                    >
                      {m.meta.was_fallback ? "Fallback · " : ""}
                      {m.meta.provider} / {m.meta.model} ({(m.meta.latency_ms / 1000).toFixed(1)}s)
                    </span>
                    {m.meta.was_fallback && m.meta.fallback_attempts?.length > 0 && (
                      <button
                        onClick={() => setOpenFallbackIdx(openFallbackIdx === idx ? null : idx)}
                        className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-950/40 px-2 py-0.5 text-[10px] text-amber-300 hover:bg-amber-900/40"
                      >
                        <AlertTriangle className="h-2.5 w-2.5" />
                        Why fallback?
                      </button>
                    )}
                    {m.meta.tools_used.map((t) => (
                      <span
                        key={t}
                        className="inline-flex items-center gap-1 rounded-full bg-slate-800 px-2 py-0.5 text-[10px] text-slate-400"
                      >
                        <Wrench className="h-2.5 w-2.5" />
                        {t}
                      </span>
                    ))}
                  </div>
                  {openFallbackIdx === idx && m.meta.fallback_attempts?.length > 0 && (
                    <div className="rounded-lg border border-amber-500/30 bg-amber-950/30 p-2 text-[11px] text-amber-200 space-y-1">
                      {m.meta.fallback_attempts.map((fa, j) => (
                        <div key={j} className="font-mono break-all">
                          <strong>{fa.model_id}:</strong> {fa.error}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {m.role === "assistant" ? (
                <div className="md-body">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown>
                </div>
              ) : (
                <div className="whitespace-pre-wrap">{m.content}</div>
              )}
            </div>
          ))}
          {loading && (
            <div className="flex items-center gap-2 text-xs text-slate-400">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-emerald-400" />
              Running MCP tools & consulting AI fleet...
            </div>
          )}
          {error && (
            <div className="rounded-lg border border-red-500/40 bg-red-950/50 p-2.5 text-xs text-red-300">
              {error}
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            send();
          }}
          className="flex gap-2 border-t border-slate-800 p-2.5"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask your chess coach..."
            className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="flex items-center gap-1 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" />
          </button>
        </form>
      </div>
    </>
  );
}
