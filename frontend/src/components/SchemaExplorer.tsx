"use client";

import { useState } from "react";
import { CheckCircle2, ChevronDown, ChevronRight, Key, Link2, Table2 } from "lucide-react";
import type { Relationship, TableProfile } from "@/lib/types";

interface SchemaExplorerProps {
  tables: TableProfile[];
  relationships: Relationship[];
  onToggleConfirmRelationship?: (relId: string) => void;
}

const TYPE_BADGE: Record<string, string> = {
  numeric: "bg-blue-50 text-blue-700",
  date: "bg-purple-50 text-purple-700",
  text: "bg-slate-100 text-slateBlue",
  boolean: "bg-teal-50 text-tealAccent",
};

export function SchemaExplorer({
  tables,
  relationships,
  onToggleConfirmRelationship,
}: SchemaExplorerProps) {
  const [openTables, setOpenTables] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(tables.map((t, i) => [t.name, i < 2]))
  );

  const toggle = (name: string) =>
    setOpenTables((prev) => ({ ...prev, [name]: !prev[name] }));

  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-xs font-semibold uppercase tracking-wide text-mutedBlue mb-2">
          Tables ({tables.length})
        </h3>
        <div className="space-y-2">
          {tables.map((tbl) => {
            const isOpen = openTables[tbl.name] ?? false;
            return (
              <div key={tbl.name} className="rounded-lg border border-softGrey bg-white overflow-hidden">
                <button
                  type="button"
                  onClick={() => toggle(tbl.name)}
                  className="flex w-full items-center justify-between px-3 py-2 text-left hover:bg-offWhite"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    {isOpen ? (
                      <ChevronDown className="h-3.5 w-3.5 text-mutedBlue shrink-0" />
                    ) : (
                      <ChevronRight className="h-3.5 w-3.5 text-mutedBlue shrink-0" />
                    )}
                    <Table2 className="h-3.5 w-3.5 text-tealAccent shrink-0" />
                    <span className="truncate text-sm font-medium text-navy">{tbl.name}</span>
                  </div>
                  <span className="text-xs text-mutedBlue shrink-0 ml-2">
                    {tbl.row_count.toLocaleString()}
                  </span>
                </button>
                {isOpen && (
                  <div className="border-t border-softGrey divide-y divide-softGrey/60">
                    {tbl.columns.map((col) => (
                      <div key={col.name} className="px-3 py-1.5 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="flex items-center gap-1 font-medium text-navy truncate">
                            {col.is_primary_key_candidate && (
                              <span title="Primary key candidate" className="shrink-0">
                                <Key className="h-3 w-3 text-amber-500" />
                              </span>
                            )}
                            {col.name}
                          </span>
                          <span
                            className={`rounded px-1.5 py-0.5 text-[10px] font-medium shrink-0 ${
                              TYPE_BADGE[col.type] || TYPE_BADGE.text
                            }`}
                          >
                            {col.type}
                          </span>
                        </div>
                        <div className="mt-0.5 flex items-center justify-between text-[11px] text-mutedBlue">
                          <span>{col.distinct_count} distinct</span>
                          {col.null_pct > 0 && (
                            <span className="text-amber-600">{col.null_pct.toFixed(1)}% null</span>
                          )}
                        </div>
                        {col.sample_values.length > 0 && (
                          <div className="mt-0.5 truncate text-[10px] text-slateBlue/80">
                            e.g. {col.sample_values.slice(0, 3).join(", ")}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {relationships.length > 0 && (
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-mutedBlue mb-2 flex items-center gap-1.5">
            <Link2 className="h-3.5 w-3.5" />
            Relationships ({relationships.length})
          </h3>
          <div className="space-y-1.5">
            {relationships.map((rel) => (
              <div
                key={rel.id}
                className="rounded-lg border border-softGrey bg-white px-2.5 py-2 text-xs"
              >
                <div className="font-mono text-[11px] text-navy break-all">
                  {rel.from_table}.{rel.from_column} → {rel.to_table}.{rel.to_column}
                </div>
                <div className="mt-1 flex items-center justify-between text-[11px]">
                  <span className="text-mutedBlue">
                    {Math.round(rel.confidence * 100)}% match
                  </span>
                  {onToggleConfirmRelationship && (
                    <button
                      type="button"
                      onClick={() => onToggleConfirmRelationship(rel.id)}
                      className={`inline-flex items-center gap-1 font-medium ${
                        rel.confirmed ? "text-tealAccent" : "text-mutedBlue hover:text-navy"
                      }`}
                    >
                      <CheckCircle2 className="h-3 w-3" />
                      {rel.confirmed ? "Confirmed" : "Confirm"}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
