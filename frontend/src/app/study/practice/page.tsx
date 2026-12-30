"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, BookOpen, Check, ClipboardCheck, GraduationCap, LoaderCircle, RefreshCw, Sparkles, Target, X } from "lucide-react";
import {
  advance, clearPractice, discardInaccessiblePractice, isPracticeSet, loadPractice, newSession,
  practiceRequest, recordGrade, restart, reviewIds, savePractice, score,
  type Difficulty, type PracticeSession, type PracticeSet,
} from "@/lib/practice";
import type { StudyDocumentSummary } from "@/lib/types";
import PracticeResults from "@/components/PracticeResults";

const primary = "inline-flex items-center justify-center gap-2 rounded-xl bg-indigoBrand px-4 py-2.5 font-semibold text-white transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50";
const secondary = "inline-flex items-center justify-center gap-2 rounded-xl border border-borderSoft bg-surface px-4 py-2.5 text-sm font-semibold text-ink transition hover:bg-surfaceMuted disabled:opacity-50";
const field = "w-full rounded-xl border border-borderSoft bg-surface px-3 py-2.5 text-sm text-ink focus:outline focus:outline-2 focus:outline-indigoBrand";

export default function PracticeCentre() {
  const [docs, setDocs] = useState<StudyDocumentSummary[]>([]);
  const [docId, setDocId] = useState("");
  const [session, setSession] = useState<PracticeSession | null>(null);
  const [difficulty, setDifficulty] = useState<Difficulty>("standard");
  const [count, setCount] = useState<5 | 10>(5);
  const [topic, setTopic] = useState("");
  const [selected, setSelected] = useState<number | null>(null);
  const [revealed, setRevealed] = useState(false);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [storageWarning, setStorageWarning] = useState(false);
  const pending = useRef<AbortController | null>(null);
  const selectedDoc = docs.find(d => d.id === docId);
  const question = session?.set.questions.find(q => q.id === session.ids[session.index]);
  const grade = question && session?.grades[question.id];
  const summary = session ? score(session) : null;
  const missed = session ? reviewIds(session) : [];

  function changeDoc(id: string) {
    setDocId(id); setSession(id ? loadPractice(id) : null);
    setSelected(null); setRevealed(false); setError("");
  }
  useEffect(() => {
    let mounted = true;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 90_000);
    practiceRequest<StudyDocumentSummary[]>("/study", controller.signal)
      .then(items => {
        if (!mounted || controller.signal.aborted) return;
        const eligible = items.filter(d => !d.expires_at || Date.parse(d.expires_at) > Date.now());
        discardInaccessiblePractice(eligible);
        setDocs(eligible);
        if (!eligible.length) return;
        const requested = new URLSearchParams(window.location.search).get("document");
        const id = eligible.find(d => d.id === requested)?.id || eligible[0].id;
        changeDoc(id);
      })
      .catch(() => { if (mounted) setError("Could not load your study files. Free hosting may need a minute to start. Reload this page to try again."); })
      .finally(() => { window.clearTimeout(timer); if (mounted) setLoading(false); });
    return () => { mounted = false; controller.abort(); window.clearTimeout(timer); pending.current?.abort(); pending.current = null; };
  }, []);

  function update(next: PracticeSession) {
    setSession(next);
    setStorageWarning(!savePractice(docId, next));
  }
  async function generate() {
    if (!docId || pending.current) return;
    if (selectedDoc?.expires_at && Date.parse(selectedDoc.expires_at) <= Date.now()) {
      clearPractice(docId); setSession(null); setError("Your source document has expired. Upload it again in Study Corner."); return;
    }
    const controller = new AbortController();
    pending.current = controller;
    const timer = window.setTimeout(() => controller.abort(), 110_000);
    setGenerating(true); setError("");
    try {
      const next = await practiceRequest<PracticeSet>(`/practice/${encodeURIComponent(docId)}/generate`, controller.signal, { count, difficulty, topic: topic.trim() });
      if (!isPracticeSet(next)) throw new Error("The generated set could not be read. Your current questions are unchanged.");
      if (!next.questions.length) { setError(next.notice || "There was not enough information for new questions."); return; }
      if (next.mode === "recall" && session?.set.mode === "mcq") {
        setError("New AI questions could not be confirmed. Your current question set and progress are unchanged."); return;
      }
      if (!controller.signal.aborted) { update(newSession(next)); setSelected(null); setRevealed(false); }
    } catch (err) {
      setError(controller.signal.aborted ? "Generation took too long. Your existing practice set is still available." : err instanceof Error ? err.message : "Could not generate this set.");
    } finally {
      window.clearTimeout(timer);
      if (pending.current === controller) { pending.current = null; setGenerating(false); }
    }
  }
  function nextQuestion() {
    if (!session) return;
    update(advance(session)); setSelected(null); setRevealed(false);
  }
  function retake(mistakesOnly: boolean) {
    if (!session) return;
    update(restart(session, mistakesOnly)); setSelected(null); setRevealed(false);
  }

  return (
    <main className="min-h-screen bg-surfaceMuted text-ink">
      <header className="border-b border-borderSoft bg-surface">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-4 sm:px-8">
          <Link href="/study" className="inline-flex items-center gap-2 text-sm font-semibold text-slateBlue hover:text-indigoBrand"><ArrowLeft className="h-4 w-4"/> Study Corner</Link>
          <div className="flex items-center gap-2 text-sm font-bold"><GraduationCap className="h-5 w-5 text-indigoBrand"/> Practice Centre</div>
        </div>
      </header>
      <div className="mx-auto max-w-6xl space-y-6 px-4 py-7 sm:px-8 sm:py-10">
        <div>
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Practise what you learn</h1>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slateBlue">Test your understanding with questions from your notes, learn why an answer is right, and revisit mistakes until you get them right.</p>
        </div>
        {error && <div role="alert" className="rounded-xl border border-borderSoft bg-surface p-4 text-sm text-slateBlue">{error}</div>}
        {storageWarning && <p role="status" className="text-sm text-slateBlue">This browser could not save your practice. You can continue now, but refreshing may lose your progress.</p>}
        {loading ? (
          <div className="flex items-center gap-3 rounded-card border border-borderSoft bg-surface p-6 text-slateBlue"><LoaderCircle className="h-5 w-5 animate-spin"/> Loading your study files…</div>
        ) : docs.length === 0 ? (
          <div className="rounded-card border border-borderSoft bg-surface p-8 text-center">
            <BookOpen className="mx-auto mb-4 h-9 w-9 text-indigoBrand"/>
            <h2 className="font-bold">Start with your own notes</h2>
            <p className="my-3 text-sm text-slateBlue">Upload or paste study material in Study Corner, then come back here to practise.</p>
            <Link className={primary} href="/study">Open Study Corner <ArrowRight className="h-4 w-4"/></Link>
          </div>
        ) : (
          <div className="grid items-start gap-5 lg:grid-cols-[300px_minmax(0,1fr)]">
            <aside className="space-y-4 rounded-card border border-borderSoft bg-surface p-5 shadow-soft">
              <div className="flex items-center gap-2"><ClipboardCheck className="h-5 w-5 text-indigoBrand"/><h2 className="font-bold">Build your test</h2></div>
              <label className="block text-xs font-semibold text-slateBlue">Study material
                <select className={field + " mt-1.5"} value={docId} disabled={generating} onChange={e => changeDoc(e.target.value)}>
                  {docs.map(doc => <option value={doc.id} key={doc.id}>{doc.filename}</option>)}
                </select>
              </label>
              <label className="block text-xs font-semibold text-slateBlue">Focus topic (optional)
                <input className={field + " mt-1.5"} placeholder="e.g. Boolean algebra" maxLength={120} value={topic} disabled={generating} onChange={e => setTopic(e.target.value)}/>
              </label>
              <div className="grid grid-cols-2 gap-3">
                <label className="block text-xs font-semibold text-slateBlue">Questions
                  <select className={field + " mt-1.5"} value={count} disabled={generating} onChange={e => setCount(e.target.value === "10" ? 10 : 5)}><option value={5}>5</option><option value={10}>10</option></select>
                </label>
                <label className="block text-xs font-semibold text-slateBlue">Difficulty
                  <select className={field + " mt-1.5"} value={difficulty} disabled={generating} onChange={e => setDifficulty(e.target.value as Difficulty)}>
                    <option value="foundation">Foundation</option><option value="standard">Standard</option><option value="challenge">Challenge</option>
                  </select>
                </label>
              </div>
              <button className={primary + " w-full"} disabled={generating || !docId} onClick={() => void generate()}>
                {generating ? <LoaderCircle className="h-4 w-4 animate-spin"/> : <Sparkles className="h-4 w-4"/>}
                {generating ? "Creating questions…" : session ? "Create new set" : "Generate practice"}
              </button>
              <p className="text-xs leading-relaxed text-textMuted">New sets use up to two AI generation calls when needed. Checking answers, progress charts and retries use no AI. A new set replaces your saved practice for this file.</p>
              {session && <button disabled={generating} className="w-full text-left text-xs font-medium text-slateBlue underline underline-offset-4 disabled:opacity-50" onClick={() => { clearPractice(docId); setSession(null); setError(""); }}>Clear this saved practice</button>}
              <p className="border-t border-borderSoft pt-3 text-xs leading-relaxed text-textMuted">Practice is saved in this browser tab for up to 24 hours. It is not a permanent account record.</p>
            </aside>
            <section className="min-w-0 space-y-4">
              {session && summary ? (
                <>
                  <div className="grid grid-cols-3 gap-2 sm:gap-3">
                    {[["Answered", `${summary.answered}/${summary.total}`], [session.set.mode === "mcq" ? "Correct" : "Self-rated", String(summary.correct)], ["To revisit", String(missed.length)]].map(([label, value]) => (
                      <div key={label} className="rounded-xl border border-borderSoft bg-surface p-3 sm:p-4"><p className="text-xs text-textMuted">{label}</p><p className="mt-1 text-xl font-bold tabular-nums sm:text-2xl">{value}</p></div>
                    ))}
                  </div>
                  <p className="rounded-xl border border-borderSoft bg-surface px-4 py-3 text-xs leading-relaxed text-slateBlue">{session.set.mode === "mcq" ? "AI practice • source excerpts checked" : "Active recall • source-only cards, self assessed"}. {session.set.requested_count && <strong>{session.set.questions.length}/{session.set.requested_count} {session.set.mode === "mcq" ? "questions" : "cards"} ready. </strong>}{session.set.notice}</p>
                  {session.completed ? (
                    <div className="space-y-5 rounded-card border border-borderSoft bg-surface p-6 shadow-soft sm:p-8">
                      <Target className="h-10 w-10 text-indigoBrand"/>
                      <h2 className="text-2xl font-bold">Practice complete!</h2>
                      <p className="text-sm leading-relaxed text-slateBlue">You {session.set.mode === "mcq" ? "answered" : "marked"} <strong>{summary.correct} of {summary.total}</strong> correctly{session.set.mode === "recall" ? " by your own assessment" : ""}. {missed.length ? "Focus on the questions you missed. You can review them without using AI." : "Every question has been answered correctly at least on its latest attempt."}</p>
                      <PracticeResults session={session}/>
                      <div className="flex flex-wrap gap-2">{missed.length > 0 && <button className={primary} disabled={generating} onClick={() => retake(true)}><RefreshCw className="h-4 w-4"/> Retry mistakes ({missed.length})</button>}<button className={secondary} disabled={generating} onClick={() => retake(false)}>Retake full set</button></div>
                    </div>
                  ) : question && (
                    <div className="space-y-5 rounded-card border border-borderSoft bg-surface p-5 shadow-soft sm:p-7">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-semibold text-textMuted"><span>Question {session.index + 1} of {session.ids.length}</span><span className="max-w-full rounded-full bg-surfaceMuted px-3 py-1 text-slateBlue break-words">{question.topic}</span></div>
                      <div className="h-1.5 overflow-hidden rounded-full bg-surfaceMuted"><div className="h-full rounded-full bg-indigoBrand transition-all" style={{width: `${summary.answered / summary.total * 100}%`}}/></div>
                      <h2 className="text-lg font-semibold leading-relaxed sm:text-xl">{question.question}</h2>
                      {session.set.mode === "mcq" ? (
                        <fieldset className="space-y-2" disabled={Boolean(grade) || generating}>
                          <legend className="sr-only">Choose one answer</legend>
                          {question.options.map((option, i) => {
                            const isCorrect = Boolean(grade) && i === question.correct_index;
                            const isWrong = Boolean(grade) && grade?.selected === i && !isCorrect;
                            return <label key={i} className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3 text-sm leading-relaxed transition ${isCorrect ? "border-success bg-success/10" : isWrong ? "border-rose-400 bg-rose-500/10" : selected === i ? "border-indigoBrand bg-indigoBrand/5" : "border-borderSoft hover:bg-surfaceMuted"}`}>
                              <input type="radio" name="practice-option" className="mt-1 h-4 w-4 accent-indigoBrand shrink-0" checked={(grade ? grade.selected : selected) === i} onChange={() => setSelected(i)}/><span className="min-w-0 flex-1 break-words">{option}</span>{isCorrect && <span className="text-success"><Check className="h-4 w-4"/><span className="sr-only"> Correct answer</span></span>}{isWrong && <span className="text-rose-600"><X className="h-4 w-4"/><span className="sr-only"> Incorrect selection</span></span>}
                            </label>;
                          })}
                        </fieldset>
                      ) : !revealed && !grade ? (
                        <p className="rounded-xl bg-surfaceMuted p-4 text-sm text-slateBlue">Say your answer out loud or write it in your own notes. Reveal the source explanation when you are ready to check yourself.</p>
                      ) : null}
                      {!grade && session.set.mode === "mcq" ? <button className={primary} disabled={selected === null || generating} onClick={() => update(recordGrade(session, question, selected))}>Check answer <Check className="h-4 w-4"/></button> : !grade && !revealed ? <button className={primary} disabled={generating} onClick={() => setRevealed(true)}>Reveal source answer</button> : null}
                      {(grade || revealed) && (
                        <div className="space-y-3 rounded-xl border border-borderSoft bg-surfaceMuted p-4 sm:p-5">
                          <div aria-live="polite" className={`font-bold ${grade?.correct ? "text-success" : "text-ink"}`}>{grade ? grade.correct ? "Well done!" : "Good opportunity to learn" : "Compare with your answer"}</div>
                          {session.set.mode === "mcq" && question.correct_index !== null && <p className="text-sm font-semibold">Correct answer: {question.options[question.correct_index]}</p>}
                          <p className="whitespace-pre-wrap break-words text-sm leading-7 text-ink">{question.explanation}</p>
                          {question.memory_tip && <p className="text-sm leading-relaxed text-slateBlue"><strong>Remember:</strong> {question.memory_tip}</p>}
                          <details className="rounded-lg border border-borderSoft bg-surface p-3 text-xs leading-relaxed"><summary className="cursor-pointer font-semibold text-indigoBrand">View source · {question.ref}</summary><blockquote className="mt-2 whitespace-pre-wrap break-words text-slateBlue">{question.quote}</blockquote><p className="mt-2 text-textMuted">{session.set.mode === "mcq" ? "The quoted excerpt matches the source. AI explanations may still need checking." : "This card is based directly on your source text."}</p></details>
                          {!grade && <div className="flex flex-wrap gap-2"><button className={primary} disabled={generating} onClick={() => update(recordGrade(session, question, null, true))}>I understood</button><button className={secondary} disabled={generating} onClick={() => update(recordGrade(session, question, null, false))}>Need revision</button></div>}
                        </div>
                      )}
                      {grade && <button className={primary} disabled={generating} onClick={nextQuestion}>{session.index + 1 === session.ids.length ? "See results" : "Next question"}<ArrowRight className="h-4 w-4"/></button>}
                    </div>
                  )}
                </>
              ) : (
                <div className="rounded-card border border-borderSoft bg-surface p-8 sm:p-12">
                  <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-indigoBrand/10"><GraduationCap className="h-7 w-7 text-indigoBrand"/></div>
                  <h2 className="text-xl font-bold">Learn by doing</h2>
                  <p className="mt-2 text-sm leading-relaxed text-slateBlue">Choose a file and generate a set. Each answer comes with a plain-language explanation and a source excerpt. Incorrect answers become your next revision session.</p>
                  <div className="mt-6 space-y-3 text-sm text-slateBlue">{["Answer before seeing the explanation.", "Understand the reason, not just the answer.", "Retry only the questions you missed."].map(t => <div key={t} className="flex items-center gap-2"><Check className="h-4 w-4 shrink-0 text-success"/>{t}</div>)}</div>
                </div>
              )}
            </section>
          </div>
        )}
      </div>
    </main>
  );
}
