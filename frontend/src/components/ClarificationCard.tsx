"use client";

import { useState } from "react";
import { BookmarkCheck, Check, HelpCircle } from "lucide-react";
import type { AmbiguousTerm } from "@/lib/types";
import { InfoTooltip } from "./InfoTooltip";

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
    if (terms.length === 1) {
      onSubmit([next[term]]);
    }
  };

  return (
    <div className="rounded-[20px] border border-indigoBrand/30 bg-surface p-5 sm:p-6 shadow-soft">
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-royal-gradient text-white shadow-sm">
          <HelpCircle className="h-5 w-5" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <p className="text-xs font-bold uppercase tracking-wide text-indigoBrand">
              Quick clarification
            </p>
            <InfoTooltip
              label="Why am I seeing this?"
              text="Instead of guessing a vague business term, AskMyData asks you once and saves your choice to your glossary."
            />
          </div>
          <p className="mt-1 text-sm sm:text-base text-ink font-semibold max-w-[65ch]">
            Before I run SQL for &ldquo;{question}&rdquo;, which meaning should I use?
          </p>

          <div className="mt-4 space-y-4">
            {terms.map((t) => (
              <div key={t.term}>
                <div className="mb-2.5 flex flex-wrap items-center gap-2">
                  <span className="inline-block rounded-full bg-goldAccent/20 px-3 py-0.5 text-xs font-bold text-ink">
                    {t.term}
                  </span>
                  <span className="text-xs text-textMuted">{t.reason}</span>
                </div>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {t.options.map((opt) => {
                    const selected = picked[t.term]?.option_id === opt.id;
                    return (
                      <button
                        key={opt.id}
                        type="button"
                        disabled={loading || resolved}
                        onClick={() => handleOptionClick(t.term, opt.id, opt.label, opt.definition)}
                        className={`min-h-[60px] rounded-2xl border p-3.5 text-left transition ${
                          selected
                            ? "border-indigoBrand bg-indigoBrand/10 ring-2 ring-indigoBrand/30"
                            : "border-borderSoft bg-surfaceMuted hover:border-indigoBrand/60 hover:bg-surface"
                        } disabled:opacity-60`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-bold text-ink">{opt.label}</span>
                          {selected && <Check className="h-4 w-4 text-indigoBrand shrink-0" />}
                        </div>
                        <div className="mt-1 text-xs text-slateBlue leading-snug">
                          {opt.definition}
                        </div>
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
              className="mt-4 rounded-full bg-royal-gradient px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:opacity-95 disabled:opacity-50"
            >
              {loading ? "Running query..." : "Apply choices & run"}
            </button>
          )}

          <div className="mt-4 flex items-center gap-1.5 text-xs text-textMuted">
            <BookmarkCheck className="h-4 w-4 text-success shrink-0" />
            <span>Saved to your glossary so you won&rsquo;t be asked again on this dataset.</span>
          </div>
        </div>
      </div>
    </div>
  );
}
