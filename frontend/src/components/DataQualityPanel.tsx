"use client";

import { AlertCircle, CheckCircle2 } from "lucide-react";
import { humanizeColumn } from "@/lib/format";
import type { DataQualitySummary } from "@/lib/types";

export function DataQualityPanel({ quality }: { quality: DataQualitySummary | null }) {
  if (!quality) {
    return (
      <div className="rounded-lg border border-softGrey bg-surface p-4 text-xs text-mutedBlue animate-pulse">
        Loading data quality summary...
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-softGrey bg-surface p-4 space-y-3">
      <div className="flex flex-wrap items-center gap-2 justify-between">
        <h3 className="text-sm font-semibold text-navy">Data Quality Summary</h3>
        <span
          className={`rounded-full px-2 py-0.5 text-xs font-medium ${
            quality.overall_null_pct < 5
              ? "bg-tealAccent/15 text-tealAccent"
              : "bg-amber-50 text-amber-700"
          }`}
        >
          {quality.overall_null_pct.toFixed(1)}% missing overall
        </span>
      </div>
      <div className="grid grid-cols-3 gap-2 text-center">
        <div className="rounded-lg bg-surfaceMuted p-2">
          <div className="text-base font-bold text-navy">{quality.total_tables}</div>
          <div className="text-[11px] text-mutedBlue">Tables</div>
        </div>
        <div className="rounded-lg bg-surfaceMuted p-2">
          <div className="text-base font-bold text-navy">{quality.total_rows.toLocaleString()}</div>
          <div className="text-[11px] text-mutedBlue">Rows</div>
        </div>
        <div className="rounded-lg bg-surfaceMuted p-2">
          <div className="text-base font-bold text-navy">{quality.total_columns}</div>
          <div className="text-[11px] text-mutedBlue">Columns</div>
        </div>
      </div>

      {quality.duplicate_row_tables.length > 0 && <div className="rounded-lg border border-goldAccent bg-surfaceMuted p-2 text-xs text-slateBlue">Potential duplicate rows in {quality.duplicate_row_tables.map(humanizeColumn).join(", ")}.</div>}
      {quality.issues.length === 0 ? (
        <div className="flex items-center gap-2 text-xs text-tealAccent">
          <CheckCircle2 className="h-4 w-4" />
          No missing-value or constant-column issues detected.
        </div>
      ) : (
        <div className="space-y-1.5 max-h-48 overflow-y-auto">
          {quality.issues.map((iss, idx) => (
            <div
              key={`${iss.table}-${iss.column}-${idx}`}
              className="flex items-start gap-2 rounded-lg bg-offWhite px-2.5 py-1.5 text-xs"
            >
              <AlertCircle className="h-3.5 w-3.5 text-amber-500 shrink-0 mt-0.5" />
              <div>
                <span className="font-medium text-navy">
                  {humanizeColumn(iss.table)} · {humanizeColumn(iss.column)}
                </span>
                <span className="text-slateBlue"> — {iss.issue}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
