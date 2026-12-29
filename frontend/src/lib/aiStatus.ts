import type { ProvidersStatusResponse } from "./types";

export type AIStatus = { state: "available" | "unavailable" | "unknown"; label: string; detail: string };

export function describeAIStatus(
  status: ProvidersStatusResponse | null,
  remaining?: number,
  failed = false
): AIStatus {
  if (!status || failed) {
    return { state: "unknown", label: failed ? "AI status unknown" : "Checking AI", detail: failed ? "Could not reach the status endpoint. The app will check again automatically." : "Checking model availability…" };
  }
  if (remaining === 0) {
    return { state: "unavailable", label: "AI unavailable", detail: "Your daily AI call allowance is exhausted. Previously generated results and local tools still work." };
  }
  const active = status.models.find(m => m.state === "healthy" && m.daily_remaining > 0 && m.verified !== false && !m.checking);
  if (status.configured && active) {
    const degraded = status.models.filter(m => m !== active && m.state !== "unconfigured" && (m.state !== "healthy" || m.daily_remaining <= 0 || m.verified === false || m.checking));
    const notes = degraded.map(m => `${m.model}: ${m.checking ? "checking connection" : m.daily_remaining <= 0 ? "daily allowance exhausted" : m.verified === false && m.state === "healthy" ? "not verified" : m.message || m.status_label || m.state}`);
    return { state: "available", label: "AI available", detail: `${active.model} is reported healthy. ${notes.length ? notes.join("; ") + ". " : ""}The next request may still be subject to provider limits.` };
  }
  if (status.models.some(m => m.checking)) {
    return { state: "unknown", label: "Reconnecting AI", detail: "A connection recovery check is running. Local tools and saved answers still work." };
  }
  if (status.configured && status.models.some(m => m.state === "healthy" && m.daily_remaining > 0 && m.verified === false)) {
    return { state: "unknown", label: "AI not verified", detail: "A model is configured, but no successful connection check or AI request has been recorded yet." };
  }
  const configured = status.models.filter(m => m.state !== "unconfigured");
  const reasons = configured.map(m => `${m.model}: ${m.daily_remaining <= 0 ? "daily allowance exhausted" : m.message || m.status_label || m.state}${m.cooldown_seconds_remaining > 0 ? ` (retry in about ${m.cooldown_seconds_remaining}s)` : ""}`).join("; ");
  return { state: "unavailable", label: "AI unavailable", detail: status.configured ? reasons || "No model is currently reported healthy." : "No AI model is configured. Local tools and saved results still work." };
}
