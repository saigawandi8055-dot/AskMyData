"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { AlertCircle, PanelLeftClose, PanelLeftOpen, Send, Trash2 } from "lucide-react";
import { ClarificationCard, type SelectedClarification } from "@/components/ClarificationCard";
import { DataQualityPanel } from "@/components/DataQualityPanel";
import { Navbar } from "@/components/Navbar";
import { ResultCard } from "@/components/ResultCard";
import { SchemaExplorer } from "@/components/SchemaExplorer";
import { api } from "@/lib/api";
import type { DataQualitySummary, DatasetSummary, QueryResponse, QuotaInfo } from "@/lib/types";

interface ChatTurn {
  id: string;
  question: string;
  response: QueryResponse;
  resolved?: boolean;
}

export default function WorkspacePage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const datasetId = params.id;

  const [dataset, setDataset] = useState<DatasetSummary | null>(null);
  const [quality, setQuality] = useState<DataQualitySummary | null>(null);
  const [quota, setQuota] = useState<QuotaInfo | null>(null);
  const [llmConfigured, setLlmConfigured] = useState<boolean>(true);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [showQuality, setShowQuality] = useState(false);

  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [busy, setBusy] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const loadWorkspace = useCallback(async () => {
    try {
      const [schema, qSummary, qInfo, health] = await Promise.all([
        api.getSchema(datasetId),
        api.getQuality(datasetId),
        api.quota(),
        api.health(),
      ]);
      setDataset(schema);
      setQuality(qSummary);
      setQuota(qInfo);
      setLlmConfigured(health.llm_configured);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not load dataset.");
    }
  }, [datasetId]);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns, busy]);

  const submitQuestion = async (text: string) => {
    const clean = text.trim();
    if (!clean || busy) return;
    setQuestion("");
    setBusy(true);
    try {
      const resp = await api.ask(datasetId, clean);
      setTurns((prev) => [
        ...prev,
        { id: `${Date.now()}-${Math.random()}`, question: clean, response: resp },
      ]);
      if (resp.remaining_quota !== null && resp.daily_quota_cap !== null) {
        setQuota((q) => ({
          used_today: (resp.daily_quota_cap ?? 0) - (resp.remaining_quota ?? 0),
          cap: resp.daily_quota_cap ?? 100,
          remaining: resp.remaining_quota ?? 0,
          reset_date: q?.reset_date ?? "",
        }));
      }
    } catch (err) {
      setTurns((prev) => [
        ...prev,
        {
          id: `${Date.now()}`,
          question: clean,
          response: {
            status: "error",
            history_id: null,
            question: clean,
            pending_id: null,
            terms: [],
            applied_glossary: [],
            sql: null,
            explanation: null,
            assumptions: [],
            confidence: null,
            confidence_label: null,
            columns: [],
            rows: [],
            row_count: 0,
            truncated: false,
            execution_time_ms: 0,
            chart: null,
            warnings: [],
            repair_attempts: 0,
            llm_calls: 0,
            cached: false,
            message: err instanceof Error ? err.message : "Request failed.",
            error_code: "NETWORK_ERROR",
            remaining_quota: null,
            daily_quota_cap: null,
          },
        },
      ]);
    } finally {
      setBusy(false);
    }
  };

  const handleClarify = async (turnId: string, pendingId: string, selections: SelectedClarification[]) => {
    setBusy(true);
    try {
      const resp = await api.clarify(datasetId, pendingId, selections);
      setTurns((prev) => [
        ...prev.map((t) => (t.id === turnId ? { ...t, resolved: true } : t)),
        { id: `${Date.now()}-clar`, question: resp.question, response: resp },
      ]);
    } catch (err) {
      setTurns((prev) => [
        ...prev,
        {
          id: `${Date.now()}-err`,
          question: "Clarification follow-up",
          response: {
            status: "error",
            history_id: null,
            question: "",
            pending_id: null,
            terms: [],
            applied_glossary: [],
            sql: null,
            explanation: null,
            assumptions: [],
            confidence: null,
            confidence_label: null,
            columns: [],
            rows: [],
            row_count: 0,
            truncated: false,
            execution_time_ms: 0,
            chart: null,
            warnings: [],
            repair_attempts: 0,
            llm_calls: 0,
            cached: false,
            message: err instanceof Error ? err.message : "Could not apply clarification.",
            error_code: "CLARIFY_ERROR",
            remaining_quota: null,
            daily_quota_cap: null,
          },
        },
      ]);
    } finally {
      setBusy(false);
    }
  };

  const handleToggleConfirmRel = async (relId: string) => {
    if (!dataset) return;
    const updated = dataset.relationships.map((r) =>
      r.id === relId ? { ...r, confirmed: !r.confirmed, source: "user" as const } : r
    );
    const saved = await api.updateRelationships(datasetId, updated);
    setDataset({ ...dataset, relationships: saved });
  };

  const handleDeleteDataset = async () => {
    if (!confirm("Delete this dataset and all its uploaded data permanently?")) return;
    await api.deleteDataset(datasetId);
    router.push("/");
  };

  if (loadError) {
    return (
      <div className="min-h-screen flex flex-col">
        <Navbar />
        <main className="mx-auto max-w-lg px-4 py-16 text-center">
          <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-rose-800">
            <AlertCircle className="mx-auto h-8 w-8 mb-2" />
            <p className="font-semibold">{loadError}</p>
            <button
              type="button"
              onClick={() => router.push("/")}
              className="mt-4 rounded-lg bg-navy px-4 py-2 text-sm text-white"
            >
              Back to home
            </button>
          </div>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-offWhite">
      <Navbar datasetId={datasetId} datasetName={dataset?.name} quota={quota} />

      {!llmConfigured && (
        <div className="bg-amber-50 border-b border-amber-200 px-4 py-2 text-center text-xs text-amber-800">
          Live LLM key is not configured on the backend (<code>GEMINI_API_KEY</code>). You can
          browse schema, relationships, data quality, and safety-blocked prompts; add a free Gemini
          key in <code>.env</code> to run live NL→SQL queries.
        </div>
      )}

      <div className="flex flex-1 overflow-hidden">
        {/* Sidebar: Schema Explorer */}
        {sidebarOpen && (
          <aside className="w-72 shrink-0 border-r border-softGrey bg-offWhite p-4 overflow-y-auto hidden md:block">
            <div className="mb-3 flex items-center justify-between">
              <div>
                <h2 className="text-sm font-semibold text-navy truncate max-w-[180px]">
                  {dataset?.name || "Loading..."}
                </h2>
                {dataset && (
                  <p className="text-xs text-mutedBlue">
                    {dataset.table_count} table{dataset.table_count === 1 ? "" : "s"} ·{" "}
                    {dataset.total_rows.toLocaleString()} rows
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={handleDeleteDataset}
                title="Delete dataset"
                className="rounded-lg p-1.5 text-mutedBlue hover:bg-rose-50 hover:text-rose-600"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>

            <div className="mb-3 flex gap-1 rounded-lg bg-softGrey p-1 text-xs font-medium">
              <button
                type="button"
                onClick={() => setShowQuality(false)}
                className={`flex-1 rounded-md py-1 ${!showQuality ? "bg-white text-navy shadow-sm" : "text-slateBlue"}`}
              >
                Schema
              </button>
              <button
                type="button"
                onClick={() => setShowQuality(true)}
                className={`flex-1 rounded-md py-1 ${showQuality ? "bg-white text-navy shadow-sm" : "text-slateBlue"}`}
              >
                Quality
              </button>
            </div>

            {!dataset ? (
              <div className="space-y-2 animate-pulse">
                <div className="h-10 rounded-lg bg-softGrey" />
                <div className="h-24 rounded-lg bg-softGrey" />
              </div>
            ) : showQuality ? (
              <DataQualityPanel quality={quality} />
            ) : (
              <SchemaExplorer
                tables={dataset.tables}
                relationships={dataset.relationships}
                onToggleConfirmRelationship={handleToggleConfirmRel}
              />
            )}
          </aside>
        )}

        {/* Main Chat Panel */}
        <main className="flex flex-1 flex-col min-w-0">
          <div className="hidden md:flex items-center px-4 pt-3">
            <button
              type="button"
              onClick={() => setSidebarOpen((o) => !o)}
              className="inline-flex items-center gap-1 text-xs text-mutedBlue hover:text-navy"
            >
              {sidebarOpen ? (
                <>
                  <PanelLeftClose className="h-4 w-4" /> Hide schema
                </>
              ) : (
                <>
                  <PanelLeftOpen className="h-4 w-4" /> Show schema
                </>
              )}
            </button>
          </div>

          <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-4 space-y-5 max-w-4xl w-full mx-auto">
            {turns.length === 0 && dataset && (
              <div className="rounded-2xl border border-softGrey bg-white p-6 text-center space-y-4 mt-4">
                <h1 className="text-xl font-semibold text-navy">
                  Ask anything about {dataset.name}
                </h1>
                <p className="text-sm text-slateBlue max-w-md mx-auto">
                  Start with a question below or type your own. If a term is ambiguous, I&rsquo;ll
                  ask you once and save it to your glossary.
                </p>
                <div className="flex flex-wrap justify-center gap-2 pt-1">
                  {dataset.example_questions.map((chip) => (
                    <button
                      key={chip}
                      type="button"
                      onClick={() => submitQuestion(chip)}
                      className="rounded-full border border-softGrey bg-offWhite px-3.5 py-1.5 text-xs font-medium text-navy hover:border-tealAccent hover:bg-tealAccent/5 transition"
                    >
                      {chip}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {turns.map((turn) => (
              <div key={turn.id} className="space-y-2.5">
                <div className="flex justify-end">
                  <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-navy px-4 py-2.5 text-sm text-white">
                    {turn.question}
                  </div>
                </div>
                {turn.response.status === "clarification" && turn.response.pending_id ? (
                  <ClarificationCard
                    question={turn.response.question}
                    terms={turn.response.terms}
                    loading={busy}
                    resolved={turn.resolved}
                    onSubmit={(selections) =>
                      handleClarify(turn.id, turn.response.pending_id!, selections)
                    }
                  />
                ) : (
                  <ResultCard
                    datasetId={datasetId}
                    result={turn.response}
                    onFeedback={async (historyId, verdict, note) => {
                      await api.feedback(datasetId, historyId, verdict, note);
                    }}
                  />
                )}
              </div>
            ))}

            {busy && (
              <div className="rounded-xl border border-softGrey bg-white p-5 space-y-3 animate-pulse">
                <div className="h-4 w-2/3 rounded bg-softGrey" />
                <div className="h-32 w-full rounded bg-softGrey/70" />
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {/* Sticky Composer */}
          <div className="border-t border-softGrey bg-white px-4 py-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                submitQuestion(question);
              }}
              className="mx-auto flex max-w-4xl items-center gap-2"
            >
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask a question in plain English (e.g., Who is my best customer?)..."
                disabled={busy}
                className="flex-1 rounded-xl border border-softGrey bg-offWhite px-4 py-2.5 text-sm text-navy placeholder:text-mutedBlue focus:border-tealAccent focus:bg-white focus:outline-none"
              />
              <button
                type="submit"
                disabled={busy || !question.trim()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-tealAccent px-4 py-2.5 text-sm font-semibold text-white hover:bg-tealAccent/90 disabled:opacity-50"
              >
                <Send className="h-4 w-4" />
                <span className="hidden sm:inline">Ask</span>
              </button>
            </form>
          </div>
        </main>
      </div>
    </div>
  );
}
