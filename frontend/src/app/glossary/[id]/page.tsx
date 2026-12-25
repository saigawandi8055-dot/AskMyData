"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { BookOpen, Pencil, Plus, Trash2 } from "lucide-react";
import { InfoTooltip } from "@/components/InfoTooltip";
import { Navbar } from "@/components/Navbar";
import { api } from "@/lib/api";
import type { DatasetSummary, GlossaryEntry } from "@/lib/types";

export default function GlossaryPage() {
  const { id: datasetId } = useParams<{ id: string }>();
  const [dataset, setDataset] = useState<DatasetSummary | null>(null);
  const [entries, setEntries] = useState<GlossaryEntry[]>([]);
  const [term, setTerm] = useState("");
  const [definition, setDefinition] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editDef, setEditDef] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [ds, gl] = await Promise.all([
        api.getSchema(datasetId),
        api.listGlossary(datasetId),
      ]);
      setDataset(ds);
      setEntries(gl);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load glossary.");
    }
  }, [datasetId]);

  useEffect(() => {
    load();
  }, [load]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!term.trim() || !definition.trim()) return;
    await api.addGlossary(datasetId, term.trim(), definition.trim());
    setTerm("");
    setDefinition("");
    load();
  };

  const handleSaveEdit = async (entry: GlossaryEntry) => {
    await api.updateGlossary(datasetId, entry.id, entry.term, editDef.trim());
    setEditingId(null);
    load();
  };

  const handleDelete = async (entryId: string) => {
    await api.deleteGlossary(datasetId, entryId);
    load();
  };

  return (
    <div className="min-h-screen flex flex-col bg-offWhite">
      <Navbar datasetId={datasetId} datasetName={dataset?.name} />
      <main className="mx-auto w-full max-w-4xl px-4 py-8 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-ink flex items-center gap-2">
            <BookOpen className="h-6 w-6 text-indigoBrand" />
            Business Glossary
            <InfoTooltip
              label="What is the business glossary?"
              text="A list of saved definitions for vague words like 'best customer' or 'high value order'. AskMyData reuses them automatically."
            />
          </h1>
          <p className="mt-1 text-sm text-slateBlue">
            Definitions learned from your clarifications (or added manually) are automatically
            applied to every future question on this dataset.
          </p>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            {error}
          </div>
        )}

        <form onSubmit={handleAdd} className="rounded-xl border border-softGrey bg-white p-4 grid gap-3 sm:grid-cols-5">
          <input
            type="text"
            value={term}
            onChange={(e) => setTerm(e.target.value)}
            placeholder="Term (e.g., high value order)"
            className="sm:col-span-2 rounded-lg border border-softGrey px-3 py-2 text-sm focus:border-tealAccent focus:outline-none"
          />
          <input
            type="text"
            value={definition}
            onChange={(e) => setDefinition(e.target.value)}
            placeholder="Definition (e.g., total_amount >= 500)"
            className="sm:col-span-2 rounded-lg border border-softGrey px-3 py-2 text-sm focus:border-tealAccent focus:outline-none"
          />
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-navy px-4 py-2 text-sm font-medium text-white hover:bg-slateBlue"
          >
            <Plus className="h-4 w-4" /> Add
          </button>
        </form>

        {entries.length === 0 ? (
          <div className="rounded-xl border border-softGrey bg-white p-8 text-center text-sm text-mutedBlue">
            No glossary terms yet. Ask an ambiguous question like &ldquo;Who is my best
            customer?&rdquo; or add a definition above.
          </div>
        ) : (
          <div className="space-y-3">
            {entries.map((entry) => (
              <div key={entry.id} className="rounded-xl border border-softGrey bg-white p-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-navy">{entry.term}</span>
                      <span className="rounded-full bg-softGrey px-2 py-0.5 text-[11px] font-medium text-slateBlue">
                        {entry.source}
                      </span>
                      <span className="text-[11px] text-mutedBlue">
                        {new Date(entry.created_at).toLocaleString()}
                      </span>
                    </div>
                    {editingId === entry.id ? (
                      <div className="mt-2 flex gap-2">
                        <input
                          type="text"
                          value={editDef}
                          onChange={(e) => setEditDef(e.target.value)}
                          className="flex-1 rounded-lg border border-softGrey px-3 py-1.5 text-sm"
                        />
                        <button
                          type="button"
                          onClick={() => handleSaveEdit(entry)}
                          className="rounded-lg bg-tealAccent px-3 py-1.5 text-xs font-semibold text-white"
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingId(null)}
                          className="rounded-lg border border-softGrey px-3 py-1.5 text-xs text-slateBlue"
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <p className="mt-1 text-sm text-slateBlue">{entry.definition}</p>
                    )}
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      type="button"
                      onClick={() => {
                        setEditingId(entry.id);
                        setEditDef(entry.definition);
                      }}
                      className="rounded-lg p-1.5 text-mutedBlue hover:bg-softGrey hover:text-navy"
                      title="Edit"
                    >
                      <Pencil className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(entry.id)}
                      className="rounded-lg p-1.5 text-mutedBlue hover:bg-rose-50 hover:text-rose-600"
                      title="Delete"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
