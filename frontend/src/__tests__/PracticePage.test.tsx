import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import PracticeCentre from "@/app/study/practice/page";
import type { PracticeSet } from "@/lib/practice";

const doc = { id: "study-one", filename: "Digital logic.txt", expires_at: null };
const bank: PracticeSet = {
  mode: "mcq", notice: "Selected source passages.", sections_used: 1,
  questions: [{
    id: "q1", question: "Which device performs a logical operation?",
    options: ["Logic gate", "Monitor", "Battery", "Speaker"], correct_index: 0,
    explanation: "A logic gate applies a logical rule to its inputs.", memory_tip: "Think of a gate as a decision.",
    topic: "Logic gates", ref: "Page 1", quote: "A logic gate is a logical circuit.",
  }],
};

describe("Practice Centre interface", () => {
  beforeEach(() => sessionStorage.clear());
  it("keeps answers hidden, shows feedback after checking, then retries without another request", async () => {
    const spy = vi.spyOn(globalThis, "fetch").mockImplementation(async (url) =>
      new Response(JSON.stringify(String(url).endsWith("/study") ? [doc] : bank), { status: 200 }));
    try {
      render(<PracticeCentre/>);
      fireEvent.click(await screen.findByRole("button", { name: "Generate practice" }));
      await screen.findByText(bank.questions[0].question);
      expect(screen.queryByText(bank.questions[0].explanation)).toBeNull();
      fireEvent.click(screen.getByRole("radio", { name: "Monitor" }));
      fireEvent.click(screen.getByRole("button", { name: "Check answer" }));
      expect(screen.getByText(bank.questions[0].explanation)).toBeTruthy();
      fireEvent.click(screen.getByRole("button", { name: "See results" }));
      expect(screen.getByRole("group", { name: "Attempt accuracy chart" })).toBeTruthy();
      expect(screen.getByRole("progressbar", { name: "Attempt 1 accuracy" })).toHaveAttribute("aria-valuenow", "0");
      expect(screen.getByText("Needs revision")).toBeTruthy();
      fireEvent.click(screen.getByRole("button", { name: /Retry mistakes/ }));
      fireEvent.click(screen.getByRole("radio", { name: "Logic gate" }));
      fireEvent.click(screen.getByRole("button", { name: "Check answer" }));
      fireEvent.click(screen.getByRole("button", { name: "See results" }));
      expect(screen.queryByRole("button", { name: /Retry mistakes/ })).toBeNull();
      expect(screen.getByRole("progressbar", { name: "Attempt 2 accuracy" })).toHaveAttribute("aria-valuenow", "100");
      expect(screen.getByText("Improved · 1 corrected")).toBeTruthy();
      expect(spy).toHaveBeenCalledTimes(2);
    } finally { spy.mockRestore(); }
  });
  it("does not discard a playable set when new generation fails", async () => {
    let generations = 0;
    const spy = vi.spyOn(globalThis, "fetch").mockImplementation(async url => {
      if (String(url).endsWith("/study")) return new Response(JSON.stringify([doc]));
      return ++generations === 1 ? new Response(JSON.stringify(bank)) : new Response("", { status: 503 });
    });
    try {
      render(<PracticeCentre/>);
      fireEvent.click(await screen.findByRole("button", { name: "Generate practice" }));
      await screen.findByText(bank.questions[0].question);
      fireEvent.click(screen.getByRole("button", { name: "Create new set" }));
      await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("saved questions"));
      expect(screen.getByText(bank.questions[0].question)).toBeTruthy();
      expect(screen.getByRole("radio", { name: "Monitor" })).toBeEnabled();
    } finally { spy.mockRestore(); }
  });
});
