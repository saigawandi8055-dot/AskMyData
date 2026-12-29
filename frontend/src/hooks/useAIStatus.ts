"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { describeAIStatus } from "@/lib/aiStatus";
import type { ProvidersStatusResponse } from "@/lib/types";

// Reads the backend's existing health snapshot; never sends a generation request.
export function useAIStatus(remaining?: number) {
  const [providerStatus, setProviderStatus] = useState<ProvidersStatusResponse | null>(null);
  const [failed, setFailed] = useState(false);
  const mounted = useRef(false);
  const requestId = useRef(0);
  const activeRequest = useRef<AbortController | null>(null);
  const refresh = useCallback(async () => {
    if (!mounted.current) return;
    const id = ++requestId.current;
    activeRequest.current?.abort();
    const controller = new AbortController();
    activeRequest.current = controller;
    const timeout = window.setTimeout(() => controller.abort(), 5_000);
    try {
      const result = await api.providersStatus(controller.signal);
      if (mounted.current && id === requestId.current) {
        setProviderStatus(result);
        setFailed(false);
      }
    } catch {
      if (mounted.current && id === requestId.current) setFailed(true);
    } finally {
      window.clearTimeout(timeout);
      if (activeRequest.current === controller) activeRequest.current = null;
    }
  }, []);
  useEffect(() => {
    mounted.current = true;
    const onVisible = () => { if (!document.hidden) void refresh(); };
    void refresh();
    const timer = window.setInterval(onVisible, 15_000);
    window.addEventListener("focus", onVisible);
    document.addEventListener("visibilitychange", onVisible);
    // Workspace query completion can ask the navbar to refresh immediately.
    window.addEventListener("askmydata:ai-status", onVisible);
    return () => {
      mounted.current = false;
      requestId.current += 1;
      activeRequest.current?.abort();
      window.clearInterval(timer);
      window.removeEventListener("focus", onVisible);
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("askmydata:ai-status", onVisible);
    };
  }, [refresh]);
  return { providerStatus, aiStatus: describeAIStatus(providerStatus, remaining, failed), refresh };
}
