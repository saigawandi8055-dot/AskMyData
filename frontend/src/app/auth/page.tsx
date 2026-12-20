"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { LogOut, UserCheck } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { api } from "@/lib/api";
import type { UserProfile } from "@/lib/types";

export default function AuthPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserProfile | null>(null);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.me().then(setUser).catch(() => {});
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
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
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
    <div className="min-h-screen flex flex-col bg-offWhite">
      <Navbar />
      <main className="mx-auto w-full max-w-md px-4 py-12">
        <div className="rounded-2xl border border-softGrey bg-white p-6 shadow-sm space-y-5">
          {user && !user.is_guest ? (
            <div className="text-center space-y-3">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-tealAccent/15 text-tealAccent">
                <UserCheck className="h-6 w-6" />
              </div>
              <h1 className="text-xl font-bold text-navy">Signed in as {user.name}</h1>
              <p className="text-sm text-mutedBlue">{user.email}</p>
              <p className="text-xs text-slateBlue">
                Your datasets, glossaries, and history persist across sessions.
              </p>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-lg border border-softGrey px-4 py-2 text-sm font-medium text-navy hover:bg-softGrey"
              >
                <LogOut className="h-4 w-4" /> Sign out
              </button>
            </div>
          ) : (
            <>
              <div>
                <h1 className="text-xl font-bold text-navy">
                  {mode === "login" ? "Sign in (optional)" : "Create an account"}
                </h1>
                <p className="mt-1 text-xs text-slateBlue">
                  Guest mode works without an account (24h TTL). Sign in to keep datasets and
                  business glossaries permanently.
                </p>
              </div>

              <div className="flex rounded-lg bg-softGrey p-1 text-xs font-medium">
                <button
                  type="button"
                  onClick={() => setMode("login")}
                  className={`flex-1 rounded-md py-1.5 ${mode === "login" ? "bg-white text-navy shadow-sm" : "text-slateBlue"}`}
                >
                  Sign in
                </button>
                <button
                  type="button"
                  onClick={() => setMode("register")}
                  className={`flex-1 rounded-md py-1.5 ${mode === "register" ? "bg-white text-navy shadow-sm" : "text-slateBlue"}`}
                >
                  Register
                </button>
              </div>

              <form onSubmit={handleSubmit} className="space-y-3">
                {mode === "register" && (
                  <input
                    type="text"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Display name"
                    className="w-full rounded-lg border border-softGrey px-3 py-2 text-sm focus:border-tealAccent focus:outline-none"
                  />
                )}
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Email address"
                  className="w-full rounded-lg border border-softGrey px-3 py-2 text-sm focus:border-tealAccent focus:outline-none"
                />
                <input
                  type="password"
                  required
                  minLength={mode === "register" ? 8 : 1}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={mode === "register" ? "Password (min 8 characters)" : "Password"}
                  className="w-full rounded-lg border border-softGrey px-3 py-2 text-sm focus:border-tealAccent focus:outline-none"
                />
                {error && (
                  <div className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-rose-700">
                    {error}
                  </div>
                )}
                <button
                  type="submit"
                  disabled={busy}
                  className="w-full rounded-lg bg-navy py-2.5 text-sm font-semibold text-white hover:bg-slateBlue disabled:opacity-60"
                >
                  {busy ? "Please wait..." : mode === "login" ? "Sign in" : "Create account"}
                </button>
              </form>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
