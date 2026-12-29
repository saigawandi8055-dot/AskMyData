"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { AlertCircle, ArrowUp, BookOpen, Database, Info, MessageSquare, PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen, ShieldCheck, Sparkles, Square, Trash2, X } from "lucide-react";
import { ClarificationCard, type SelectedClarification } from "@/components/ClarificationCard";
import { DataQualityPanel } from "@/components/DataQualityPanel";
import { Navbar } from "@/components/Navbar";
import { ResultCard } from "@/components/ResultCard";
import { SchemaExplorer } from "@/components/SchemaExplorer";
import { api } from "@/lib/api";
import type { DataQualitySummary, DatasetSummary, GlossaryEntry, QueryResponse, QuotaInfo } from "@/lib/types";

interface ChatTurn { id: string; question: string; response: QueryResponse; resolved?: boolean; }
type MobileTab = "schema" | "chat" | "details";

function errorResponse(question: string, message: string): QueryResponse {
  return { status: "error", history_id: null, question, pending_id: null, terms: [], applied_glossary: [], sql: null, explanation: null, assumptions: [], confidence: null, confidence_label: null, columns: [], rows: [], row_count: 0, truncated: false, execution_time_ms: 0, chart: null, warnings: [], repair_attempts: 0, llm_calls: 0, cached: false, message, error_code: "REQUEST_ERROR", remaining_quota: null, daily_quota_cap: null };
}

