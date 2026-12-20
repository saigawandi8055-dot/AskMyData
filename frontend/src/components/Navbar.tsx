"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BarChart3, BookOpen, Clock, Database, User } from "lucide-react";

interface NavbarProps {
  datasetId?: string;
  datasetName?: string;
  quota?: { remaining: number; cap: number } | null;
}

export function Navbar({ datasetId, datasetName, quota }: NavbarProps) {
  const pathname = usePathname();

  const navLink = (href: string, label: string, icon: React.ReactNode) => {
    const active = pathname === href;
    return (
      <Link
        href={href}
        className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
          active
            ? "bg-navy text-white"
            : "text-slateBlue hover:bg-softGrey hover:text-navy"
        }`}
      >
        {icon}
        <span className="hidden sm:inline">{label}</span>
      </Link>
    );
  };

  return (
    <header className="sticky top-0 z-30 border-b border-softGrey bg-white/95 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4 sm:px-6">
        <div className="flex items-center gap-3 min-w-0">
          <Link href="/" className="flex items-center gap-2 shrink-0">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-navy text-white font-bold text-sm">
              A
            </div>
            <span className="font-semibold tracking-tight text-navy">AskMyData</span>
          </Link>
          {datasetName && (
            <>
              <span className="text-softGrey hidden sm:inline">/</span>
              <span className="truncate text-sm text-mutedBlue hidden sm:inline max-w-[180px]">
                {datasetName}
              </span>
            </>
          )}
        </div>

        <nav className="flex items-center gap-1">
          {datasetId && (
            <>
              {navLink(`/workspace/${datasetId}`, "Workspace", <Database className="h-4 w-4" />)}
              {navLink(`/glossary/${datasetId}`, "Glossary", <BookOpen className="h-4 w-4" />)}
              {navLink(`/history/${datasetId}`, "History", <Clock className="h-4 w-4" />)}
            </>
          )}
          {navLink("/stats", "Stats", <BarChart3 className="h-4 w-4" />)}
          {quota && (
            <span
              title="Remaining daily AI calls for this session"
              className="hidden md:inline-flex items-center rounded-full bg-softGrey px-2.5 py-1 text-xs font-medium text-slateBlue ml-1"
            >
              {quota.remaining}/{quota.cap} calls
            </span>
          )}
          {navLink("/auth", "Account", <User className="h-4 w-4" />)}
        </nav>
      </div>
    </header>
  );
}
