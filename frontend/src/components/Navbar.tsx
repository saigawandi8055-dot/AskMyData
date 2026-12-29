"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BarChart3, BookOpen, Clock, Database, Sparkles, User } from "lucide-react";
import { useAIStatus } from "@/hooks/useAIStatus";
import { AIStatusIndicator } from "./AIStatusIndicator";
import { ThemeToggle } from "./ThemeToggle";

interface NavbarProps {
  datasetId?: string;
  datasetName?: string;
  quota?: { remaining: number; cap: number } | null;
  isHome?: boolean;
}

export function Navbar({ datasetId, datasetName, quota, isHome = false }: NavbarProps) {
  const pathname = usePathname();
  const { aiStatus } = useAIStatus(quota?.remaining);

  const navLink = (href: string, label: string, icon: React.ReactNode) => {
    const active = pathname === href;
    return (
      <Link
        href={href}
        aria-label={label}
        aria-current={active ? "page" : undefined}
        className={`inline-flex items-center gap-1.5 rounded-full px-2 py-1.5 lg:px-3 text-xs lg:text-sm font-medium transition ${
          active
            ? "bg-royal-gradient text-white shadow-sm"
            : "text-slateBlue hover:bg-surfaceMuted hover:text-ink"
        }`}
      >
        {icon}
        <span className="hidden xl:inline">{label}</span>
      </Link>
    );
  };

  return (
    <header className="glass-header sticky top-0 z-40 border-b border-borderSoft">
      <div className="mx-auto flex min-h-14 max-w-[1600px] flex-wrap items-center justify-between gap-x-2 gap-y-1 px-3 py-2 sm:px-5">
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
              <span className="truncate text-sm text-textMuted hidden xl:inline max-w-[160px]">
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
          <nav className="flex max-w-full items-center gap-0.5 sm:gap-1" aria-label="Workspace navigation">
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
                {quota.remaining}/{quota.cap} AI calls left
              </span>
            )}
            <AIStatusIndicator status={aiStatus} compact />
            <ThemeToggle />
            {navLink("/account", "Account", <User className="h-4 w-4" />)}
          </nav>
        )}
      </div>
    </header>
  );
}