export default function WorkspacePage() {
  const { id: datasetId } = useParams<{ id: string }>();
  const router = useRouter();
  const [dataset, setDataset] = useState<DatasetSummary | null>(null);
  const [quality, setQuality] = useState<DataQualitySummary | null>(null);
  const [glossary, setGlossary] = useState<GlossaryEntry[]>([]);
  const [quota, setQuota] = useState<QuotaInfo | null>(null);
  const [llmConfigured, setLlmConfigured] = useState(true);
  const [mobileTab, setMobileTab] = useState<MobileTab>("chat");
  const [detailsTab, setDetailsTab] = useState<"glossary" | "quality" | "evidence">("evidence");
  const [leftOpen, setLeftOpen] = useState(true);
  const [rightOpen, setRightOpen] = useState(true);
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [busy, setBusy] = useState(false);
  const [pendingQuestion, setPendingQuestion] = useState("");
  const [followUpId, setFollowUpId] = useState<string | null>(null);
  const [queueWaitSeconds, setQueueWaitSeconds] = useState(0);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [historyLoaded, setHistoryLoaded] = useState(false);
  const requestRef = useRef<AbortController | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const newestTurnRef = useRef<HTMLElement>(null);
  const loadingTurnRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const activeDataset = useRef(datasetId);
  activeDataset.current = datasetId;

  const loadWorkspace = useCallback(async () => {
    setHistoryLoaded(false);
    setLoadError(null);
    setTurns([]);
    try {
      const schema = await api.getSchema(datasetId);
      if (activeDataset.current !== datasetId) return;
      setDataset(schema);
      const results = await Promise.allSettled([api.getQuality(datasetId), api.quota(), api.health(), api.listGlossary(datasetId), api.conversation(datasetId)] as const);
      if (activeDataset.current !== datasetId) return;
      if (results[0].status === "fulfilled") setQuality(results[0].value);
      if (results[1].status === "fulfilled") setQuota(results[1].value);
      if (results[2].status === "fulfilled") setLlmConfigured(results[2].value.llm_configured);
      if (results[3].status === "fulfilled") setGlossary(results[3].value);
      if (results[4].status === "fulfilled") setTurns(results[4].value.map((response, idx) => ({ id: response.history_id || String(idx), question: response.question, response })));
      else setNotice("Previous answers could not be loaded. You can still ask new questions.");
    } catch (error) {
      if (activeDataset.current === datasetId) setLoadError(error instanceof Error ? error.message : "Could not load dataset.");
    } finally {
      if (activeDataset.current === datasetId) setHistoryLoaded(true);
    }
  }, [datasetId]);

  useEffect(() => { void loadWorkspace(); return () => requestRef.current?.abort(); }, [loadWorkspace]);
  useEffect(() => {
    const panel = scrollRef.current;
    const target = busy ? loadingTurnRef.current : newestTurnRef.current;
    if (panel && target && panel.clientHeight > 0) {
      panel.scrollTop += target.getBoundingClientRect().top - panel.getBoundingClientRect().top - 16;
    }
  }, [turns, busy, mobileTab]);
  const updateQuota = (resp: QueryResponse) => {
    if (resp.remaining_quota !== null && resp.daily_quota_cap !== null) {
      const cap = resp.daily_quota_cap, remaining = resp.remaining_quota;
      setQuota(q => ({ used_today: cap - remaining, cap, remaining, reset_date: q?.reset_date ?? "" }));
    }
  };
  const lastResult = [...turns].reverse().find(t => t.response.status === "answer");
  const latestSqlResult = [...turns].reverse().find(t => t.response.status === "answer" && t.response.sql && t.response.history_id);

  const submitQuestion = async (text: string, selectedContext?: string) => {
    const clean = text.trim();
    if (!clean || busy || !historyLoaded) return;
    const contextId = selectedContext || followUpId || (/^(now\b|what about\b|and (?:for|in|by)\b|(?:show|do|give) (?:me )?the same\b)/i.test(clean) ? latestSqlResult?.response.history_id : null);
    setQuestion(""); setFollowUpId(null); setMobileTab("chat"); setBusy(true); setPendingQuestion(clean); setNotice(""); setQueueWaitSeconds(0);
    const controller = new AbortController();
    requestRef.current = controller;
    const started = performance.now();
    const statusTimer = setTimeout(() => { api.providersStatus().then(st => { if (!controller.signal.aborted) setQueueWaitSeconds(st.estimated_queue_wait_seconds); }).catch(() => {}); }, 1200);
    try {
      const resp = await api.ask(datasetId, clean, contextId || undefined, controller.signal);
      if (controller.signal.aborted) return;
      setTurns(p => [...p, { id: crypto.randomUUID(), question: clean, response: { ...resp, client_elapsed_ms: Math.round(performance.now() - started) } }]);
      updateQuota(resp);
    } catch (err) {
      if (controller.signal.aborted) { setQuestion(clean); setNotice("Stopped waiting. The server may still finish the request; refresh History to check."); }
      else setTurns(p => [...p, { id: crypto.randomUUID(), question: clean, response: errorResponse(clean, err instanceof Error ? err.message : "Could not reach the backend. Check that the server is running.") }]);
    } finally {
      clearTimeout(statusTimer);
      window.dispatchEvent(new Event("askmydata:ai-status"));
      if (requestRef.current === controller) { requestRef.current = null; setBusy(false); setPendingQuestion(""); setQueueWaitSeconds(0); }
    }
  };

  const handleClarify = async (turnId: string, pendingId: string, selections: SelectedClarification[]) => {
    if (busy) return;
    setBusy(true); setNotice("");
    try {
      const resp = await api.clarify(datasetId, pendingId, selections);
      setTurns(p => p.map(t => t.id === turnId ? { ...t, response: resp, resolved: true } : t));
      updateQuota(resp);
      api.listGlossary(datasetId).then(setGlossary).catch(() => {});
    } catch (err) { setNotice(err instanceof Error ? err.message : "Could not apply your choice. Please try again."); }
    finally { window.dispatchEvent(new Event("askmydata:ai-status")); setBusy(false); }
  };

  const handleToggleConfirmRel = async (relId: string) => {
    if (!dataset) return;
    const updated = dataset.relationships.map(r => r.id === relId ? { ...r, confirmed: !(r.source === "user" && r.confirmed), source: "user" as const } : r);
    const saved = await api.updateRelationships(datasetId, updated);
    setDataset(d => d ? { ...d, relationships: saved } : d);
  };
  const handleDeleteDataset = async () => {
    if (!confirm("Delete this dataset and all its uploaded data permanently?")) return;
    try { await api.deleteDataset(datasetId); router.push("/"); } catch (err) { setNotice(err instanceof Error ? err.message : "Could not delete dataset."); }
  };
  const selectFollowUp = (response: QueryResponse) => {
    if (!response.sql || !response.history_id) return;
    setFollowUpId(response.history_id);
    setMobileTab("chat");
    inputRef.current?.focus();
  };

  if (loadError) return <div className="min-h-screen bg-lavender"><Navbar /><main className="mx-auto max-w-lg p-6 pt-20 text-center"><div className="rounded-2xl border border-borderSoft bg-surface p-8 shadow-soft"><AlertCircle className="mx-auto mb-3 h-8 w-8 text-rose-500" /><h1 className="text-xl font-bold">Could not open dataset</h1><p className="my-3 text-sm text-slateBlue">{loadError}</p><button onClick={loadWorkspace} className="rounded-xl bg-royal-gradient px-4 py-2 text-sm font-semibold text-white">Try again</button><Link href="/" className="ml-3 text-sm font-semibold text-indigoBrand">Home</Link></div></main></div>;

  return <div className="flex h-[100dvh] min-h-0 flex-col overflow-hidden bg-lavender">
    <Navbar datasetId={datasetId} datasetName={dataset?.name} quota={quota} />
    {!llmConfigured && <div className="shrink-0 border-b border-goldAccent/50 bg-surface px-4 py-2 text-center text-xs text-slateBlue">Basic data questions are available. Connect a working AI model for more advanced analysis.</div>}
    <div className="flex shrink-0 items-center justify-between gap-2 border-b border-borderSoft bg-surface px-3 py-2">
      <div className="hidden lg:flex items-center gap-2">
        <button type="button" aria-label={leftOpen ? "Hide data explorer" : "Show data explorer"} onClick={() => setLeftOpen(v => !v)} className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-xs font-semibold text-slateBlue hover:bg-surfaceMuted">{leftOpen ? <PanelLeftClose className="h-4 w-4" /> : <PanelLeftOpen className="h-4 w-4" />} Data explorer</button>
        <span className="h-5 w-px bg-borderSoft" /><span className="text-xs font-semibold text-ink">Data Assistant</span>
      </div>
      <div className="flex flex-1 gap-1 lg:hidden">{([{id:"schema",label:"Data",icon:Database},{id:"chat",label:"Ask",icon:MessageSquare},{id:"details",label:"Details",icon:Info}] as const).map(t => <button key={t.id} type="button" onClick={() => setMobileTab(t.id)} aria-pressed={mobileTab === t.id} className={`flex flex-1 items-center justify-center gap-1.5 rounded-lg px-2 py-2 text-xs font-semibold ${mobileTab === t.id ? "bg-royal-gradient text-white" : "text-slateBlue"}`}><t.icon className="h-4 w-4"/>{t.label}</button>)}</div>
      <button type="button" aria-label={rightOpen ? "Hide details" : "Show details"} onClick={() => setRightOpen(v => !v)} className="hidden items-center gap-2 rounded-lg px-2 py-1.5 text-xs font-semibold text-slateBlue hover:bg-surfaceMuted lg:flex">{rightOpen ? <PanelRightClose className="h-4 w-4" /> : <PanelRightOpen className="h-4 w-4" />} Details</button>
    </div>
    <div className="flex min-h-0 flex-1 overflow-hidden">
      <aside className={`min-h-0 w-full shrink-0 overflow-y-auto border-borderSoft bg-surface p-4 lg:w-[260px] xl:w-[290px] lg:border-r ${mobileTab === "schema" ? "block" : "hidden"} ${leftOpen ? "lg:block" : "lg:hidden"}`}>
        <div className="mb-5 flex items-start justify-between gap-2 rounded-xl border border-borderSoft bg-surfaceMuted p-3">
          <div className="min-w-0"><div className="mb-2 grid h-9 w-9 place-items-center rounded-lg bg-royal-gradient text-white"><Database className="h-4 w-4" /></div><h2 className="break-words text-sm font-bold [overflow-wrap:anywhere]">{dataset?.name || "Loading dataset…"}</h2><p className="mt-1 text-xs text-textMuted">{dataset ? `${dataset.table_count} tables · ${dataset.total_rows.toLocaleString()} rows` : "Inspecting fields"}</p>{dataset?.is_sample && <p className="mt-2 text-[11px] font-medium text-indigoBrand">Built-in sample</p>}</div>
          {dataset && <button aria-label="Delete dataset" type="button" onClick={handleDeleteDataset} className="rounded-lg p-1.5 text-textMuted hover:bg-rose-100 hover:text-rose-600"><Trash2 className="h-4 w-4" /></button>}
        </div>
        {dataset ? <SchemaExplorer datasetId={datasetId} tables={dataset.tables} relationships={dataset.relationships} onToggleConfirmRelationship={handleToggleConfirmRel} /> : <div className="h-32 rounded-xl skeleton-shimmer" />}
      </aside>
      <main className={`min-h-0 min-w-0 flex-1 flex-col ${mobileTab === "chat" ? "flex" : "hidden lg:flex"}`}>
        <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-3 py-5 sm:px-6">
          <div className="mx-auto max-w-4xl space-y-5">
            {!historyLoaded && <div className="h-40 rounded-2xl skeleton-shimmer" />}
            {historyLoaded && !turns.length && !busy && dataset && <div className="mx-auto mt-5 max-w-2xl rounded-2xl border border-borderSoft bg-surface p-6 shadow-soft sm:p-8">
              <div className="mb-4 grid h-12 w-12 place-items-center rounded-2xl bg-royal-gradient text-white shadow-glow"><Sparkles className="h-6 w-6" /></div><h1 className="text-2xl font-bold tracking-tight">What would you like to discover?</h1><p className="mt-2 text-sm leading-relaxed text-slateBlue [overflow-wrap:anywhere]">Ask about {dataset.name} in your own words. I’ll clarify unclear terms before running a read-only query.</p>
              <div className="mt-5 grid gap-2 sm:grid-cols-2">{dataset.example_questions.map(chip => <button key={chip} onClick={() => submitQuestion(chip)} className="min-w-0 whitespace-normal rounded-xl border border-borderSoft bg-surfaceMuted p-3 text-left text-sm font-medium text-ink transition hover:border-indigoBrand hover:text-indigoBrand [overflow-wrap:anywhere]">{chip}</button>)}</div>
            </div>}
            {turns.map((turn, index) => <article ref={index === turns.length - 1 ? newestTurnRef : undefined} key={turn.id} className="space-y-3">
              <div className="flex justify-end"><div className="max-w-[90%] min-w-0 whitespace-pre-wrap [overflow-wrap:anywhere] rounded-2xl rounded-br-md bg-royal-gradient px-4 py-3 text-sm font-medium text-white shadow-sm">{turn.question}</div></div>
              {turn.response.status === "clarification" && turn.response.pending_id ? <ClarificationCard question={turn.response.question} terms={turn.response.terms} loading={busy} resolved={turn.resolved} onSubmit={s => handleClarify(turn.id, turn.response.pending_id!, s)} /> : <ResultCard datasetId={datasetId} result={turn.response} onFeedback={async (hid, v, n) => { await api.feedback(datasetId, hid, v, n); }} onFollowUp={() => selectFollowUp(turn.response)} onAskSuggestion={s => submitQuestion(s)} onRetry={() => submitQuestion(turn.question)} />}
            </article>)}
            {busy && <div ref={loadingTurnRef} className="space-y-3">{pendingQuestion && <div className="flex justify-end"><p className="max-w-[90%] min-w-0 [overflow-wrap:anywhere] rounded-2xl rounded-br-md bg-royal-gradient px-4 py-3 text-sm text-white">{pendingQuestion}</p></div>}<div role="status" className="rounded-2xl border border-borderSoft bg-surface p-5 shadow-sm"><div className="mb-3 flex items-center gap-2 text-sm font-semibold"><Sparkles className="h-4 w-4 animate-pulse text-indigoBrand" /> {queueWaitSeconds > 0 ? `Waiting for the model (estimated ${queueWaitSeconds}s)` : "Analyzing your request…"}</div><div className="h-3 w-2/3 rounded-full skeleton-shimmer" /><div className="mt-3 h-3 w-1/2 rounded-full skeleton-shimmer" /></div></div>}
          </div>
        </div>
        <div className="shrink-0 border-t border-borderSoft bg-surface px-3 pb-3 pt-2.5 sm:px-6">
          <div className="mx-auto max-w-4xl">
            {notice && <div role="status" className="mb-2 flex items-start gap-2 rounded-lg bg-surfaceMuted p-2 text-xs text-slateBlue"><span className="flex-1">{notice}</span><button aria-label="Dismiss notice" onClick={() => setNotice("")}><X className="h-4 w-4"/></button></div>}
            {followUpId && <div className="mb-2 flex items-center gap-2 rounded-lg bg-surfaceMuted px-3 py-2 text-xs text-slateBlue"><MessageSquare className="h-3.5 w-3.5 shrink-0 text-indigoBrand"/><span className="min-w-0 flex-1 truncate">Following up on: {turns.find(t => t.response.history_id === followUpId)?.question}</span><button onClick={() => setFollowUpId(null)} aria-label="Remove follow-up context"><X className="h-4 w-4"/></button></div>}
            <form onSubmit={e => { e.preventDefault(); void submitQuestion(question); }} className="flex items-center gap-2 rounded-2xl border border-borderSoft bg-surfaceMuted p-2 focus-within:border-indigoBrand">
              <input ref={inputRef} type="text" value={question} maxLength={1000} onChange={e => setQuestion(e.target.value)} disabled={busy} aria-label="Ask a data question" placeholder="Ask a question about your data…" className="min-w-0 flex-1 bg-transparent px-3 py-2 text-sm text-ink outline-none placeholder:text-textMuted"/>
              {busy && pendingQuestion ? <button type="button" onClick={() => requestRef.current?.abort()} className="flex items-center gap-2 rounded-xl border border-indigoBrand px-3 py-2 text-xs font-semibold text-indigoBrand"><Square className="h-3.5 w-3.5"/> Stop</button> : <button type="submit" disabled={busy || !question.trim() || !historyLoaded} className="flex items-center gap-1.5 rounded-xl bg-royal-gradient px-4 py-2.5 text-sm font-semibold text-white shadow-sm disabled:opacity-50"><ArrowUp className="h-4 w-4"/> <span className="hidden sm:inline">Ask</span></button>}
            </form>
            <p className="mt-2 flex justify-center gap-1.5 text-[11px] text-textMuted"><ShieldCheck className="h-3.5 w-3.5"/> Read-only analysis · Review assumptions and results</p>
          </div>
        </div>
      </main>
      <aside className={`min-h-0 w-full shrink-0 overflow-y-auto border-borderSoft bg-surface p-4 lg:w-[245px] xl:w-[285px] lg:border-l ${mobileTab === "details" ? "block" : "hidden"} ${rightOpen ? "lg:block" : "lg:hidden"}`}>
        <h2 className="text-sm font-bold">Analysis details</h2><p className="mt-1 text-xs text-textMuted">Understand and review your results.</p>
        <div className="my-4 flex gap-1 rounded-lg bg-surfaceMuted p-1">{(["evidence","glossary","quality"] as const).map(tab => <button key={tab} onClick={() => setDetailsTab(tab)} className={`flex-1 rounded-md py-2 text-[11px] font-semibold capitalize ${detailsTab === tab ? "bg-surface text-ink shadow-sm" : "text-slateBlue"}`}>{tab}</button>)}</div>
        {detailsTab === "evidence" ? lastResult ? <div className="space-y-3"><div className="rounded-xl border border-borderSoft p-3"><p className="flex items-center gap-2 text-xs font-semibold"><ShieldCheck className="h-4 w-4 text-success"/>{lastResult.response.sql ? "Read-only SQL executed" : "Dataset profile answer"}</p><p className="mt-2 text-xs leading-relaxed text-textMuted">Execution succeeded. Review the assumptions to check that the result answers your question.</p><dl className="mt-3 grid grid-cols-2 gap-2 text-xs"><div className="rounded-lg bg-surfaceMuted p-2"><dt className="text-textMuted">Rows returned</dt><dd className="mt-1 text-lg font-bold tabular-nums">{lastResult.response.row_count}</dd></div><div className="rounded-lg bg-surfaceMuted p-2"><dt className="text-textMuted">SQL time</dt><dd className="mt-1 text-lg font-bold tabular-nums">{lastResult.response.sql ? lastResult.response.execution_time_ms.toFixed(1) + "ms" : "N/A"}</dd></div></dl></div>{lastResult.response.assumptions.length > 0 && <div className="rounded-xl border border-borderSoft p-3"><p className="text-xs font-bold">Assumptions</p><ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slateBlue">{lastResult.response.assumptions.map((a,i) => <li key={i}>{a}</li>)}</ul></div>}{lastResult.response.sql && <details className="rounded-xl border border-borderSoft p-3"><summary className="cursor-pointer text-xs font-bold">Executed SQL</summary><pre className="mt-3 whitespace-pre-wrap break-words rounded-lg bg-surfaceMuted p-2 text-[11px]">{lastResult.response.sql}</pre></details>}</div> : <p className="rounded-xl border border-dashed border-borderSoft p-4 text-xs leading-relaxed text-textMuted">Run a question to see its calculation, assumptions and execution details here.</p> : detailsTab === "quality" ? <DataQualityPanel quality={quality} /> : <div className="space-y-3">{!glossary.length ? <p className="rounded-xl border border-dashed border-borderSoft p-4 text-xs leading-relaxed text-textMuted">Your chosen definitions appear here and are reused for future questions.</p> : glossary.map(g => <div key={g.id} className="rounded-xl border border-borderSoft p-3"><p className="text-xs font-bold">{g.term}</p><p className="mt-1 break-words text-xs leading-relaxed text-slateBlue">{g.definition}</p></div>)}<Link href={`/glossary/${datasetId}`} className="flex items-center justify-center gap-2 rounded-xl border border-borderSoft px-3 py-2 text-xs font-semibold text-indigoBrand hover:bg-surfaceMuted"><BookOpen className="h-4 w-4" /> Manage glossary</Link></div>}
      </aside>
    </div>
  </div>;
}
