import { api } from "@/lib/api";
import type { StudyDocumentSummary } from "@/lib/types";

export type Difficulty = "foundation" | "standard" | "challenge";
export type PracticeQuestion = {
  id: string; question: string; options: string[]; correct_index: number | null;
  explanation: string; memory_tip: string; topic: string; ref: string; quote: string;
};
export type PracticeSet = { mode: "mcq" | "recall"; questions: PracticeQuestion[]; notice: string; sections_used: number; requested_count?: number | null };
type Grade = { correct: boolean; selected: number | null };
export type PracticeAttempt = { round: number; correct: number; total: number; scope: "full" | "retry" };
export type PracticeSession = {
  set: PracticeSet; ids: string[]; grades: Record<string, Grade>;
  latest: Record<string, boolean>; index: number; completed: boolean; rounds: number;
  attempts: PracticeAttempt[]; recovered: string[];
};
const PREFIX = "askmydata.practice.v1.";
const MAX_AGE = 24 * 60 * 60 * 1000;

export function newSession(set: PracticeSet): PracticeSession {
  return { set, ids: set.questions.map(q => q.id), grades: {}, latest: {}, index: 0, completed: false, rounds: 0, attempts: [], recovered: [] };
}

export function recordGrade(session: PracticeSession, question: PracticeQuestion, selected: number | null, selfGrade = false): PracticeSession {
  if (session.completed || session.ids[session.index] !== question.id || Object.hasOwn(session.grades, question.id)) return session;
  if (session.set.mode === "mcq" && (selected === null || !Number.isInteger(selected) || selected < 0 || selected >= question.options.length)) return session;
  const correct = session.set.mode === "mcq" ? selected === question.correct_index : selfGrade;
  const recovered = correct && session.latest[question.id] === false
    ? Array.from(new Set([...session.recovered, question.id])) : session.recovered;
  return { ...session, recovered, grades: { ...session.grades, [question.id]: { correct, selected } }, latest: { ...session.latest, [question.id]: correct } };
}

export function advance(session: PracticeSession): PracticeSession {
  if (session.completed || !Object.hasOwn(session.grades, session.ids[session.index])) return session;
  if (session.index + 1 < session.ids.length) return { ...session, index: session.index + 1 };
  const result = score(session);
  if (result.answered !== result.total) return session;
  const attempt: PracticeAttempt = {
    round: session.rounds + 1, correct: result.correct, total: result.total,
    scope: session.ids.length === session.set.questions.length ? "full" : "retry",
  };
  return { ...session, completed: true, rounds: attempt.round, attempts: [...session.attempts, attempt].slice(-30) };
}

export function reviewIds(session: PracticeSession): string[] {
  return session.set.questions.filter(q => session.latest[q.id] === false).map(q => q.id);
}

export function restart(session: PracticeSession, mistakesOnly: boolean): PracticeSession {
  const ids = mistakesOnly ? reviewIds(session) : session.set.questions.map(q => q.id);
  if (!ids.length) return session;
  return { ...session, ids, grades: {}, index: 0, completed: false };
}

export function score(session: PracticeSession) {
  const values = session.ids.map(id => session.grades[id]).filter(Boolean);
  return { answered: values.length, correct: values.filter(v => v.correct).length, total: session.ids.length };
}

export function topicProgress(session: PracticeSession) {
  const groups = new Map<string, { topic: string; total: number; answered: number; correct: number; recovered: number }>();
  for (const q of session.set.questions) {
    const key = q.topic.trim().toLowerCase() || "general";
    const row = groups.get(key) || { topic: q.topic.trim() || "General", total: 0, answered: 0, correct: 0, recovered: 0 };
    row.total++;
    if (Object.hasOwn(session.latest, q.id)) row.answered++;
    if (session.latest[q.id] === true) {
      row.correct++;
      if (session.recovered.includes(q.id)) row.recovered++;
    }
    groups.set(key, row);
  }
  return Array.from(groups.values()).sort((a, b) =>
    (b.answered - b.correct) - (a.answered - a.correct) || a.topic.localeCompare(b.topic));
}

export function isPracticeSet(value: unknown): value is PracticeSet {
  if (!value || typeof value !== "object") return false;
  const s = value as PracticeSet;
  if (!["mcq", "recall"].includes(s.mode) || typeof s.notice !== "string" || !Array.isArray(s.questions) || s.questions.length > 10) return false;
  const ids = new Set<string>();
  return s.questions.every(q => {
    if (!q || ![q.id, q.question, q.explanation, q.memory_tip, q.topic, q.ref, q.quote].every(v => typeof v === "string") || ids.has(q.id)) return false;
    ids.add(q.id);
    return Array.isArray(q.options) && q.options.every(o => typeof o === "string") && (s.mode === "recall"
      ? q.options.length === 0 && q.correct_index === null
      : q.options.length === 4 && q.correct_index !== null && Number.isInteger(q.correct_index) && q.correct_index >= 0 && q.correct_index < 4);
  });
}

