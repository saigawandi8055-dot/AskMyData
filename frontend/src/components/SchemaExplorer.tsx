"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowDown, Check, ChevronDown, ChevronRight, CircleHelp, Database, Eye, Key, Link2, Search, Table2, X } from "lucide-react";
import type { Relationship, TableProfile, TablePreview } from "@/lib/types";
import { api } from "@/lib/api";
import { formatCellValue, humanizeColumn } from "@/lib/format";

interface SchemaExplorerProps {
  datasetId: string;
  tables: TableProfile[];
  relationships: Relationship[];
  onToggleConfirmRelationship?: (relId: string) => Promise<void>;
}

const TYPE_BADGE: Record<string, string> = {
  numeric: "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-200",
  date: "bg-violet-100 text-violet-800 dark:bg-violet-950 dark:text-violet-200",
  text: "bg-surfaceMuted text-slateBlue",
  boolean: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200",
};

export function SchemaExplorer({ datasetId, tables, relationships, onToggleConfirmRelationship }: SchemaExplorerProps) {
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const [search, setSearch] = useState("");
  const [showRelationships, setShowRelationships] = useState(true);
  const [preview, setPreview] = useState<TableProfile | null>(null);
  const [previewData, setPreviewData] = useState<TablePreview | null>(null);
  const [previewError, setPreviewError] = useState("");
  const [reviewError, setReviewError] = useState("");
  const [reviewing, setReviewing] = useState<string | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    if (!preview) return;
    const controller = new AbortController();
    setPreviewData(null);
    setPreviewError("");
    dialog.current?.showModal();
    api.previewTable(datasetId, preview.name, controller.signal).then(setPreviewData).catch((error) => {
      if (!controller.signal.aborted) setPreviewError(error instanceof Error ? error.message : "Could not load the preview.");
    });
    return () => controller.abort();
  }, [datasetId, preview]);

  const q = search.trim().toLowerCase();
  const matches = (value: string) => value.toLowerCase().includes(q) || humanizeColumn(value).toLowerCase().includes(q);
  const displayed = tables.filter(t => !q || matches(t.name) || t.columns.some(c => matches(c.name)));
  return (
    <div className="space-y-5">
      <label className="flex items-center gap-2 rounded-xl border border-borderSoft bg-surface px-3 py-2.5 focus-within:border-indigoBrand">
        <Search className="h-4 w-4 shrink-0 text-textMuted" />
        <input value={search} onChange={e => setSearch(e.target.value)} placeholder="Find a table or field" aria-label="Search tables and fields" className="min-w-0 flex-1 bg-transparent text-xs text-ink outline-none placeholder:text-textMuted" />
        {q && <button type="button" aria-label="Clear search" onClick={() => setSearch("")}><X className="h-3.5 w-3.5" /></button>}
      </label>
      <section>
        <div className="mb-2 flex items-center justify-between">
          <h3 className="flex items-center gap-2 text-xs font-semibold text-slateBlue"><Database className="h-3.5 w-3.5" /> Tables <span className="rounded-full bg-surfaceMuted px-1.5 text-textMuted">{tables.length}</span></h3>
          <button type="button" className="text-[11px] font-medium text-indigoBrand" onClick={() => setOpen(open && Object.values(open).some(Boolean) ? {} : Object.fromEntries(tables.map(t => [t.name, true])))}>{Object.values(open).some(Boolean) ? "Collapse all" : "Expand all"}</button>
        </div>
        <div className="space-y-2">
          {displayed.map(tbl => {
            const expanded = !!open[tbl.name] || (!!q && !matches(tbl.name));
            return <article key={tbl.name} className="overflow-hidden rounded-xl border border-borderSoft bg-surface shadow-sm">
              <button type="button" onClick={() => setOpen(p => ({ ...p, [tbl.name]: !expanded }))} aria-expanded={expanded} className="flex w-full items-center gap-2.5 p-3 text-left transition hover:bg-surfaceMuted">
                <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-surfaceMuted text-indigoBrand"><Table2 className="h-4 w-4" /></span>
                <span className="min-w-0 flex-1"><span title={tbl.name} className="block truncate text-xs font-bold text-ink">{humanizeColumn(tbl.name)}</span><span className="block text-[11px] text-textMuted">{tbl.row_count.toLocaleString()} rows · {tbl.columns.length} fields</span></span>
                {expanded ? <ChevronDown className="h-4 w-4 shrink-0 text-textMuted" /> : <ChevronRight className="h-4 w-4 shrink-0 text-textMuted" />}
              </button>
              {expanded && <div className="border-t border-borderSoft px-2.5 py-2">
                <button type="button" onClick={() => setPreview(tbl)} className="mb-2 flex w-full items-center justify-center gap-2 rounded-lg bg-surfaceMuted py-2 text-xs font-semibold text-indigoBrand hover:underline"><Eye className="h-3.5 w-3.5" /> Preview data</button>
                {(q && !matches(tbl.name) ? tbl.columns.filter(c => matches(c.name)) : tbl.columns).map(col => <details key={col.name} className="group border-b border-borderSoft last:border-b-0">
                  <summary className="flex cursor-pointer list-none items-center gap-1.5 py-2 text-xs hover:text-indigoBrand">
                    {col.is_primary_key_candidate && <span title="Possible primary key"><Key className="h-3 w-3 shrink-0 text-amber-500" /></span>}
                    <span title={col.name} className="min-w-0 flex-1 truncate font-medium text-ink">{humanizeColumn(col.name)}</span>
                    <span className={`rounded-md px-1.5 py-0.5 text-[10px] font-medium ${TYPE_BADGE[col.type] || TYPE_BADGE.text}`}>{col.type === "numeric" ? "Number" : humanizeColumn(col.type)}</span>
                    <ChevronRight className="h-3 w-3 shrink-0 text-textMuted group-open:rotate-90" />
                  </summary>
                  <div className="mb-2 space-y-1 rounded-lg bg-surfaceMuted p-2 text-[11px] leading-relaxed text-slateBlue">
                    <p className="[overflow-wrap:anywhere] font-mono text-textMuted">{col.name}</p>
                    <p>{col.distinct_count.toLocaleString()} distinct values · {col.null_pct.toFixed(1)}% missing</p>
                    {!!col.sample_values.length && <p className="[overflow-wrap:anywhere]">Examples: {col.sample_values.slice(0, 3).join(", ")}</p>}
                  </div>
                </details>)}
              </div>}
            </article>;
          })}
          {!displayed.length && <p className="rounded-xl border border-dashed border-borderSoft p-3 text-xs text-textMuted">No matching tables or fields.</p>}
        </div>
      </section>
      <section>
        <button type="button" aria-expanded={showRelationships} onClick={() => setShowRelationships(s => !s)} className="flex w-full items-center gap-2 text-xs font-semibold text-slateBlue">
          <Link2 className="h-4 w-4 text-indigoBrand" /> Relationships <span className="rounded-full bg-surfaceMuted px-1.5">{relationships.length}</span><span className="ml-auto">{showRelationships ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}</span>
        </button>
        {showRelationships && <div className="mt-3 space-y-2">
          {relationships.length === 0 && <p className="text-xs leading-relaxed text-textMuted">No matching table keys detected.</p>}
          {relationships.map(rel => {
            const userConfirmed = rel.source === "user" && rel.confirmed;
            const status = userConfirmed ? "Reviewed by you" : rel.source === "auto" && rel.confirmed ? "Auto-detected · active" : rel.source === "user" ? "Disabled by you" : "Suggested";
            return <article key={rel.id} className="space-y-2 rounded-xl border border-borderSoft bg-surface p-3 shadow-sm">
              {[{ table: rel.from_table, column: rel.from_column }, { table: rel.to_table, column: rel.to_column }].map((node, i) => <div key={i}>
                {i > 0 && <div className="flex items-center gap-2 py-1 pl-2 text-textMuted"><ArrowDown className="h-3 w-3" /><span className="text-[10px]">matches</span></div>}
                <div className="flex items-center gap-2 rounded-lg bg-surfaceMuted p-2" title={`${node.table}.${node.column}`}>
                  <Table2 className="h-3.5 w-3.5 shrink-0 text-indigoBrand" /><div className="min-w-0 flex-1"><p className="[overflow-wrap:anywhere] text-xs font-semibold text-ink">{humanizeColumn(node.table)}</p><p className="[overflow-wrap:anywhere] text-[11px] text-textMuted">{humanizeColumn(node.column)}</p></div>
                </div>
              </div>)}
              <p className="flex items-center gap-1 text-[11px] text-textMuted" title="Overlap of sampled distinct source key values with sampled target key values (up to 5,000 per column). Not proof of a valid relationship."><CircleHelp className="h-3.5 w-3.5 shrink-0"/> {Math.round(rel.overlap_ratio * 100)}% sampled key overlap</p>
              <p className={`flex items-center gap-1 text-[11px] font-medium ${userConfirmed ? "text-success" : "text-slateBlue"}`}>{userConfirmed && <Check className="h-3 w-3" />}{status}</p>
              {onToggleConfirmRelationship && <button type="button" disabled={reviewing !== null} onClick={async () => {
                setReviewing(rel.id); setReviewError("");
                try { await onToggleConfirmRelationship(rel.id); } catch (error) { setReviewError(error instanceof Error ? error.message : "Could not update relationship."); } finally { setReviewing(null); }
              }} className="w-full rounded-lg border border-borderSoft py-1.5 text-xs font-semibold text-indigoBrand hover:bg-surfaceMuted disabled:opacity-50">{reviewing === rel.id ? "Saving..." : userConfirmed ? "Disable" : "Confirm relationship"}</button>}
            </article>;
          })}
          {reviewError && <p role="alert" className="text-xs text-rose-600 dark:text-rose-300">{reviewError}</p>}
        </div>}
      </section>
      {preview && <dialog ref={dialog} onClose={() => setPreview(null)} className="m-auto max-h-[85dvh] w-[94vw] max-w-4xl rounded-2xl border border-borderSoft bg-surface p-0 text-ink shadow-glow backdrop:bg-black/40">
        <div className="flex items-start justify-between gap-3 border-b border-borderSoft p-5">
          <div><h2 className="text-xl font-bold">{humanizeColumn(preview.name)}</h2><p className="mt-1 text-xs text-textMuted">Read-only preview · Up to 20 rows of {preview.row_count.toLocaleString()}</p></div>
          <button type="button" aria-label="Close preview" onClick={() => dialog.current?.close()} className="rounded-lg p-2 hover:bg-surfaceMuted"><X className="h-5 w-5" /></button>
        </div>
        <div className="p-5">
          {previewError ? <p role="alert" className="text-sm text-rose-600">{previewError}</p> : previewData ? <div className="overflow-auto rounded-xl border border-borderSoft"><table className="min-w-full text-left text-xs"><thead className="bg-surfaceMuted"><tr>{previewData.columns.map(c => <th key={c} className="whitespace-nowrap p-3">{humanizeColumn(c)}</th>)}</tr></thead><tbody>{previewData.rows.map((row, i) => <tr key={i} className="border-t border-borderSoft">{previewData.columns.map(c => <td key={c} className="max-w-[260px] [overflow-wrap:anywhere] p-3">{formatCellValue(c, row[c])}</td>)}</tr>)}</tbody></table></div> : <p role="status" className="text-sm text-textMuted">Loading sample rows…</p>}
        </div>
      </dialog>}
    </div>
  );
}
