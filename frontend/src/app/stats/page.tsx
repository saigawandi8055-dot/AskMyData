"use client";

import { useEffect, useState } from "react";
import { BarChart3 } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { api } from "@/lib/api";
import type { HealthInfo, MetricsSnapshot, QuotaInfo } from "@/lib/types";

export default function StatsPage() {
  const [metrics, setMetrics] = useState<MetricsSnapshot | null>(null);
  const [quota, setQuota] = useState<QuotaInfo | null>(null);
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.metrics(), api.quota(), api.health()]).then(([m, q, h]) => {
      setMetrics(m);
      setQuota(q);
      setHealth(h);
    }).catch(err => setError(err instanceof Error ? err.message : "Could not load metrics.")).finally(() => setLoading(false));
  }, []);

  const cards = metrics
    ? [
        { label: "Total Questions", value: metrics.questions_total },
        { label: "Answers Served", value: metrics.answers_total },
        { label: "Clarifications Asked", value: metrics.clarifications_total },
        { label: "Safety Blocks", value: metrics.blocked_total },
        { label: "SQL Auto-Repairs", value: metrics.repairs_total },
        { label: "Cache Hits", value: metrics.cache_hits_total },
        { label: "Recorded average latency (ms)", value: metrics.avg_latency_ms.toFixed(1) },
        { label: "Total LLM Calls", value: metrics.llm_calls_total },
        { label: "Verified Queries", value: metrics.verified_queries_total },
        { label: "Wrong Feedback", value: metrics.wrong_feedback_total },
        { label: "Errors", value: metrics.errors_total },
        { label: "Unanswerable", value: metrics.unanswerable_total },
      ]
    : [];

  return (
    <div className="min-h-screen flex flex-col bg-offWhite">
      <Navbar quota={quota} />
      <main className="mx-auto w-full max-w-5xl px-4 py-8 space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-ink flex items-center gap-2">
              <BarChart3 className="h-6 w-6 text-indigoBrand" />
              Observability &amp; Usage Stats
            </h1>
            <p className="mt-1 text-sm text-slateBlue">
              Service-wide recorded activity, with your session’s daily AI call allowance shown separately.
            </p>
          </div>
          {health && (
            <span
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                health.llm_configured
                  ? "bg-success/15 text-success"
                  : "bg-goldAccent/20 text-ink"
              }`}
            >
              Provider: {health.llm_provider} ({health.llm_configured ? "key set" : "key missing"})
            </span>
          )}
        </div>

        {quota && (
          <div className="rounded-xl border border-softGrey bg-surface p-5">
            <div className="flex items-center justify-between text-sm mb-2">
              <span className="font-semibold text-navy">Session Daily AI Quota</span>
              <span className="text-slateBlue">
                {quota.used_today} / {quota.cap} used ({quota.remaining} remaining)
              </span>
            </div>
            <div className="h-2.5 w-full rounded-full bg-softGrey overflow-hidden">
              <div
                className="h-full bg-tealAccent transition-all"
                style={{ width: `${Math.min(100, (quota.used_today / Math.max(1, quota.cap)) * 100)}%` }}
              />
            </div>
          </div>
        )}

        {error && <p role="alert" className="rounded-xl border border-borderSoft bg-surface p-4 text-sm">{error}</p>}
        {loading && <div className="h-28 rounded-xl skeleton-shimmer"/>}
        <div className="grid gap-4 grid-cols-2 sm:grid-cols-3 lg:grid-cols-4">
          {cards.map((c) => (
            <div key={c.label} className="rounded-2xl border border-softGrey bg-surface p-4 shadow-sm">
              <div className="text-xs text-mutedBlue">{c.label}</div>
              <div className="mt-1 text-2xl font-bold text-navy">{c.value}</div>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
