"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  AlertCircle,
  BookOpen,
  Database,
  Info,
  MessageSquare,
  Send,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { ClarificationCard, type SelectedClarification } from "@/components/ClarificationCard";
import { DataQualityPanel } from "@/components/DataQualityPanel";
import { InfoTooltip } from "@/components/InfoTooltip";
import { Navbar } from "@/components/Navbar";
import { ResultCard } from "@/components/ResultCard";
import { SchemaExplorer } from "@/components/SchemaExplorer";
import { api } from "@/lib/api";
import type {
  DataQualitySummary,
  DatasetSummary,
  GlossaryEntry,
  QueryResponse,
  QuotaInfo,
} from "@/lib/types";

interface ChatTurn {
  id: string;
  question: string;
  response: QueryResponse;
  resolved?: boolean;
}

type MobileTab = "schema" | "chat" | "details";

export default function WorkspacePage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const datasetId = params.id;

  const [dataset, setDataset] = useState<DatasetSummary | null>(null);
  const [quality, setQuality] = useState<DataQualitySummary | null>(null);
  const [glossary, setGlossary] = useState<GlossaryEntry[]>([]);
  const [quota, setQuota] = useState<QuotaInfo | null>(null);
  const [llmConfigured, setLlmConfigured] = useState<boolean>(true);
  const [mobileTab, setMobileTab] = useState<MobileTab>("chat");
  const [detailsTab, setDetailsTab] = useState<"glossary" | "quality">("glossary");

  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [busy, setBusy] = useState(false);
  const [queueWaitSeconds, setQueueWaitSeconds] = useState<number>(0);
  const [loadError, setLoadError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const loadWorkspace = useCallback(async () => {
    try {
      const [schema, qSummary, qInfo, health, gl] = await Promise.all([
        api.getSchema(datasetId),
        api.getQuality(datasetId),
        api.quota(),
        api.health(),
        api.listGlossary(datasetId),
      ]);
      setDataset(schema);
      setQuality(qSummary);
      setQuota(qInfo);
      setLlmConfigured(health.llm_configured);
      setGlossary(gl);
    } catch (err) {
      setLoadError(
        err instanceof Error
          ? err.message
          : "Could not load dataset. It may have expired or been deleted."
      );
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
    setMobileTab("chat");
    setBusy(true);
    setQueueWaitSeconds(0);
    const statusTimer = setTimeout(() => {
      api
        .providersStatus()
        .then((st) => {
          if (st.estimated_queue_wait_seconds > 0) {
            setQueueWaitSeconds(st.estimated_queue_wait_seconds);
          }
        })
        .catch(() => {});
    }, 1200);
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
            message:
              err instanceof Error
                ? err.message
                : "Could not reach the backend. Check that the server is running and try again.",
            error_code: "NETWORK_ERROR",
            remaining_quota: null,
            daily_quota_cap: null,
          },
        },
      ]);
    } finally {
      clearTimeout(statusTimer);
      setQueueWaitSeconds(0);
      setBusy(false);
    }
  };

  const handleClarify = async (
    turnId: string,
    pendingId: string,
    selections: SelectedClarification[]
  ) => {
    setBusy(true);
    try {
      const resp = await api.clarify(datasetId, pendingId, selections);
      setTurns((prev) => [
        ...prev.map((t) => (t.id === turnId ? { ...t, resolved: true } : t)),
        { id: `${Date.now()}-clar`, question: resp.question, response: resp },
      ]);
      // Refresh glossary panel so newly learned terms appear immediately
      api.listGlossary(datasetId).then(setGlossary).catch(() => {});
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
            message:
              err instanceof Error ? err.message : "Could not apply your choice. Please try again.",
            error_code: "CLARIFY_ERROR",
            remaining_quota: null,
            daily_quota_cap: null,
          },
        },
      ]);
    } finally {
      clearTimeout(statusTimer);
      setQueueWaitSeconds(0);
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
      <div className="min-h-screen flex flex-col bg-lavender">
        <Navbar />
        <main className="mx-auto max-w-lg px-4 py-16 text-center">
          <div className="rounded-[24px] border border-rose-200 bg-surface p-8 shadow-soft">
            <AlertCircle className="mx-auto h-9 w-9 text-rose-500 mb-3" />
            <h1 className="text-lg font-bold text-ink">Could not open dataset</h1>
            <p className="mt-2 text-sm text-slateBlue">{loadError}</p>
            <button
              type="button"
              onClick={() => router.push("/")}
              className="mt-5 rounded-full bg-royal-gradient px-6 py-2.5 text-sm font-semibold text-white shadow-sm"
            >
              Upload a new file
            </button>
          </div>
        </main>
      </div>
    );
  }

  const latestTurn = turns.length > 0 ? turns[turns.length - 1] : null;

  const schemaPanelContent = (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h2 className="text-sm font-bold text-ink truncate">{dataset?.name || "Loading..."}</h2>
          <p className="text-xs text-textMuted">
            {dataset
              ? `${dataset.table_count} table${dataset.table_count === 1 ? "" : "s"} · ${dataset.total_rows.toLocaleString()} rows`
              : "Reading columns and types"}
          </p>
        </div>
        <button
          type="button"
          onClick={handleDeleteDataset}
          title="Delete dataset"
          aria-label="Delete dataset"
          className="rounded-full p-2 text-textMuted hover:bg-rose-50 hover:text-rose-600 transition"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>
      {!dataset ? (
        <div className="space-y-2.5">
          <div className="h-10 rounded-xl skeleton-shimmer" />
          <div className="h-28 rounded-xl skeleton-shimmer" />
        </div>
      ) : (
        <SchemaExplorer
          tables={dataset.tables}
          relationships={dataset.relationships}
          onToggleConfirmRelationship={handleToggleConfirmRel}
        />
      )}
    </div>
  );

  const detailsPanelContent = (
    <div className="space-y-4">
      <div>
        <h2 className="text-sm font-bold text-ink flex items-center gap-1.5">
          Details
          <InfoTooltip
            label="What is in the details panel?"
            text="See saved glossary definitions, dataset health checks, and safety details for the latest answer."
          />
        </h2>
        <p className="text-xs text-textMuted">Definitions, quality checks, and trust notes.</p>
      </div>

      <div className="flex rounded-full bg-surfaceMuted p-1 text-xs font-semibold">
        <button
          type="button"
          onClick={() => setDetailsTab("glossary")}
          className={`flex-1 rounded-full py-1.5 transition ${
            detailsTab === "glossary" ? "bg-surface text-ink shadow-sm" : "text-slateBlue"
          }`}
        >
          Glossary ({glossary.length})
        </button>
        <button
          type="button"
          onClick={() => setDetailsTab("quality")}
          className={`flex-1 rounded-full py-1.5 transition ${
            detailsTab === "quality" ? "bg-surface text-ink shadow-sm" : "text-slateBlue"
          }`}
        >
          Quality
        </button>
      </div>

      {detailsTab === "glossary" ? (
        <div className="space-y-2.5">
          {glossary.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-borderSoft bg-surfaceMuted/60 p-4 text-xs text-textMuted leading-relaxed">
              No saved definitions yet. When you pick a choice on a clarification card, it appears
              here and is reused automatically.
            </div>
          ) : (
            glossary.map((g) => (
              <div
                key={g.id}
                className="rounded-2xl border border-borderSoft bg-surface p-3 text-xs space-y-1"
              >
                <div className="font-bold text-ink">{g.term}</div>
                <div className="text-slateBlue leading-snug">{g.definition}</div>
              </div>
            ))
          )}
          <Link
            href={`/glossary/${datasetId}`}
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-full border border-borderSoft bg-surface px-3 py-2 text-xs font-semibold text-indigoBrand hover:bg-surfaceMuted transition"
          >
            <BookOpen className="h-3.5 w-3.5" />
            Manage glossary
          </Link>
        </div>
      ) : (
        <DataQualityPanel quality={quality} />
      )}

      {latestTurn && latestTurn.response.status === "answer" && (
        <div className="rounded-2xl border border-borderSoft bg-surfaceMuted p-3.5 space-y-1.5 text-xs">
          <div className="font-bold text-ink flex items-center gap-1.5">
            <ShieldCheck className="h-3.5 w-3.5 text-success" />
            Latest query check
          </div>
          <p className="text-slateBlue">
            {latestTurn.response.row_count.toLocaleString()} row
            {latestTurn.response.row_count === 1 ? "" : "s"} in{" "}
            {latestTurn.response.execution_time_ms.toFixed(1)} ms
            {latestTurn.response.cached ? " (from cache)" : ""}
          </p>
        </div>
      )}
    </div>
  );

  return (
    <div className="min-h-screen flex flex-col bg-lavender">
      <Navbar datasetId={datasetId} datasetName={dataset?.name} quota={quota} />

      {!llmConfigured && (
        <div className="border-b border-goldAccent/50 bg-goldAccent/15 px-4 py-2 text-center text-xs text-ink">
          Live AI key is not set on the server. You can browse tables, data quality, and safety
          checks; add <code>GEMINI_API_KEY</code> in <code>.env</code> to run live questions.
        </div>
      )}

      {/* Mobile Tabs (collapse 3 panels cleanly below lg) */}
      <div className="flex lg:hidden border-b border-borderSoft bg-surface px-2 py-2 gap-1">
        {(
          [
            { id: "schema", label: "Schema", icon: <Database className="h-3.5 w-3.5" /> },
            { id: "chat", label: "Ask", icon: <MessageSquare className="h-3.5 w-3.5" /> },
            { id: "details", label: "Details", icon: <Info className="h-3.5 w-3.5" /> },
          ] as const
        ).map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setMobileTab(tab.id)}
            className={`flex-1 inline-flex items-center justify-center gap-1.5 rounded-full py-2 text-xs font-semibold transition ${
              mobileTab === tab.id
                ? "bg-royal-gradient text-white shadow-sm"
                : "text-slateBlue hover:bg-surfaceMuted"
            }`}
          >
            {tab.icon}
            {tab.label}
          </button>
        ))}
      </div>

      {/* 3-Panel Desktop Layout */}
      <div className="flex flex-1 overflow-hidden">
        {/* Panel 1: Schema */}
        <aside
          className={`w-full lg:w-72 shrink-0 border-r border-borderSoft bg-surface/70 p-4 overflow-y-auto ${
            mobileTab === "schema" ? "block" : "hidden lg:block"
          }`}
        >
          {schemaPanelContent}
        </aside>

        {/* Panel 2: Conversation */}
        <main
          className={`flex flex-1 flex-col min-w-0 ${
            mobileTab === "chat" ? "flex" : "hidden lg:flex"
          }`}
        >
          <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-5 space-y-5 max-w-4xl w-full mx-auto">
            {turns.length === 0 && dataset && (
              <div className="rounded-[24px] border border-borderSoft bg-surface p-6 sm:p-8 text-center shadow-soft space-y-4 mt-2">
                <h1 className="text-2xl font-bold text-ink">
                  Ask anything about {dataset.name}
                </h1>
                <p className="text-sm text-slateBlue max-w-md mx-auto leading-relaxed">
                  Tap an example below or type your own question in plain English. If a word is
                  unclear, I&rsquo;ll ask before running SQL.
                </p>
                <div className="flex flex-wrap justify-center gap-2 pt-2">
                  {dataset.example_questions.map((chip) => (
                    <button
                      key={chip}
                      type="button"
                      onClick={() => submitQuestion(chip)}
                      className="rounded-full border border-borderSoft bg-surfaceMuted px-4 py-2 text-xs font-semibold text-ink hover:border-indigoBrand hover:bg-indigoBrand/10 transition"
                    >
                      {chip}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {turns.map((turn) => (
              <div key={turn.id} className="space-y-3">
                <div className="flex justify-end">
                  <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-royal-gradient px-4 py-2.5 text-sm font-medium text-white shadow-sm">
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
              <div className="rounded-[20px] border border-borderSoft bg-surface p-5 space-y-3 shadow-sm">
                {queueWaitSeconds > 0 && (
                  <p className="text-xs font-semibold text-indigoBrand">
                    Waiting for the AI, about {queueWaitSeconds} seconds...
                  </p>
                )}
                <div className="h-4 w-2/3 rounded-full skeleton-shimmer" />
                <div className="h-28 w-full rounded-2xl skeleton-shimmer" />
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {/* Sticky Composer */}
          <div className="border-t border-borderSoft bg-surface px-4 py-3">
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
                className="flex-1 rounded-full border border-borderSoft bg-surfaceMuted px-5 py-3 text-sm text-ink placeholder:text-textMuted focus:border-indigoBrand focus:bg-surface focus:outline-none"
              />
              <button
                type="submit"
                disabled={busy || !question.trim()}
                className="inline-flex items-center gap-1.5 rounded-full bg-royal-gradient px-5 py-3 text-sm font-semibold text-white shadow-sm hover:opacity-95 disabled:opacity-50"
              >
                <Send className="h-4 w-4" />
                <span className="hidden sm:inline">Ask</span>
              </button>
            </form>
          </div>
        </main>

        {/* Panel 3: Details */}
        <aside
          className={`w-full lg:w-72 shrink-0 border-l border-borderSoft bg-surface/70 p-4 overflow-y-auto ${
            mobileTab === "details" ? "block" : "hidden lg:block"
          }`}
        >
          {detailsPanelContent}
        </aside>
      </div>
    </div>
  );
}
