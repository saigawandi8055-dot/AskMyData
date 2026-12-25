"use client";

import { useState } from "react";
import { AlertTriangle, Check, FileSpreadsheet, X } from "lucide-react";
import type { PdfPreviewResponse } from "@/lib/types";

interface PdfPreviewCardProps {
  preview: PdfPreviewResponse;
  busy?: boolean;
  onCancel: () => void;
  onConfirm: (
    tables: {
      table_name: string;
      include: boolean;
      first_row_is_header: boolean;
      rows: string[][];
    }[]
  ) => void;
}

export function PdfPreviewCard({
  preview,
  busy = false,
  onCancel,
  onConfirm,
}: PdfPreviewCardProps) {
  const [selected, setSelected] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(preview.tables.map((t) => [t.id, true]))
  );
  const [headerFlags, setHeaderFlags] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(preview.tables.map((t) => [t.id, t.first_row_is_header]))
  );

  const selectedCount = preview.tables.filter((t) => selected[t.id]).length;

  return (
    <div className="mt-5 rounded-[20px] border border-indigoBrand/30 bg-surface p-5 shadow-soft space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-base font-bold text-ink flex items-center gap-2">
            <FileSpreadsheet className="h-4 w-4 text-indigoBrand" />
            Preview PDF tables from {preview.filename}
          </h3>
          <p className="text-xs text-textMuted">
            {preview.page_count} page{preview.page_count === 1 ? "" : "s"} scanned ·{" "}
            {preview.tables.length} table{preview.tables.length === 1 ? "" : "s"} detected
          </p>
        </div>
        <button
          type="button"
          onClick={onCancel}
          disabled={busy}
          className="inline-flex items-center gap-1 rounded-full border border-borderSoft px-3 py-1 text-xs font-medium text-slateBlue hover:bg-surfaceMuted"
        >
          <X className="h-3.5 w-3.5" /> Cancel
        </button>
      </div>

      <div className="rounded-2xl border border-goldAccent/50 bg-goldAccent/10 px-4 py-2.5 text-xs text-ink flex items-start gap-2">
        <AlertTriangle className="h-4 w-4 text-goldAccent shrink-0 mt-0.5" />
        <span>{preview.warning}</span>
      </div>

      {preview.merge_notes.length > 0 && (
        <div className="rounded-2xl border border-indigoBrand/30 bg-indigoBrand/10 px-4 py-2.5 text-xs text-ink space-y-1">
          {preview.merge_notes.map((note, idx) => (
            <div key={idx}>{note}</div>
          ))}
        </div>
      )}

      <div className="space-y-4">
        {preview.tables.map((tbl) => {
          const isIncluded = selected[tbl.id] ?? true;
          const firstIsHeader = headerFlags[tbl.id] ?? true;
          const headers =
            firstIsHeader && tbl.rows.length > 0
              ? tbl.rows[0]
              : tbl.columns.map((_, idx) => `col_${idx + 1}`);
          const bodyRows = (firstIsHeader ? tbl.rows.slice(1) : tbl.rows).slice(0, 10);

          return (
            <div
              key={tbl.id}
              className={`rounded-2xl border p-4 space-y-3 transition ${
                isIncluded ? "border-borderSoft bg-surfaceMuted/50" : "border-borderSoft opacity-60"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label className="inline-flex items-center gap-2 text-sm font-bold text-ink cursor-pointer">
                  <input
                    type="checkbox"
                    checked={isIncluded}
                    onChange={(e) =>
                      setSelected((prev) => ({ ...prev, [tbl.id]: e.target.checked }))
                    }
                    className="h-4 w-4 rounded accent-indigoBrand"
                  />
                  <span>{tbl.table_name}</span>
                  <span className="rounded-full bg-surface px-2 py-0.5 text-[11px] font-medium text-textMuted border border-borderSoft">
                    {tbl.merged
                      ? `Pages ${tbl.page_number}–${tbl.page_end} (merged)`
                      : `Page ${tbl.page_number}`}
                  </span>
                </label>

                <label className="inline-flex items-center gap-1.5 text-xs font-medium text-slateBlue cursor-pointer">
                  <input
                    type="checkbox"
                    checked={firstIsHeader}
                    onChange={(e) =>
                      setHeaderFlags((prev) => ({ ...prev, [tbl.id]: e.target.checked }))
                    }
                    className="h-3.5 w-3.5 rounded accent-indigoBrand"
                  />
                  First row is a header
                </label>
              </div>

              <div className="overflow-x-auto rounded-xl border border-borderSoft bg-surface">
                <table className="min-w-full divide-y divide-borderSoft text-xs">
                  <thead className="bg-surfaceMuted">
                    <tr>
                      {headers.map((h, i) => (
                        <th key={i} className="px-2.5 py-1.5 text-left font-semibold text-slateBlue">
                          {h || `col_${i + 1}`}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-borderSoft">
                    {bodyRows.map((r, rIdx) => (
                      <tr key={rIdx}>
                        {headers.map((_, cIdx) => (
                          <td key={cIdx} className="px-2.5 py-1 text-ink whitespace-nowrap">
                            {r[cIdx] || "—"}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="text-[11px] text-textMuted">
                Showing up to 10 preview rows ({tbl.row_count} total raw rows).
              </p>
            </div>
          );
        })}
      </div>

      <div className="flex items-center justify-end gap-3 pt-1">
        <button
          type="button"
          disabled={busy || selectedCount === 0}
          onClick={() =>
            onConfirm(
              preview.tables.map((t) => ({
                table_name: t.table_name,
                include: selected[t.id] ?? true,
                first_row_is_header: headerFlags[t.id] ?? true,
                rows: t.rows,
              }))
            )
          }
          className="inline-flex items-center gap-1.5 rounded-full bg-royal-gradient px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:opacity-95 disabled:opacity-50"
        >
          <Check className="h-4 w-4" />
          {busy ? "Loading tables..." : `Load ${selectedCount} selected table${selectedCount === 1 ? "" : "s"}`}
        </button>
      </div>
    </div>
  );
}
