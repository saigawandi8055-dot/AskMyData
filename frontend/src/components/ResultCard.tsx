"use client";

import { useMemo, useState } from "react";
import {
  AlertTriangle,
  Check,
  ChevronDown,
  ChevronUp,
  Code2,
  Copy,
  Download,
  FileText,
  ThumbsDown,
  ThumbsUp,
  Zap,
  ArrowUpRight,
  MessageSquare,
  RefreshCw,
  Search,
} from "lucide-react";
import { api } from "@/lib/api";
import { formatCellValue, humanizeColumn, isNumericColumn, rowsToTsv } from "@/lib/format";
import type { QueryResponse } from "@/lib/types";
import { ChartView } from "./ChartView";
import { InfoTooltip } from "./InfoTooltip";
import { RichAnswer } from "./RichAnswer";

interface ResultCardProps {
  datasetId: string;
  result: QueryResponse;
  onFeedback?: (historyId: string, verdict: "correct" | "wrong", note: string) => Promise<void>;
  onFollowUp?: () => void;
  onAskSuggestion?: (question: string) => void;
  onRetry?: () => void;
}

const CONFIDENCE_STYLES: Record<string, string> = {
  High: "bg-success/15 text-success border-success/30",
  Medium: "bg-goldAccent/20 text-ink border-goldAccent/50",
  Low: "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/50 dark:text-rose-200 dark:border-rose-800",
};

