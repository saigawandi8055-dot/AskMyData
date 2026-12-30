import { BarChart3, CheckCircle2, BookOpen, RotateCcw } from "lucide-react";
import { topicProgress, type PracticeSession } from "@/lib/practice";

export default function PracticeResults({ session }: { session: PracticeSession }) {
  const topics = topicProgress(session);
  const total = session.set.questions.length;
  const correct = topics.reduce((sum, t) => sum + t.correct, 0);
  const answered = topics.reduce((sum, t) => sum + t.answered, 0);
  const topicsReviewed = topics.filter(t => t.answered === t.total).length;
  const topicsCorrect = topics.filter(t => t.correct === t.total).length;
  const recovered = topics.reduce((sum, t) => sum + t.recovered, 0);
  const recall = session.set.mode === "recall";
  const percent = (n: number, d: number) => d ? Math.round(n / d * 100) : 0;
  const accuracy = percent(correct, total);

  return (
    <div className="space-y-4">
      <section aria-label="Practice progress" className="rounded-xl border border-borderSoft bg-surfaceMuted p-4 sm:p-5">
        <div className="flex items-center gap-2">
          <BarChart3 className="h-5 w-5 text-indigoBrand" aria-hidden="true"/>
          <h3 className="font-bold">Your progress</h3>
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-borderSoft bg-surface p-4">
            <p className="text-xs font-medium text-textMuted">{recall ? "Self-rated understanding" : "Latest full-set accuracy"}</p>
            <p className="mt-1 text-2xl font-bold tabular-nums">{accuracy}%</p>
            <p className="mt-1 text-xs text-slateBlue">{correct} of {total} {recall ? "understood" : "correct on latest answers"}</p>
            <div className="mt-3 h-2 rounded-full bg-surfaceMuted overflow-hidden" role="progressbar" aria-label="Full-set accuracy" aria-valuemin={0} aria-valuemax={100} aria-valuenow={accuracy}>
              <div className="h-full rounded-full bg-success" style={{width: `${accuracy}%`}}/>
            </div>
          </div>
          <div className="rounded-xl border border-borderSoft bg-surface p-4">
            <p className="text-xs font-medium text-textMuted">Topics revised</p>
            <p className="mt-1 text-2xl font-bold tabular-nums">{topicsReviewed}/{topics.length}</p>
            <p className="mt-1 text-xs text-slateBlue">{topicsCorrect} {recall ? "fully self-rated as understood" : "fully correct in this set"}</p>
          </div>
          <div className="rounded-xl border border-borderSoft bg-surface p-4">
            <p className="text-xs font-medium text-textMuted">Mistakes corrected</p>
            <p className="mt-1 text-2xl font-bold tabular-nums">{recovered}</p>
            <p className="mt-1 text-xs text-slateBlue">Previously missed, now correct</p>
          </div>
        </div>
        <h4 className="mb-1 mt-5 text-sm font-semibold">{recall ? "Self-rated understanding by attempt" : "Accuracy by attempt"}</h4>
        <p className="text-xs leading-relaxed text-textMuted">Each bar shows the score for that round. A mistakes-only retry covers fewer questions than a full test.</p>
        <div className="mt-4 space-y-3" role="group" aria-label="Attempt accuracy chart">
          {session.attempts.slice(-8).map(a => (
            <div key={a.round} className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-1.5">
              <p className="text-xs font-medium text-slateBlue">Attempt {a.round} · {a.scope === "retry" ? "Mistakes only" : "Full set"}</p>
              <p className="text-xs font-semibold tabular-nums">{a.correct}/{a.total} · {percent(a.correct, a.total)}%</p>
              <div className="col-span-2 h-3 overflow-hidden rounded-full border border-borderSoft bg-surface" role="progressbar" aria-label={`Attempt ${a.round} accuracy`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent(a.correct, a.total)}>
                <div className={`h-full rounded-full ${a.scope === "retry" ? "bg-success" : "bg-indigoBrand"}`} style={{width: `${percent(a.correct, a.total)}%`}}/>
              </div>
            </div>
          ))}
          {!session.attempts.length && <p className="text-xs text-textMuted">Complete a round to see your accuracy here.</p>}
        </div>
      </section>
      <section aria-label="Topic revision" className="rounded-xl border border-borderSoft bg-surface p-4 sm:p-5">
        <div className="flex items-center gap-2"><BookOpen className="h-5 w-5 text-indigoBrand" aria-hidden="true"/><h3 className="font-bold">Topic revision</h3></div>
        <p className="mt-1 text-xs leading-relaxed text-textMuted">{answered}/{total} questions attempted. Based on your latest answers in this set, not the entire syllabus.</p>
        <div className="mt-4 space-y-4">
          {topics.map(t => {
            const status = t.correct === t.total ? (t.recovered ? "Improved" : "Correct") : t.answered > t.correct ? "Needs revision" : t.answered ? "In progress" : "Not attempted";
            return (
              <div key={t.topic} className="space-y-2 border-b border-borderSoft pb-3 last:border-b-0 last:pb-0">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <span className="min-w-0 break-words text-sm font-semibold">{t.topic}</span>
                  <span className="text-xs text-slateBlue tabular-nums">{t.correct}/{t.total} {recall ? "understood" : "correct"}</span>
                </div>
                <div className="flex h-2 overflow-hidden rounded-full bg-surfaceMuted" role="img" aria-label={`${t.topic}: ${t.correct} correct, ${t.answered - t.correct} need revision, ${t.total - t.answered} not attempted`}>
                  <span className="bg-success" style={{width: `${t.correct / t.total * 100}%`}}/>
                  <span className="bg-amber-500" style={{width: `${(t.answered - t.correct) / t.total * 100}%`}}/>
                </div>
                <p className={`flex items-center gap-1.5 text-xs font-medium ${t.correct === t.total ? "text-success" : "text-slateBlue"}`}>
                  {t.correct === t.total ? <CheckCircle2 className="h-3.5 w-3.5"/> : t.answered > t.correct ? <RotateCcw className="h-3.5 w-3.5"/> : null}
                  {status}{t.recovered ? ` · ${t.recovered} corrected` : ""}
                </p>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
