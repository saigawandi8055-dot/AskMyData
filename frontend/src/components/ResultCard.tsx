"use client";

import { useState } from "react";
import {
  AlertTriangle,
  Check,
  ChevronDown,
  ChevronUp,
  Code2,
  Download,
  FileText,
  ThumbsDown,
  ThumbsUp,
  Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import type { QueryResponse } from "@/lib/types";
import { ChartView } from "./ChartView";

interface ResultCardProps {
  datasetId: string;
  result: QueryResponse;
  onFeedback?: (historyId: string, verdict: "correct" | "wrong", note: string) => Promise<void>;
}

const CONFIDENCE_STYLES: Record<string, string> = {
  High: "bg-tealAccent/15 text-tealAccent border-tealAccent/30",
  Medium: "bg-amber-50 text-amber-700 border-amber-200",
  Low: "bg-rose-50 text-rose-700 border-rose-200",
};

export function ResultCard({ datasetId, result, onFeedback }: ResultCardProps) {
  const [showSql, setShowSql] = useState(false);
  const [feedbackSent, setFeedbackSent] = useState<"correct" | "wrong" | null>(null);
  const [showWrongNote, setShowWrongNote] = useState(false);
  const [note, setNote] = useState("");
  const [submittingFb, setSubmittingFb] = useState(false);

  const submitFb = async (verdict: "correct" | "wrong", fbNote = "") => {
    if (!result.history_id || !onFeedback) return;
    setSubmittingFb(true);
    try {
      await onFeedback(result.history_id, verdict, fbNote);
      setFeedbackSent(verdict);
      setShowWrongNote(false);
    } finally {
      setSubmittingFb(false);
    }
  };

  if (result.status === "blocked" || result.status === "error" || result.status === "unanswerable") {
    const tone =
      result.status === "blocked"
        ? "border-rose-200 bg-rose-50/70 text-rose-900"
        : result.status === "unanswerable"
        ? "border-amber-200 bg-amber-50/70 text-amber-900"
        : "border-softGrey bg-white text-navy";
    return (
      <div className={`rounded-xl border p-4 shadow-sm ${tone}`}>
        <div className="flex items-start gap-2.5">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <div className="text-sm">
            <p className="font-semibold capitalize">
              {result.status === "blocked"
                ? "Blocked by safety gate"
                : result.status === "unanswerable"
                ? "Cannot answer from this dataset"
                : "Query error"}
            </p>
            <p className="mt-1 opacity-90">{result.message}</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-softGrey bg-white p-5 shadow-sm space-y-4">
      {/* Header: explanation + badges */}
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="space-y-1 flex-1 min-w-[200px]">
          <p className="text-sm leading-relaxed text-navy">
            {result.explanation || "Here are the results for your question."}
          </p>
          {result.applied_glossary.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {result.applied_glossary.map((g) => (
                <span
                  key={g.term}
                  title={g.definition}
                  className="inline-flex items-center rounded-full bg-tealAccent/10 px-2 py-0.5 text-xs font-medium text-tealAccent"
                >
                  Glossary: {g.term}
                </span>
              ))}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5 shrink-0">
          {result.confidence_label && (
            <span
              className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${
                CONFIDENCE_STYLES[result.confidence_label] || CONFIDENCE_STYLES.Medium
              }`}
            >
              {result.confidence_label} confidence
            </span>
          )}
          {result.cached && (
            <span className="inline-flex items-center gap-1 rounded-full bg-softGrey px-2 py-0.5 text-xs text-slateBlue">
              <Zap className="h-3 w-3" /> Cached
            </span>
          )}
          {result.repair_attempts > 0 && (
            <span className="rounded-full bg-softGrey px-2 py-0.5 text-xs text-slateBlue">
              Auto-repaired ({result.repair_attempts})
            </span>
          )}
        </div>
      </div>

      {/* Warnings */}
      {result.warnings.length > 0 && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800 space-y-1">
          {result.warnings.map((w, idx) => (
            <div key={idx} className="flex items-start gap-1.5">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
              <span>{w}</span>
            </div>
          ))}
        </div>
      )}

      {/* Auto-selected chart */}
      {result.chart && result.chart.type !== "table" && result.rows.length > 0 && (
        <div className="rounded-lg border border-softGrey bg-offWhite p-3">
          <div className="mb-2 flex items-center justify-between text-xs text-mutedBlue">
            <span className="font-medium capitalize">{result.chart.type} chart</span>
            <span>{result.chart.reason}</span>
          </div>
          <ChartView chart={result.chart} rows={result.rows} />
        </div>
      )}

      {/* Result table */}
      {result.columns.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-softGrey">
          <table className="min-w-full divide-y divide-softGrey text-sm">
            <thead className="bg-softGrey/60">
              <tr>
                {result.columns.map((col) => (
                  <th
                    key={col}
                    className="whitespace-nowrap px-3 py-2 text-left text-xs font-semibold uppercase tracking-wide text-slateBlue"
                  >
                    {col}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-softGrey bg-white">
              {result.rows.slice(0, 50).map((row, idx) => (
                <tr key={idx} className="hover:bg-offWhite">
                  {result.columns.map((col) => (
                    <td key={col} className="whitespace-nowrap px-3 py-2 text-navy">
                      {row[col] === null || row[col] === undefined ? (
                        <span className="italic text-mutedBlue">null</span>
                      ) : (
                        String(row[col])
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <div className="flex items-center justify-between bg-offWhite px-3 py-1.5 text-xs text-mutedBlue">
            <span>
              {result.row_count} row{result.row_count === 1 ? "" : "s"}
              {result.truncated ? " (capped at limit)" : ""}
              {result.rows.length > 50 ? " · showing first 50" : ""}
            </span>
            <span>{result.execution_time_ms.toFixed(1)} ms</span>
          </div>
        </div>
      )}

      {/* Assumptions */}
      {result.assumptions.length > 0 && (
        <div className="text-xs text-slateBlue">
          <span className="font-semibold text-navy">Assumptions: </span>
          {result.assumptions.join(" · ")}
        </div>
      )}

      {/* Collapsible SQL */}
      {result.sql && (
        <div>
          <button
            type="button"
            onClick={() => setShowSql((s) => !s)}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slateBlue hover:text-navy"
          >
            <Code2 className="h-3.5 w-3.5" />
            {showSql ? "Hide SQL" : "View SQL"}
            {showSql ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
          {showSql && (
            <pre className="mt-2 overflow-x-auto rounded-lg bg-navy p-3 text-xs text-offWhite">
              <code>{result.sql}</code>
            </pre>
          )}
        </div>
      )}

      {/* Footer actions: Feedback + Exports */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-softGrey pt-3">
        <div className="flex items-center gap-2">
          {feedbackSent ? (
            <span className="inline-flex items-center gap-1 text-xs font-medium text-tealAccent">
              <Check className="h-3.5 w-3.5" />
              {feedbackSent === "correct"
                ? "Marked correct & saved for future examples"
                : "Marked wrong & logged for review"}
            </span>
          ) : (
            <>
              <span className="text-xs text-mutedBlue">Was this right?</span>
              <button
                type="button"
                disabled={submittingFb || !result.history_id}
                onClick={() => submitFb("correct")}
                className="inline-flex items-center gap-1 rounded-lg border border-softGrey px-2.5 py-1 text-xs font-medium text-navy hover:border-tealAccent hover:text-tealAccent"
              >
                <ThumbsUp className="h-3.5 w-3.5" /> Correct
              </button>
              <button
                type="button"
                disabled={submittingFb || !result.history_id}
                onClick={() => setShowWrongNote((v) => !v)}
                className="inline-flex items-center gap-1 rounded-lg border border-softGrey px-2.5 py-1 text-xs font-medium text-navy hover:border-rose-400 hover:text-rose-600"
              >
                <ThumbsDown className="h-3.5 w-3.5" /> Wrong
              </button>
            </>
          )}
        </div>

        {result.history_id && (
          <div className="flex items-center gap-1.5">
            <a
              href={api.exportUrl(datasetId, result.history_id, "csv")}
              className="inline-flex items-center gap-1 rounded-lg border border-softGrey px-2.5 py-1 text-xs text-slateBlue hover:bg-softGrey"
            >
              <Download className="h-3 w-3" /> CSV
            </a>
            <a
              href={api.exportUrl(datasetId, result.history_id, "pdf")}
              className="inline-flex items-center gap-1 rounded-lg border border-softGrey px-2.5 py-1 text-xs text-slateBlue hover:bg-softGrey"
            >
              <FileText className="h-3 w-3" /> PDF Report
            </a>
          </div>
        )}
      </div>

      {showWrongNote && (
        <div className="flex flex-col sm:flex-row gap-2 pt-1">
          <input
            type="text"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Optional: what should the answer have been?"
            className="flex-1 rounded-lg border border-softGrey px-3 py-1.5 text-xs focus:border-tealAccent focus:outline-none"
          />
          <button
            type="button"
            disabled={submittingFb}
            onClick={() => submitFb("wrong", note)}
            className="rounded-lg bg-navy px-3 py-1.5 text-xs font-medium text-white hover:bg-slateBlue"
          >
            Save note
          </button>
        </div>
      )}
    </div>
  );
}
