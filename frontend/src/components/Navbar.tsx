"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { BarChart3, BookOpen, Clock, Database, Sparkles, User } from "lucide-react";
import { api } from "@/lib/api";
import type { ProvidersStatusResponse } from "@/lib/types";
import { ThemeToggle } from "./ThemeToggle";

interface NavbarProps {
  datasetId?: string;
  datasetName?: string;
  quota?: { remaining: number; cap: number } | null;
  isHome?: boolean;
}

export function Navbar({ datasetId, datasetName, quota, isHome = false }: NavbarProps) {
  const pathname = usePathname();
  const [providerStatus, setProviderStatus] = useState<ProvidersStatusResponse | null>(null);

  useEffect(() => {
    let active = true;
    api
      .providersStatus()
      .then((res) => {
        if (active) setProviderStatus(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const hasHealthy = providerStatus?.models.some((m) => m.state === "healthy") ?? false;
  const hasCooling = providerStatus?.models.some((m) => m.state === "cooling_down") ?? false;
  const statusDotClass = !providerStatus?.configured
    ? "bg-textMuted"
    : hasHealthy
    ? "bg-success"
    : hasCooling
    ? "bg-goldAccent"
    : "bg-rose-500";
  const statusTitle = !providerStatus
    ? "Checking AI status"
    : !providerStatus.configured
    ? "Not configured"
    : providerStatus.models
        .map((m) => `${m.model}: ${m.status_label || m.state}${m.message ? ` — ${m.message}` : ""}`)
        .join(" | ");

  const navLink = (href: string, label: string, icon: React.ReactNode) => {
    const active = pathname === href;
    return (
      <Link
        href={href}
        className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm font-medium transition ${
          active
            ? "bg-royal-gradient text-white shadow-sm"
            : "text-slateBlue hover:bg-surfaceMuted hover:text-ink"
        }`}
      >
        {icon}
        <span className="hidden sm:inline">{label}</span>
      </Link>
    );
  };

  return (
    <header className="glass-header sticky top-0 z-40 border-b border-borderSoft">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6">
        <div className="flex items-center gap-3 min-w-0">
          <Link href="/" className="flex items-center gap-2.5 shrink-0 group">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-royal-gradient text-white shadow-sm">
              <Sparkles className="h-4.5 w-4.5 text-goldAccent" />
            </div>
            <span className="text-base font-bold tracking-tight text-ink">AskMyData</span>
          </Link>
          {datasetName && (
            <>
              <span className="text-borderSoft hidden sm:inline">/</span>
              <span className="truncate text-sm text-textMuted hidden sm:inline max-w-[180px]">
                {datasetName}
              </span>
            </>
          )}
        </div>

        {isHome ? (
          <nav className="flex items-center gap-2 sm:gap-4" aria-label="Main navigation">
            <a
              href="#how-it-works"
              className="hidden md:inline-block text-sm font-medium text-slateBlue hover:text-ink transition"
            >
              How it works
            </a>
            <a
              href="#two-tools"
              className="hidden md:inline-block text-sm font-medium text-slateBlue hover:text-ink transition"
            >
              Data Assistant
            </a>
            <Link
              href="/study"
              className="hidden md:inline-block text-sm font-medium text-slateBlue hover:text-ink transition"
            >
              Study Corner
            </Link>
            <ThemeToggle />
            <Link
              href="/auth"
              className="rounded-full px-3.5 py-2 text-sm font-medium text-ink hover:bg-surfaceMuted transition"
            >
              Log in
            </Link>
            <a
              href="#get-started"
              className="rounded-full bg-royal-gradient px-4 py-2 text-sm font-semibold text-white shadow-sm hover:opacity-95 transition whitespace-nowrap"
            >
              Get started free
            </a>
          </nav>
        ) : (
          <nav className="flex items-center gap-1.5" aria-label="Workspace navigation">
            {datasetId && (
              <>
                {navLink(`/workspace/${datasetId}`, "Workspace", <Database className="h-4 w-4" />)}
                {navLink(`/glossary/${datasetId}`, "Glossary", <BookOpen className="h-4 w-4" />)}
                {navLink(`/history/${datasetId}`, "History", <Clock className="h-4 w-4" />)}
              </>
            )}
            {navLink("/study", "Study", <BookOpen className="h-4 w-4" />)}
            {navLink("/stats", "Stats", <BarChart3 className="h-4 w-4" />)}
            {quota && (
              <span
                title="Remaining daily AI calls for this session"
                className="hidden lg:inline-flex items-center gap-1.5 rounded-full border border-borderSoft bg-surface px-2.5 py-1 text-xs font-medium text-slateBlue ml-1 tabular-nums"
              >
                <span className={`h-2 w-2 rounded-full ${statusDotClass}`} title={statusTitle} />
                {quota.remaining}/{quota.cap} AI calls left
              </span>
            )}
            {!quota && providerStatus && (
              <span
                title={statusTitle}
                className="hidden lg:inline-flex items-center gap-1.5 rounded-full border border-borderSoft bg-surface px-2.5 py-1 text-xs font-medium text-slateBlue"
              >
                <span className={`h-2 w-2 rounded-full ${statusDotClass}`} />
                AI
              </span>
            )}
            <ThemeToggle />
            {navLink("/account", "Account", <User className="h-4 w-4" />)}
          </nav>
        )}
      </div>
    </header>
  );
}
