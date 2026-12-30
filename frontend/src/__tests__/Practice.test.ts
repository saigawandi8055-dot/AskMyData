import { describe, expect, it, beforeEach } from "vitest";
import { advance, newSession, recordGrade, restart, reviewIds, score, topicProgress, isPracticeSet, savePractice, loadPractice, clearPractice } from "@/lib/practice";
import type { PracticeSet } from "@/lib/practice";

const bank: PracticeSet = {
  mode: "mcq", notice: "", sections_used: 1,
  questions: ["q1", "q2"].map(id => ({
    id, question: "What is a logic gate?", options: ["Logical circuit", "Battery", "Monitor", "Speaker"],
    correct_index: 0, explanation: "It performs a logical operation.", memory_tip: "",
    topic: "Logic gates", ref: "Page 1", quote: "A logic gate is a logical circuit.",
  })),
};

describe("Practice Centre", () => {
  beforeEach(() => sessionStorage.clear());
  it("scores locally, prevents double grading, and retries only mistakes", () => {
    let s = newSession(bank);
    expect(advance(s)).toBe(s);
    s = recordGrade(s, bank.questions[0], 1);
    expect(recordGrade(s, bank.questions[0], 0)).toBe(s);
    s = advance(s);
    s = recordGrade(s, bank.questions[1], 0);
    s = advance(s);
    expect(s.completed).toBe(true);
    expect(score(s)).toEqual({ answered: 2, correct: 1, total: 2 });
    expect(reviewIds(s)).toEqual(["q1"]);
    s = restart(s, true);
    expect(s.ids).toEqual(["q1"]);
    s = advance(recordGrade(s, bank.questions[0], 0));
    expect(reviewIds(s)).toEqual([]);
    expect(score(s).correct).toBe(1);
    expect(s.rounds).toBe(2);
    expect(s.attempts).toEqual([
      { round: 1, correct: 1, total: 2, scope: "full" },
      { round: 2, correct: 1, total: 1, scope: "retry" },
    ]);
    expect(topicProgress(s)).toEqual([{ topic: "Logic gates", total: 2, answered: 2, correct: 2, recovered: 1 }]);
  });
  it("rejects invalid sets and invalid option indices", () => {
    expect(isPracticeSet({ ...bank, questions: [{ ...bank.questions[0], correct_index: 7 }] })).toBe(false);
    expect(isPracticeSet({ ...bank, questions: [bank.questions[0], bank.questions[0]] })).toBe(false);
    const s = newSession(bank);
    expect(recordGrade(s, bank.questions[0], 9)).toBe(s);
    expect(isPracticeSet(bank)).toBe(true);
  });
  it("saves progress per accessible document in the current tab", () => {
    const s = recordGrade(newSession(bank), bank.questions[0], 1);
    expect(savePractice("doc-a", s)).toBe(true);
    expect(loadPractice("doc-a")).toEqual(s);
    expect(loadPractice("doc-b")).toBeNull();
    clearPractice("doc-a");
    expect(loadPractice("doc-a")).toBeNull();
  });
  it("loads old saved sessions without fabricating earlier attempts", () => {
    let s = newSession(bank);
    s = advance(recordGrade(s, bank.questions[0], 0));
    s = advance(recordGrade(s, bank.questions[1], 1));
    const legacy = { ...s };
    Reflect.deleteProperty(legacy, "attempts");
    Reflect.deleteProperty(legacy, "recovered");
    sessionStorage.setItem("askmydata.practice.v1.old", JSON.stringify({ expires: Date.now() + 1000, session: legacy }));
    expect(loadPractice("old")?.attempts).toEqual([{ round: 1, correct: 1, total: 2, scope: "full" }]);
    expect(loadPractice("old")?.recovered).toEqual([]);
  });
  it("keeps source recall self-assessed and distinct from scored MCQs", () => {
    const recall: PracticeSet = { ...bank, mode: "recall", questions: [{ ...bank.questions[0], options: [], correct_index: null }] };
    const s = recordGrade(newSession(recall), recall.questions[0], null, false);
    expect(isPracticeSet(recall)).toBe(true);
    expect(reviewIds(s)).toEqual(["q1"]);
  });
});
