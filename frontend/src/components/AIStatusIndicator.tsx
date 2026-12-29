"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import type { AIStatus } from "@/lib/aiStatus";

export function AIStatusIndicator({ status, compact = false }: { status: AIStatus; compact?: boolean }) {
  const [expanded, setExpanded] = useState(false);
  const [reconnecting, setReconnecting] = useState(false);
  const [feedback, setFeedback] = useState("");
  async function reconnect() {
    if (reconnecting) return;
    setReconnecting(true);
    setFeedback("");
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 16_000);
    try {
      const result = await api.reconnectAI(controller.signal);
      setFeedback(result.message);
    } catch {
      setFeedback("Could not finish the connection check. Try again later.");
    } finally {
      window.clearTimeout(timeout);
      setReconnecting(false);
      window.dispatchEvent(new Event("askmydata:ai-status"));
    }
  }
  const tone = status.state === "available" ? "bg-success" : status.state === "unavailable" ? "bg-rose-500" : "bg-textMuted";
  return (
    <div className="relative shrink-0">
      <button
        type="button"
        className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border border-borderSoft bg-surface px-2.5 py-1.5 text-xs font-semibold text-ink transition hover:bg-surfaceMuted focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigoBrand"
        title={status.detail}
        aria-label={status.label + ". " + status.detail}
        aria-expanded={expanded}
        onClick={() => setExpanded(v => !v)}
        onKeyDown={e => { if (e.key === "Escape") setExpanded(false); }}
      >
        <span aria-hidden="true" className={`h-2.5 w-2.5 shrink-0 rounded-full ${tone}`} />
        <span className={compact ? "hidden xl:inline" : "hidden md:inline"}>{status.label}</span>
        <span className={compact ? "xl:hidden" : "md:hidden"}>AI</span>
      </button>
      {expanded && (
        <div role="status" className="absolute right-0 top-full z-50 mt-2 w-60 max-w-[calc(100vw-2rem)] rounded-xl border border-borderSoft bg-surface p-3 text-left text-xs leading-relaxed text-ink shadow-soft [overflow-wrap:anywhere]">
          <div className="font-semibold">{status.label}</div>
          <p className="mt-1 text-slateBlue">{status.detail}</p>
          <p className="mt-2 text-textMuted">Status updates every 15 seconds. Recovery checks are limited to protect your AI quota.</p>
          <button type="button" disabled={reconnecting} onClick={() => void reconnect()} className="mt-3 w-full rounded-lg border border-borderSoft px-3 py-2 font-semibold text-indigoBrand hover:bg-surfaceMuted disabled:opacity-50">
            {reconnecting ? "Checking connection…" : "Reconnect AI"}
          </button>
          {feedback && <p aria-live="polite" className="mt-2 text-slateBlue">{feedback}</p>}
        </div>
      )}
    </div>
  );
}
