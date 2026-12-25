"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, LogOut, UserCheck } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { api } from "@/lib/api";
import type { HealthInfo, UserProfile } from "@/lib/types";

export default function AuthPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserProfile | null>(null);
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.me().then(setUser).catch(() => {});
    api.health().then(setHealth).catch(() => {});
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const res =
        mode === "register"
          ? await api.register(email, password, name)
          : await api.login(email, password);
      setUser(res.user);
      router.push("/account");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed. Please check your details.");
    } finally {
      setBusy(false);
    }
  };

  const handleLogout = async () => {
    await api.logout();
    const me = await api.me();
    setUser(me);
  };

  return (
    <div className="min-h-screen flex flex-col bg-lavender">
      <Navbar />
      <main className="mx-auto w-full max-w-md px-4 py-12">
        <div className="rounded-[24px] border border-borderSoft bg-surface p-7 shadow-soft space-y-5">
          {user && !user.is_guest ? (
            <div className="text-center space-y-3">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-success/15 text-success">
                <UserCheck className="h-6 w-6" />
              </div>
              <h1 className="text-xl font-bold text-ink">Signed in as {user.name}</h1>
              <p className="text-sm text-textMuted">{user.email}</p>
              <p className="text-xs text-slateBlue">
                Your datasets, glossaries, and history persist across sessions.
              </p>
              <div className="flex flex-wrap justify-center gap-2 pt-2">
                <Link
                  href="/account"
                  className="inline-flex items-center gap-1.5 rounded-full bg-royal-gradient px-5 py-2 text-sm font-semibold text-white"
                >
                  Open account <ArrowRight className="h-4 w-4" />
                </Link>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex items-center gap-1.5 rounded-full border border-borderSoft px-4 py-2 text-sm font-semibold text-ink hover:bg-surfaceMuted"
                >
                  <LogOut className="h-4 w-4" /> Sign out
                </button>
              </div>
            </div>
          ) : (
            <>
              <div>
                <h1 className="text-2xl font-bold text-ink">
                  {mode === "login" ? "Welcome back" : "Create your account"}
                </h1>
                <p className="mt-1 text-xs text-slateBlue leading-relaxed">
                  Guest mode works without an account (24h auto-expiry). Sign in to keep your
                  spreadsheets and business glossary longer.
                </p>
              </div>

              <div className="flex rounded-full bg-surfaceMuted p-1 text-xs font-semibold">
                <button
                  type="button"
                  onClick={() => setMode("login")}
                  className={`flex-1 rounded-full py-2 transition ${
                    mode === "login" ? "bg-surface text-ink shadow-sm" : "text-slateBlue"
                  }`}
                >
                  Log in
                </button>
                <button
                  type="button"
                  onClick={() => setMode("register")}
                  className={`flex-1 rounded-full py-2 transition ${
                    mode === "register" ? "bg-surface text-ink shadow-sm" : "text-slateBlue"
                  }`}
                >
                  Sign up
                </button>
              </div>

              <form onSubmit={handleSubmit} className="space-y-3">
                {mode === "register" && (
                  <input
                    type="text"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Display name"
                    className="w-full rounded-full border border-borderSoft bg-surfaceMuted px-4 py-2.5 text-sm text-ink placeholder:text-textMuted focus:border-indigoBrand focus:bg-surface focus:outline-none"
                  />
                )}
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Email address"
                  className="w-full rounded-full border border-borderSoft bg-surfaceMuted px-4 py-2.5 text-sm text-ink placeholder:text-textMuted focus:border-indigoBrand focus:bg-surface focus:outline-none"
                />
                <input
                  type="password"
                  required
                  minLength={mode === "register" ? 8 : 1}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={mode === "register" ? "Password (min 8 characters)" : "Password"}
                  className="w-full rounded-full border border-borderSoft bg-surfaceMuted px-4 py-2.5 text-sm text-ink placeholder:text-textMuted focus:border-indigoBrand focus:bg-surface focus:outline-none"
                />
                {error && (
                  <div className="rounded-2xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700 dark:border-rose-900/50 dark:bg-rose-950/40 dark:text-rose-200">
                    {error}
                  </div>
                )}
                <button
                  type="submit"
                  disabled={busy}
                  className="w-full rounded-full bg-royal-gradient py-3 text-sm font-semibold text-white shadow-sm hover:opacity-95 disabled:opacity-60 transition"
                >
                  {busy ? "Please wait..." : mode === "login" ? "Log in" : "Create free account"}
                </button>
              </form>

              <div className="border-t border-borderSoft pt-4 text-center">
                <p className="text-xs text-textMuted">
                  {health?.google_auth_enabled
                    ? "Google sign-in is enabled on this server."
                    : "Google sign-in can be enabled by adding GOOGLE_CLIENT_ID in your server .env."}
                </p>
              </div>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
