"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  Database,
  LogIn,
  LogOut,
  ShieldCheck,
  Trash2,
  UserCheck,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { api } from "@/lib/api";
import type { AccountDataSummary, UserProfile } from "@/lib/types";

export default function AccountPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserProfile | null>(null);
  const [summary, setSummary] = useState<AccountDataSummary | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadAccount = async () => {
    try {
      const [me, sum] = await Promise.all([api.me(), api.dataSummary()]);
      setUser(me);
      setSummary(sum);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load account details.");
    }
  };

  useEffect(() => {
    loadAccount();
  }, []);

  const handleLogout = async () => {
    setBusy(true);
    try {
      await api.logout();
      await loadAccount();
      setMessage("Signed out. You are now browsing in guest mode.");
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteData = async () => {
    if (
      !confirm(
        "Delete all your uploaded datasets, glossaries, history, and study documents? This cannot be undone."
      )
    ) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await api.deleteMyData();
      setMessage(res.message);
      await loadAccount();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete data.");
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteAccount = async () => {
    if (
      !confirm(
        "Permanently delete your account and all saved data? You will not be able to recover it."
      )
    ) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.deleteMyAccount();
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete account.");
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-lavender">
      <Navbar />
      <main className="mx-auto w-full max-w-3xl px-4 py-10 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-ink">Account &amp; Privacy</h1>
          <p className="mt-1 text-sm text-slateBlue">
            See what data is stored for your session and delete your files or account anytime.
          </p>
        </div>

        {message && (
          <div className="rounded-2xl border border-success/30 bg-success/10 px-4 py-3 text-sm font-medium text-ink">
            {message}
          </div>
        )}
        {error && (
          <div className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 dark:border-rose-900/50 dark:bg-rose-950/40 dark:text-rose-200">
            {error}
          </div>
        )}

        {/* Profile card */}
        <section className="rounded-[24px] border border-borderSoft bg-surface p-6 shadow-soft space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-royal-gradient text-white">
                <UserCheck className="h-6 w-6" />
              </div>
              <div>
                <h2 className="text-lg font-bold text-ink">
                  {user ? (user.is_guest ? "Guest session" : user.name) : "Loading..."}
                </h2>
                <p className="text-sm text-slateBlue">
                  {user?.is_guest
                    ? "Guest uploads are temporary and auto-expire after 24 hours."
                    : user?.email}
                </p>
              </div>
            </div>

            {user?.is_guest ? (
              <Link
                href="/auth"
                className="inline-flex items-center gap-2 rounded-full bg-royal-gradient px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:opacity-95 transition"
              >
                <LogIn className="h-4 w-4" />
                Log in or sign up
              </Link>
            ) : (
              <button
                type="button"
                disabled={busy}
                onClick={handleLogout}
                className="inline-flex items-center gap-2 rounded-full border border-borderSoft px-4 py-2 text-sm font-semibold text-ink hover:bg-surfaceMuted transition"
              >
                <LogOut className="h-4 w-4" />
                Sign out
              </button>
            )}
          </div>
        </section>

        {/* Data Summary */}
        <section className="rounded-[24px] border border-borderSoft bg-surface p-6 shadow-soft space-y-4">
          <div>
            <h2 className="text-base font-bold text-ink flex items-center gap-2">
              <Database className="h-4 w-4 text-indigoBrand" />
              Your stored data
            </h2>
            <p className="mt-0.5 text-xs text-slateBlue">
              Counts of items currently linked to your session or account.
            </p>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            {[
              { label: "Datasets", value: summary?.dataset_count ?? 0 },
              { label: "Glossary terms", value: summary?.glossary_count ?? 0 },
              { label: "Saved queries", value: summary?.history_count ?? 0 },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-2xl border border-borderSoft bg-surfaceMuted p-4"
              >
                <div className="text-xs font-medium text-textMuted">{item.label}</div>
                <div className="mt-1 text-2xl font-bold tabular-nums text-ink">{item.value}</div>
              </div>
            ))}
          </div>
        </section>

        {/* Privacy & Danger zone */}
        <section className="rounded-[24px] border border-rose-200 bg-surface p-6 shadow-soft space-y-4 dark:border-rose-900/50">
          <div>
            <h2 className="text-base font-bold text-ink flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-rose-500" />
              Delete my data
            </h2>
            <p className="mt-0.5 text-xs text-slateBlue">
              Remove all uploaded spreadsheets, glossaries, and query history immediately.
            </p>
          </div>

          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              disabled={busy}
              onClick={handleDeleteData}
              className="inline-flex items-center gap-2 rounded-full border border-rose-300 bg-rose-50 px-5 py-2.5 text-sm font-semibold text-rose-700 hover:bg-rose-100 transition dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-200"
            >
              <Trash2 className="h-4 w-4" />
              Delete my data
            </button>
            {user && !user.is_guest && (
              <button
                type="button"
                disabled={busy}
                onClick={handleDeleteAccount}
                className="inline-flex items-center gap-2 rounded-full bg-rose-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-rose-700 transition"
              >
                <AlertTriangle className="h-4 w-4" />
                Delete account permanently
              </button>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
