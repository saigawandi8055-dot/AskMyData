"use client";

import { useState } from "react";
import { BookmarkCheck, HelpCircle } from "lucide-react";
import type { AmbiguousTerm } from "@/lib/types";

export interface SelectedClarification {
  term: string;
  option_id: string;
  label: string;
  definition: string;
}

interface ClarificationCardProps {
  question: string;
  terms: AmbiguousTerm[];
  onSubmit: (selections: SelectedClarification[]) => void;
  loading?: boolean;
  resolved?: boolean;
}

export function ClarificationCard({
  question,
  terms,
  onSubmit,
  loading = false,
  resolved = false,
}: ClarificationCardProps) {
  const [picked, setPicked] = useState<Record<string, SelectedClarification>>({});

  const allPicked = terms.every((t) => Boolean(picked[t.term]));

  const handleOptionClick = (term: string, optionId: string, label: string, definition: string) => {
    if (resolved || loading) return;
    const next = {
      ...picked,
      [term]: { term, option_id: optionId, label, definition },
    };
    setPicked(next);
    // Auto-submit immediately when there's only 1 term for effortless UX
    if (terms.length === 1) {
      onSubmit([next[term]]);
    }
  };

  return (
    <div className="rounded-xl border border-tealAccent/30 bg-white p-5 shadow-sm">
      <div className="flex items-start gap-3">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-tealAccent/10 text-tealAccent">
          <HelpCircle className="h-4 w-4" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-xs font-semibold uppercase tracking-wide text-tealAccent">
            Quick clarification
          </p>
          <p className="mt-0.5 text-sm text-navy font-medium">
            Before I run SQL for &ldquo;{question}&rdquo;, let&rsquo;s lock down what you mean:
          </p>

          <div className="mt-4 space-y-4">
            {terms.map((t) => (
              <div key={t.term}>
                <div className="mb-2">
                  <span className="inline-block rounded bg-softGrey px-2 py-0.5 text-xs font-semibold text-navy">
                    {t.term}
                  </span>
                  <span className="ml-2 text-xs text-mutedBlue">{t.reason}</span>
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  {t.options.map((opt) => {
                    const selected = picked[t.term]?.option_id === opt.id;
                    return (
                      <button
                        key={opt.id}
                        type="button"
                        disabled={loading || resolved}
                        onClick={() => handleOptionClick(t.term, opt.id, opt.label, opt.definition)}
                        className={`rounded-lg border p-3 text-left transition ${
                          selected
                            ? "border-tealAccent bg-tealAccent/10 ring-1 ring-tealAccent"
                            : "border-softGrey bg-offWhite hover:border-tealAccent/60 hover:bg-white"
                        } disabled:opacity-60`}
                      >
                        <div className="text-sm font-semibold text-navy">{opt.label}</div>
                        <div className="mt-0.5 text-xs text-slateBlue">{opt.definition}</div>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>

          {terms.length > 1 && !resolved && (
            <button
              type="button"
              disabled={!allPicked || loading}
              onClick={() => onSubmit(terms.map((t) => picked[t.term]))}
              className="mt-4 rounded-lg bg-navy px-4 py-2 text-sm font-medium text-white hover:bg-slateBlue disabled:opacity-50"
            >
              {loading ? "Running query..." : "Apply choices & run"}
            </button>
          )}

          <div className="mt-3 flex items-center gap-1.5 text-xs text-mutedBlue">
            <BookmarkCheck className="h-3.5 w-3.5 text-tealAccent" />
            <span>Saved to your glossary. AskMyData will remember this for future questions.</span>
          </div>
        </div>
      </div>
    </div>
  );
}