function isSession(value: unknown): value is PracticeSession {
  if (!value || typeof value !== "object") return false;
  const s = value as PracticeSession;
  if (!isPracticeSet(s.set) || !Array.isArray(s.ids) || !s.ids.length || new Set(s.ids).size !== s.ids.length ||
      !s.ids.every(id => s.set.questions.some(q => q.id === id)) || !Number.isInteger(s.index) ||
      s.index < 0 || s.index >= s.ids.length || typeof s.completed !== "boolean" || !Number.isInteger(s.rounds) ||
      s.rounds < 0 || !s.grades || typeof s.grades !== "object" || !s.latest || typeof s.latest !== "object") return false;
  if (s.attempts !== undefined && (!Array.isArray(s.attempts) || s.attempts.length > 30 ||
      !s.attempts.every(a => a && Number.isInteger(a.round) && a.round > 0 && a.round <= s.rounds &&
        Number.isInteger(a.total) && a.total > 0 && a.total <= s.set.questions.length &&
        Number.isInteger(a.correct) && a.correct >= 0 && a.correct <= a.total && ["full", "retry"].includes(a.scope)))) return false;
  if (s.recovered !== undefined && (!Array.isArray(s.recovered) || !s.recovered.every(id => s.set.questions.some(q => q.id === id)))) return false;
  if (!Object.entries(s.latest).every(([id, correct]) => s.set.questions.some(q => q.id === id) && typeof correct === "boolean")) return false;
  return Object.entries(s.grades).every(([id, grade]) => s.ids.includes(id) && grade && typeof grade.correct === "boolean" &&
    (grade.selected === null || (Number.isInteger(grade.selected) && grade.selected >= 0 && grade.selected < 4)));
}

// Saved only in this tab's session storage, never raw file contents or API keys.
export function savePractice(docId: string, session: PracticeSession): boolean {
  try { sessionStorage.setItem(PREFIX + docId, JSON.stringify({ expires: Date.now() + MAX_AGE, session })); return true; }
  catch { return false; }
}
export function loadPractice(docId: string): PracticeSession | null {
  try {
    const raw = sessionStorage.getItem(PREFIX + docId);
    if (!raw) return null;
    const cached = JSON.parse(raw);
    if (typeof cached.expires !== "number" || cached.expires < Date.now() || !isSession(cached.session)) {
      sessionStorage.removeItem(PREFIX + docId); return null;
    }
    const s = cached.session as PracticeSession;
    // Older saved sets had only the current round. Recover only known results;
    // never invent scores from earlier rounds.
    if (!s.attempts) {
      const result = score(s);
      s.attempts = s.completed && s.rounds > 0 && result.answered === result.total
        ? [{ round: s.rounds, correct: result.correct, total: result.total, scope: result.total === s.set.questions.length ? "full" : "retry" }]
        : [];
    }
    s.recovered ??= [];
    return s;
  } catch { return null; }
}
export function clearPractice(docId: string) {
  try { sessionStorage.removeItem(PREFIX + docId); } catch { /* unavailable storage */ }
}
export function discardInaccessiblePractice(docs: StudyDocumentSummary[]) {
  try {
    const allowed = new Set(docs.filter(d => !d.expires_at || Date.parse(d.expires_at) > Date.now()).map(d => d.id));
    for (let i = sessionStorage.length - 1; i >= 0; i--) {
      const key = sessionStorage.key(i);
      if (key?.startsWith(PREFIX) && !allowed.has(key.slice(PREFIX.length))) sessionStorage.removeItem(key);
    }
  } catch { /* inaccessible storage */ }
}
export async function practiceRequest<T>(path: string, signal: AbortSignal, body?: unknown): Promise<T> {
  const res = await fetch(api.baseUrl + path, {
    credentials: "include", cache: "no-store", signal,
    method: body === undefined ? "GET" : "POST",
    ...(body === undefined ? {} : { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  });
  if (!res.ok) {
    if (res.status === 404 || res.status === 403) throw new Error("That document is no longer accessible. Return to Study Corner and upload it again.");
    if (res.status === 429) throw new Error("The request limit is reached. Keep practising with your saved questions.");
    throw new Error("The server could not finish this request. Try again or use your saved questions.");
  }
  return res.json() as Promise<T>;
}
