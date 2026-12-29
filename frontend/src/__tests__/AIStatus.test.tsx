import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { AIStatusIndicator } from "@/components/AIStatusIndicator";
import { api } from "@/lib/api";
import { describeAIStatus } from "@/lib/aiStatus";
import type { ProviderModelStatus, ProvidersStatusResponse } from "@/lib/types";

const model = (state: ProviderModelStatus["state"], daily_remaining = 5): ProviderModelStatus => ({
  role: "primary", model: "test-model", state, last_reason: null,
  cooldown_seconds_remaining: 0, daily_remaining, daily_cap: 10,
});
const status = (...models: ProviderModelStatus[]): ProvidersStatusResponse => ({
  provider: "gemini", configured: models.some(m => m.state !== "unconfigured"),
  models, estimated_queue_wait_seconds: 0,
});

describe("AI availability", () => {
  it("shows green when the fallback is healthy even if the main model fails", () => {
    expect(describeAIStatus(status(model("failing"), model("healthy"))).state).toBe("available");
  });
  it("does not treat configured, cooling, or exhausted models as available", () => {
    expect(describeAIStatus(status(model("failing"))).state).toBe("unavailable");
    expect(describeAIStatus(status(model("cooling_down"))).state).toBe("unavailable");
    expect(describeAIStatus(status(model("healthy", 0))).state).toBe("unavailable");
    expect(describeAIStatus(status(model("unconfigured"))).state).toBe("unavailable");
    expect(describeAIStatus(status(model("healthy")), 0).state).toBe("unavailable");
  });
  it("shows unknown when status could not be checked", () => {
    expect(describeAIStatus(null).state).toBe("unknown");
    expect(describeAIStatus(status({...model("healthy"), verified: false})).state).toBe("unknown");
    expect(describeAIStatus(status(model("healthy")), 5, true).state).toBe("unknown");
  });
  it("reconnects using the backend endpoint and shows feedback", async () => {
    const spy = vi.spyOn(api, "reconnectAI").mockResolvedValue({ ...status(model("healthy")), message: "Model recovered." });
    try {
      render(<AIStatusIndicator status={describeAIStatus(status(model("failing")))} />);
      fireEvent.click(screen.getByRole("button", { name: /AI unavailable/ }));
      fireEvent.click(screen.getByRole("button", { name: "Reconnect AI" }));
      await waitFor(() => expect(screen.getByText("Model recovered.")).toBeTruthy());
      expect(spy).toHaveBeenCalledTimes(1);
    } finally {
      spy.mockRestore();
    }
  });
  it("makes the reason accessible from the actual status button", () => {
    render(<AIStatusIndicator status={describeAIStatus(status(model("failing")))} />);
    const button = screen.getByRole("button", { name: /AI unavailable/ });
    expect(button.querySelector("span")?.className).toContain("bg-rose-500");
    fireEvent.click(button);
    expect(screen.getByRole("status").textContent).toContain("test-model: failing");
    fireEvent.keyDown(button, { key: "Escape" });
    expect(screen.queryByRole("status")).toBeNull();
  });
});