export function ResultCard({ datasetId, result, onFeedback, onFollowUp, onAskSuggestion, onRetry }: ResultCardProps) {
  const [showSql, setShowSql] = useState(false);
  const [feedbackSent, setFeedbackSent] = useState<"correct" | "wrong" | null>(result.history_feedback ?? null);
  const [showWrongNote, setShowWrongNote] = useState(false);
  const [note, setNote] = useState("");
  const [submittingFb, setSubmittingFb] = useState(false);
  const [copied, setCopied] = useState(false);
  const [actionError, setActionError] = useState("");
  const [showDetailed, setShowDetailed] = useState(false);
  const [tableSearch, setTableSearch] = useState("");
  const [sort, setSort] = useState<{ column: string; desc: boolean } | null>(null);
  const [page, setPage] = useState(0);
  const explanation = result.explanation || "Here are the results for your question.";
  const structured = /^### Direct Answer\s*\n/i.test(explanation);
  const sections = explanation.split(/\n(?=### )/);
  const direct = structured ? sections[0].replace(/^### Direct Answer\s*\n/i, "").trim() : explanation;
  const extra = structured ? sections.slice(1).join("\n") : "";
  const suggested = (explanation.split("**Suggested next questions:**")[1] || "").split(/\n### /)[0].split("\n").filter(l => /^- /.test(l)).slice(0, 2).map(l => l.replace(/^- /, "").replace(/`/g, ""));
  const filteredRows = useMemo(() => {
    const q = tableSearch.trim().toLowerCase();
    const filtered = result.rows.filter(row => !q || result.columns.some(c => String(row[c] ?? "").toLowerCase().includes(q)));
    if (sort) filtered.sort((a,b) => {
      const av = a[sort.column], bv = b[sort.column];
      if (av == null) return bv == null ? 0 : 1;
      if (bv == null) return -1;
      const compare = typeof av === "number" && typeof bv === "number" ? av-bv : String(av).localeCompare(String(bv), undefined, { numeric:true });
      return sort.desc ? -compare : compare;
    });
    return filtered;
  }, [result.rows, result.columns, tableSearch, sort]);
  const pageCount = Math.max(1, Math.ceil(filteredRows.length / 20));
  const activePage = Math.min(page, pageCount - 1);


  const numericCols = useMemo(() => {
    const set = new Set<string>();
    for (const col of result.columns) {
      if (isNumericColumn(col, result.rows)) set.add(col);
    }
    return set;
  }, [result.columns, result.rows]);

  const submitFb = async (verdict: "correct" | "wrong", fbNote = "") => {
    if (!result.history_id || !onFeedback) return;
    setSubmittingFb(true);
    try {
      await onFeedback(result.history_id, verdict, fbNote);
      setFeedbackSent(verdict);
      setShowWrongNote(false);
      setActionError("");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not save feedback.");
    } finally {
      setSubmittingFb(false);
    }
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(rowsToTsv(result.columns, result.rows));
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setActionError("Clipboard permission was denied. Try downloading the CSV instead.");
    }
  };

  if (result.status === "blocked" || result.status === "error" || result.status === "unanswerable") {
    const tone =
      result.status === "blocked"
        ? "border-rose-200 bg-rose-50/80 text-rose-900 dark:border-rose-900/50 dark:bg-rose-950/40 dark:text-rose-100"
        : result.status === "unanswerable"
        ? "border-goldAccent/50 bg-goldAccent/10 text-ink"
        : "border-borderSoft bg-surface text-ink";
    return (
      <div className={`rounded-[20px] border p-5 shadow-sm ${tone}`}>
        <div className="flex items-start gap-3">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
          <div className="text-sm leading-relaxed">
            <p className="font-bold">
              {result.status === "blocked"
                ? "Blocked by safety gate"
                : result.status === "unanswerable"
                ? "Cannot answer from this dataset"
                : "Could not complete this request"}
            </p>
            <p className="mt-1 opacity-90">
              {result.message || "Try rephrasing your question or check your dataset columns."}
            </p>
            {result.status === "error" && onRetry && <button type="button" onClick={onRetry} className="mt-3 inline-flex items-center gap-1.5 rounded-lg border border-borderSoft px-3 py-2 text-xs font-semibold text-indigoBrand"><RefreshCw className="h-3.5 w-3.5"/> Retry</button>}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-w-0 rounded-[20px] border border-borderSoft bg-surface p-5 sm:p-6 shadow-soft space-y-4 [overflow-wrap:anywhere]">
      <div className="flex items-center gap-2 text-xs font-semibold text-slateBlue"><div className="grid h-7 w-7 place-items-center rounded-lg bg-royal-gradient text-white"><Zap className="h-3.5 w-3.5"/></div> AskMyData <span className="ml-auto text-textMuted">{result.cached ? "Cached result" : result.answered_without_ai ? "Local calculation" : result.demo_answer ? "Sample answer" : "Analysis result"}</span></div>
      {result.message && result.cached && <p className="rounded-lg bg-surfaceMuted px-3 py-2 text-xs leading-relaxed text-slateBlue">{result.message}</p>}
      {/* 1. Answer first + confidence badge */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1.5 flex-1 min-w-0">
          <RichAnswer
            content={direct}
            className="text-ink max-w-[72ch] font-medium"
          />
          {result.applied_glossary.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 pt-1">
              <span className="inline-flex items-center gap-1 text-[11px] font-medium text-textMuted">
                Glossary
                <InfoTooltip
                  label="What is the glossary?"
                  text="Your saved business definitions. Once you clarify a vague term, it is reused automatically in future questions."
                />
              </span>
              {result.applied_glossary.map((g) => (
                <span
                  key={g.term}
                  title={g.definition}
                  className="inline-flex items-center rounded-full bg-indigoBrand/10 px-2.5 py-0.5 text-xs font-semibold text-indigoBrand"
                >
                  {g.term}
                </span>
              ))}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5 shrink-0">
          {result.confidence_label && (
            <span
              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs font-semibold ${
                CONFIDENCE_STYLES[result.confidence_label] || CONFIDENCE_STYLES.Medium
              }`}
            >
              {result.confidence_label} confidence
              <InfoTooltip
                label="What does confidence mean?"
                text="An estimate supplied by the model or deterministic planner. It is not an independently measured probability of correctness."
              />
            </span>
          )}
          {result.answered_without_ai && (
            <span className="inline-flex items-center gap-1 rounded-full border border-success/30 bg-success/10 px-2.5 py-1 text-xs font-semibold text-success">
              Answered without AI
            </span>
          )}
          {result.demo_answer && (
            <span className="inline-flex items-center gap-1 rounded-full border border-goldAccent/60 bg-goldAccent/20 px-2.5 py-1 text-xs font-semibold text-ink">
              Demo answer
            </span>
          )}
          {result.cached && (
            <span className="inline-flex items-center gap-1 rounded-full bg-surfaceMuted px-2.5 py-1 text-xs font-medium text-slateBlue">
              <Zap className="h-3 w-3 text-goldAccent" /> Cached
            </span>
          )}
          {result.repair_attempts > 0 && (
            <span className="rounded-full bg-surfaceMuted px-2.5 py-1 text-xs font-medium text-slateBlue">
              Auto-repaired ({result.repair_attempts})
            </span>
          )}
        </div>
      </div>

      {/* Warnings */}
      {result.warnings.length > 0 && (
        <div className="rounded-2xl border border-goldAccent/50 bg-goldAccent/10 px-3.5 py-2.5 text-xs text-ink space-y-1">
          {result.warnings.map((w, idx) => (
            <div key={idx} className="flex items-start gap-2">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5 text-goldAccent" />
              <span>{w}</span>
            </div>
          ))}
        </div>
      )}

      {/* 2. Chart */}
      {result.chart && result.chart.type !== "table" && result.rows.length > 0 && (
        <div className="rounded-2xl border border-borderSoft bg-surfaceMuted p-4">
          <ChartView chart={result.chart} rows={result.rows} />
        </div>
      )}

      {/* 3. Neat formatted table with sticky header & right-aligned numbers */}
      {result.columns.length > 0 && (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold text-textMuted">
              {result.row_count.toLocaleString()} row{result.row_count === 1 ? "" : "s"}
              {result.truncated ? " (capped at limit)" : ""}
              {result.sql ? ` · SQL ${result.execution_time_ms.toFixed(1)} ms` : ""}
              {result.client_elapsed_ms !== undefined ? ` · response ${(result.client_elapsed_ms / 1000).toFixed(2)}s` : ""}
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1 rounded-full border border-borderSoft bg-surface px-3 py-1 text-xs font-medium text-ink hover:bg-surfaceMuted transition"
              >
                {copied ? <Check className="h-3.5 w-3.5 text-success" /> : <Copy className="h-3.5 w-3.5" />}
                {copied ? "Copied" : "Copy"}
              </button>
              {result.history_id && (
                <>
                  <a
                    href={api.exportUrl(datasetId, result.history_id, "csv")}
                    className="inline-flex items-center gap-1 rounded-full border border-borderSoft bg-surface px-3 py-1 text-xs font-medium text-ink hover:bg-surfaceMuted transition"
                  >
                    <Download className="h-3.5 w-3.5" /> Download CSV
                  </a>
                  <a
                    href={api.exportUrl(datasetId, result.history_id, "pdf")}
                    className="inline-flex items-center gap-1 rounded-full border border-borderSoft bg-surface px-3 py-1 text-xs font-medium text-slateBlue hover:bg-surfaceMuted transition"
                  >
                    <FileText className="h-3.5 w-3.5" /> PDF
                  </a>
                </>
              )}
            </div>
          </div>

          <label className="flex items-center gap-2 rounded-xl border border-borderSoft bg-surfaceMuted px-3 py-2"><Search className="h-4 w-4 text-textMuted"/><input aria-label="Search returned rows" placeholder="Search returned rows" value={tableSearch} onChange={e => {setTableSearch(e.target.value);setPage(0);}} className="w-full min-w-0 bg-transparent text-xs text-ink outline-none placeholder:text-textMuted"/></label>
          <div className="max-h-80 overflow-auto rounded-2xl border border-borderSoft">
            <table className="min-w-full divide-y divide-borderSoft text-sm">
              <thead className="sticky top-0 z-10 bg-surfaceMuted">
                <tr>
                  {result.columns.map((col) => {
                    const isNum = numericCols.has(col);
                    return (
                      <th
                        key={col}
                        className={`whitespace-nowrap px-3.5 py-2.5 text-xs font-semibold text-slateBlue ${
                          isNum ? "text-right" : "text-left"
                        }`}
                      >
                        <button type="button" onClick={() => {setSort(s => ({column:col,desc:s?.column === col ? !s.desc : false}));setPage(0);}} className="inline-flex items-center gap-1 hover:text-indigoBrand">{humanizeColumn(col)}{sort?.column === col && (sort.desc ? <ChevronDown className="h-3 w-3"/> : <ChevronUp className="h-3 w-3"/>)}</button>
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSoft bg-surface">
                {filteredRows.slice(activePage * 20, (activePage + 1) * 20).map((row, idx) => (
                  <tr key={idx} className="hover:bg-surfaceMuted/60 transition-colors">
                    {result.columns.map((col) => {
                      const isNum = numericCols.has(col);
                      const val = row[col];
                      return (
                        <td
                          key={col}
                          className={`whitespace-nowrap px-3.5 py-2 text-ink ${
                            isNum ? "text-right tabular-nums font-medium" : "text-left"
                          }`}
                        >
                          {val === null || val === undefined ? (
                            <span className="italic text-textMuted">—</span>
                          ) : (
                            formatCellValue(col, val)
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-textMuted"><span>{filteredRows.length ? `${activePage * 20 + 1}–${Math.min((activePage + 1) * 20, filteredRows.length)} of ${filteredRows.length} returned rows` : "No matching rows"}</span><div className="flex gap-2"><button disabled={activePage === 0} onClick={() => setPage(activePage - 1)} className="rounded-lg border border-borderSoft px-2.5 py-1 disabled:opacity-40">Previous</button><button disabled={activePage + 1 >= pageCount} onClick={() => setPage(activePage + 1)} className="rounded-lg border border-borderSoft px-2.5 py-1 disabled:opacity-40">Next</button></div></div>
        </div>
      )}
      {extra && <div className="rounded-xl border border-borderSoft"><button type="button" aria-expanded={showDetailed} onClick={() => setShowDetailed(v => !v)} className="flex w-full items-center justify-between p-3 text-left text-sm font-semibold text-indigoBrand">{showDetailed ? "Hide detailed explanation" : "Understand the analysis"}{showDetailed ? <ChevronUp className="h-4 w-4"/> : <ChevronDown className="h-4 w-4"/>}</button>{showDetailed && <div className="border-t border-borderSoft p-4"><RichAnswer content={extra}/></div>}</div>}
      {suggested.length > 0 && onAskSuggestion && <div className="space-y-2"><p className="text-xs font-semibold text-textMuted">Explore next</p><div className="flex flex-wrap gap-2">{suggested.map(s => <button key={s} onClick={() => onAskSuggestion(s)} className="inline-flex items-center gap-1.5 rounded-lg border border-borderSoft bg-surfaceMuted px-3 py-2 text-left text-xs font-medium text-indigoBrand hover:border-indigoBrand">{s}<ArrowUpRight className="h-3.5 w-3.5 shrink-0"/></button>)}</div></div>}


      {/* Assumptions with tooltip */}
      {result.assumptions.length > 0 && (
        <div className="flex items-start gap-1.5 text-xs text-slateBlue">
          <span className="inline-flex items-center gap-1 font-semibold text-ink shrink-0">
            Assumptions
            <InfoTooltip
              label="What are assumptions?"
              text="Extra choices the assistant made when building your query, such as date sorting, NULL handling, or grouping."
            />
            :
          </span>
          <span>{result.assumptions.join(" · ")}</span>
        </div>
      )}

      {/* 4. Collapsible View SQL */}
      {result.sql && (
        <div>
          <button
            type="button"
            onClick={() => setShowSql((s) => !s)}
            className="inline-flex items-center gap-1.5 rounded-full bg-surfaceMuted px-3 py-1.5 text-xs font-semibold text-indigoBrand hover:bg-indigoBrand/10 transition"
          >
            <Code2 className="h-3.5 w-3.5" />
            {showSql ? "Hide SQL" : "View SQL"}
            {showSql ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
          {showSql && (
            <pre className="mt-2 overflow-x-auto rounded-2xl bg-[#1E1B4B] p-4 text-xs leading-relaxed text-[#F5F3FF]">
              <code>{result.sql}</code>
            </pre>
          )}
        </div>
      )}

      {onFollowUp && result.sql && result.history_id && <button type="button" onClick={onFollowUp} className="inline-flex items-center gap-1.5 rounded-xl border border-borderSoft px-3 py-2 text-xs font-semibold text-indigoBrand hover:bg-surfaceMuted"><MessageSquare className="h-3.5 w-3.5"/> Ask about this result</button>}
      {actionError && <p role="alert" className="text-xs text-rose-600 dark:text-rose-300">{actionError}</p>}
      {/* 5. Feedback buttons */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-borderSoft pt-3">
        <div className="flex flex-wrap items-center gap-2">
          {feedbackSent ? (
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-success">
              <Check className="h-4 w-4" />
              {feedbackSent === "correct"
                ? "Marked correct & saved for future examples"
                : "Marked wrong & logged for review"}
            </span>
          ) : (
            <>
              <span className="text-xs font-medium text-textMuted">Was this answer right?</span>
              <button
                type="button"
                disabled={submittingFb || !result.history_id}
                onClick={() => submitFb("correct")}
                className="inline-flex items-center gap-1.5 rounded-full border border-borderSoft bg-surface px-3.5 py-1.5 text-xs font-semibold text-ink hover:border-success hover:text-success transition"
              >
                <ThumbsUp className="h-3.5 w-3.5" /> Correct
              </button>
              <button
                type="button"
                disabled={submittingFb || !result.history_id}
                onClick={() => setShowWrongNote((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-full border border-borderSoft bg-surface px-3.5 py-1.5 text-xs font-semibold text-ink hover:border-rose-400 hover:text-rose-600 transition"
              >
                <ThumbsDown className="h-3.5 w-3.5" /> Wrong
              </button>
            </>
          )}
        </div>
      </div>

      {showWrongNote && (
        <div className="flex flex-col sm:flex-row gap-2 pt-1">
          <input
            type="text"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Optional: tell us what the answer should have been"
            className="flex-1 rounded-full border border-borderSoft bg-surfaceMuted px-4 py-2 text-xs text-ink placeholder:text-textMuted focus:border-indigoBrand focus:bg-surface focus:outline-none"
          />
          <button
            type="button"
            disabled={submittingFb}
            onClick={() => submitFb("wrong", note)}
            className="rounded-full bg-royal-gradient px-4 py-2 text-xs font-semibold text-white hover:opacity-95"
          >
            Save note
          </button>
        </div>
      )}
    </div>
  );
}
