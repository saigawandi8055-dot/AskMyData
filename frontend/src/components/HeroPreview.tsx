"use client";

import { useEffect, useState } from "react";
import { BookmarkCheck, Check, HelpCircle, Sparkles } from "lucide-react";

const QUESTION_TEXT = "Who is my best customer?";

const CHIPS = [
  { id: "revenue", label: "Highest total spend" },
  { id: "orders", label: "Most orders placed" },
  { id: "recent", label: "Most recent buyer" },
];

const SAMPLE_ROWS = [
  { name: "Maya Patel", orders: 14, spend: "$4,820", pct: 100 },
  { name: "Liam O’Connor", orders: 11, spend: "$3,690", pct: 77 },
  { name: "Sofia Alvarez", orders: 9, spend: "$2,940", pct: 61 },
];

export function HeroPreview() {
  const [typedCount, setTypedCount] = useState(0);
  const [stage, setStage] = useState<"typing" | "clarify" | "selected" | "result">("typing");

  useEffect(() => {
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (prefersReduced) {
      setTypedCount(QUESTION_TEXT.length);
      setStage("result");
      return;
    }

    let cancelled = false;
    const timers: ReturnType<typeof setTimeout>[] = [];

    const runCycle = () => {
      if (cancelled) return;
      setTypedCount(0);
      setStage("typing");

      for (let i = 1; i <= QUESTION_TEXT.length; i++) {
        timers.push(
          setTimeout(() => {
            if (!cancelled) setTypedCount(i);
          }, i * 52)
        );
      }

      const typedDone = QUESTION_TEXT.length * 52 + 300;
      timers.push(setTimeout(() => !cancelled && setStage("clarify"), typedDone));
      timers.push(setTimeout(() => !cancelled && setStage("selected"), typedDone + 1400));
      timers.push(setTimeout(() => !cancelled && setStage("result"), typedDone + 2250));
      timers.push(setTimeout(runCycle, typedDone + 7800));
    };

    runCycle();
    return () => {
      cancelled = true;
      timers.forEach(clearTimeout);
    };
  }, []);

  const showClarify = stage === "clarify" || stage === "selected" || stage === "result";
  const isChipSelected = stage === "selected" || stage === "result";
  const showResult = stage === "result";

  return (
    <div
      className="animate-float-gentle relative rounded-[24px] border border-borderSoft bg-surface p-5 shadow-glow sm:p-6"
      aria-label="Animated preview of AskMyData clarifying a question and returning a chart and table"
    >
      {/* Window chrome */}
      <div className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-rose-300" />
          <span className="h-2.5 w-2.5 rounded-full bg-goldAccent" />
          <span className="h-2.5 w-2.5 rounded-full bg-success/70" />
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-goldAccent/20 px-2.5 py-0.5 text-[11px] font-semibold text-ink">
          <Sparkles className="h-3 w-3 text-goldAccent" />
          Sample preview
        </span>
      </div>

      {/* User Question bubble */}
      <div className="flex justify-end">
        <div className="rounded-2xl rounded-br-sm bg-royal-gradient px-4 py-2.5 text-sm font-medium text-white shadow-sm min-h-[40px] max-w-[88%]">
          {QUESTION_TEXT.slice(0, typedCount)}
          {stage === "typing" && (
            <span className="ml-0.5 inline-block h-4 w-0.5 translate-y-0.5 bg-goldAccent" />
          )}
        </div>
      </div>

      {/* Clarification card */}
      <div
        className={`mt-3 rounded-2xl border border-indigoBrand/25 bg-surfaceMuted p-3.5 transition-all duration-300 ${
          showClarify ? "opacity-100 translate-y-0" : "opacity-0 translate-y-2 pointer-events-none"
        }`}
      >
        <div className="flex items-center gap-1.5 text-xs font-semibold text-indigoBrand">
          <HelpCircle className="h-3.5 w-3.5" />
          Quick question — what do you mean by &ldquo;best&rdquo;?
        </div>
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {CHIPS.map((chip) => {
            const active = isChipSelected && chip.id === "revenue";
            return (
              <span
                key={chip.id}
                className={`inline-flex items-center gap-1 rounded-full border px-3 py-1 text-xs font-medium transition-all ${
                  active
                    ? "border-indigoBrand bg-royal-gradient text-white shadow-sm"
                    : "border-borderSoft bg-surface text-ink"
                }`}
              >
                {active && <Check className="h-3 w-3" />}
                {chip.label}
              </span>
            );
          })}
        </div>
        {isChipSelected && (
          <div className="mt-2 flex items-center gap-1 text-[11px] text-success font-medium">
            <BookmarkCheck className="h-3.5 w-3.5" />
            Saved to your glossary for next time
          </div>
        )}
      </div>

      {/* Result card with small bar chart & table */}
      <div
        className={`mt-3 rounded-2xl border border-borderSoft bg-surface p-3.5 transition-all duration-300 ${
          showResult ? "opacity-100 translate-y-0" : "opacity-40"
        }`}
      >
        <div className="flex items-center justify-between gap-2 mb-2.5">
          <span className="text-xs font-semibold text-ink">
            Maya Patel leads with $4,820 in spend
          </span>
          <span className="rounded-full bg-success/15 px-2 py-0.5 text-[10px] font-semibold text-success shrink-0">
            High confidence
          </span>
        </div>

        {/* Mini bar chart */}
        <div className="space-y-2 mb-3">
          {SAMPLE_ROWS.map((row) => (
            <div key={row.name} className="grid grid-cols-[100px_1fr_52px] items-center gap-2 text-[11px]">
              <span className="truncate text-slateBlue font-medium">{row.name}</span>
              <div className="h-2.5 rounded-full bg-surfaceMuted overflow-hidden">
                <div
                  className="h-full rounded-full bg-royal-gradient transition-all duration-700"
                  style={{ width: showResult ? `${row.pct}%` : "10%" }}
                />
              </div>
              <span className="text-right font-semibold tabular-nums text-ink">{row.spend}</span>
            </div>
          ))}
        </div>

        {/* Mini table */}
        <div className="overflow-hidden rounded-xl border border-borderSoft text-[11px]">
          <table className="w-full">
            <thead className="bg-surfaceMuted text-slateBlue">
              <tr>
                <th className="px-2.5 py-1.5 text-left font-semibold">Customer</th>
                <th className="px-2.5 py-1.5 text-right font-semibold">Orders</th>
                <th className="px-2.5 py-1.5 text-right font-semibold">Total spend</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderSoft">
              {SAMPLE_ROWS.map((row) => (
                <tr key={row.name}>
                  <td className="px-2.5 py-1 text-ink">{row.name}</td>
                  <td className="px-2.5 py-1 text-right tabular-nums text-slateBlue">{row.orders}</td>
                  <td className="px-2.5 py-1 text-right tabular-nums font-medium text-ink">
                    {row.spend}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
