"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { AlertTriangle, Clock, Download, FileText } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { api } from "@/lib/api";
import type { DatasetSummary, HistoryItem, WrongFeedbackItem } from "@/lib/types";

export default function HistoryPage() {
  const { id: datasetId } = useParams<{ id: string }>();
  const [dataset, setDataset] = useState<DatasetSummary | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [wrongItems, setWrongItems] = useState<WrongFeedbackItem[]>([]);

  useEffect(() => {
    Promise.all([
      api.getSchema(datasetId),
      api.history(datasetId),
      api.wrongFeedback(datasetId),
    ]).then(([ds, h, w]) => {
      setDataset(ds);
      setHistory(h);
      setWrongItems(w);
    });
  }, [datasetId]);

  return (
    <div className="min-h-screen flex flex-col bg-offWhite">
      <Navbar datasetId={datasetId} datasetName={dataset?.name} />
      <main className="mx-auto w-full max-w-5xl px-4 py-8 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-ink flex items-center gap-2">
            <Clock className="h-6 w-6 text-indigoBrand" />
            Query History &amp; Review Queue
          </h1>
          <p className="mt-1 text-sm text-slateBlue">
            Review every question asked on this dataset, download past answers, and inspect items
            flagged for improvement.
          </p>
        </div>

        {wrongItems.length > 0 && (
          <section className="rounded-xl border border-amber-200 bg-amber-50/70 p-4 space-y-2">
            <h2 className="text-sm font-semibold text-amber-900 flex items-center gap-1.5">
              <AlertTriangle className="h-4 w-4" />
              Flagged as Wrong ({wrongItems.length}) — Eval Review Queue
            </h2>
            {wrongItems.map((w) => (
              <div key={w.id} className="rounded-lg bg-white p-3 text-xs border border-amber-100">
                <div className="font-semibold text-navy">{w.question}</div>
                {w.note && <div className="mt-1 text-slateBlue">Note: {w.note}</div>}
                {w.sql && (
                  <pre className="mt-1.5 overflow-x-auto rounded bg-offWhite p-2 text-[11px] text-navy">
                    {w.sql}
                  </pre>
                )}
              </div>
            ))}
          </section>
        )}

        {history.length === 0 ? (
          <div className="rounded-xl border border-softGrey bg-white p-8 text-center text-sm text-mutedBlue">
            No queries run on this dataset yet.
          </div>
        ) : (
          <div className="space-y-3">
            {history.map((item) => (
              <div key={item.id} className="rounded-xl border border-softGrey bg-white p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-navy text-sm">{item.question}</span>
                  <div className="flex items-center gap-1.5 text-xs">
                    <span className="rounded-full bg-softGrey px-2 py-0.5 text-slateBlue capitalize">
                      {item.status}
                    </span>
                    {item.cached && (
                      <span className="rounded-full bg-tealAccent/10 px-2 py-0.5 text-tealAccent">
                        cached
                      </span>
                    )}
                    {item.feedback && (
                      <span
                        className={`rounded-full px-2 py-0.5 ${
                          item.feedback === "correct"
                            ? "bg-tealAccent/15 text-tealAccent"
                            : "bg-rose-50 text-rose-700"
                        }`}
                      >
                        {item.feedback}
                      </span>
                    )}
                    <span className="text-mutedBlue">{item.execution_time_ms.toFixed(1)} ms</span>
                  </div>
                </div>
                {item.explanation && <p className="text-xs text-slateBlue">{item.explanation}</p>}
                {item.sql && (
                  <pre className="overflow-x-auto rounded-lg bg-offWhite p-2.5 text-[11px] text-navy">
                    {item.sql}
                  </pre>
                )}
                {item.status === "answer" && (
                  <div className="flex items-center gap-2 pt-1">
                    <a
                      href={api.exportUrl(datasetId, item.id, "csv")}
                      className="inline-flex items-center gap-1 rounded border border-softGrey px-2 py-1 text-xs text-slateBlue hover:bg-softGrey"
                    >
                      <Download className="h-3 w-3" /> CSV
                    </a>
                    <a
                      href={api.exportUrl(datasetId, item.id, "pdf")}
                      className="inline-flex items-center gap-1 rounded border border-softGrey px-2 py-1 text-xs text-slateBlue hover:bg-softGrey"
                    >
                      <FileText className="h-3 w-3" /> PDF
                    </a>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
