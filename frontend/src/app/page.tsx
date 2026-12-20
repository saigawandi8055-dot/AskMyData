"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, BookOpenCheck, ShieldCheck, Sparkles } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { UploadDropzone } from "@/components/UploadDropzone";
import { api } from "@/lib/api";

export default function HomePage() {
  const router = useRouter();
  const [loading, setLoading] = useState<"upload" | "sample" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleUpload = async (files: File[]) => {
    setError(null);
    setLoading("upload");
    try {
      const ds = await api.uploadDataset(files);
      router.push(`/workspace/${ds.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed. Please check your file.");
    } finally {
      setLoading(null);
    }
  };

  const handleSample = async () => {
    setError(null);
    setLoading("sample");
    try {
      const ds = await api.loadSample();
      router.push(`/workspace/${ds.id}`);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not load sample dataset. Is the backend running on port 8000?"
      );
    } finally {
      setLoading(null);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />
      <main className="flex-1 mx-auto w-full max-w-5xl px-4 py-12 sm:py-16">
        <div className="text-center max-w-2xl mx-auto">
          <div className="inline-flex items-center gap-1.5 rounded-full bg-tealAccent/10 px-3 py-1 text-xs font-semibold text-tealAccent">
            <BookOpenCheck className="h-3.5 w-3.5" />
            Learning Business Glossary
          </div>
          <h1 className="mt-4 text-4xl sm:text-5xl font-bold tracking-tight text-navy">
            Ask your data.
            <br />
            <span className="text-slateBlue">It asks back when it&rsquo;s unsure.</span>
          </h1>
          <p className="mt-4 text-base sm:text-lg text-slateBlue leading-relaxed">
            Upload a CSV or Excel workbook and ask questions in plain English. AskMyData writes
            verified read-only SQL, picks the right chart, and remembers your exact business
            definitions forever.
          </p>
        </div>

        <div className="mt-10 max-w-2xl mx-auto space-y-4">
          <UploadDropzone onFilesSelected={handleUpload} disabled={loading !== null} />

          <div className="flex items-center gap-3 text-xs text-mutedBlue">
            <div className="h-px flex-1 bg-softGrey" />
            <span>or explore immediately</span>
            <div className="h-px flex-1 bg-softGrey" />
          </div>

          <button
            type="button"
            disabled={loading !== null}
            onClick={handleSample}
            className="w-full flex items-center justify-center gap-2 rounded-xl bg-navy px-6 py-3.5 text-sm font-semibold text-white shadow-sm hover:bg-slateBlue transition disabled:opacity-60"
          >
            <Sparkles className="h-4 w-4 text-tealAccent" />
            {loading === "sample"
              ? "Preparing sample retail dataset..."
              : "Try sample retail data (4 related tables)"}
            <ArrowRight className="h-4 w-4" />
          </button>

          {loading === "upload" && (
            <div className="rounded-lg bg-softGrey px-4 py-2.5 text-center text-sm text-navy animate-pulse">
              Cleaning columns, inferring types, and building isolated SQLite database...
            </div>
          )}

          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
              {error}
            </div>
          )}
        </div>

        <div className="mt-16 grid gap-5 sm:grid-cols-3">
          <div className="rounded-xl border border-softGrey bg-white p-5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-tealAccent/10 text-tealAccent">
              <BookOpenCheck className="h-5 w-5" />
            </div>
            <h2 className="mt-3 text-sm font-semibold text-navy">1. Never guesses vague terms</h2>
            <p className="mt-1 text-sm text-slateBlue">
              Ask &ldquo;Who is my best customer?&rdquo; and pick between highest revenue, most
              orders, or most recent. Your choice is saved to the dataset glossary.
            </p>
          </div>
          <div className="rounded-xl border border-softGrey bg-white p-5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-navy/10 text-navy">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <h2 className="mt-3 text-sm font-semibold text-navy">2. Read-only SQL safety gate</h2>
            <p className="mt-1 text-sm text-slateBlue">
              Every query is AST-validated against your real schema and run on an isolated
              read-only SQLite file with row limits and a 5s timeout.
            </p>
          </div>
          <div className="rounded-xl border border-softGrey bg-white p-5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slateBlue/10 text-slateBlue">
              <Sparkles className="h-5 w-5" />
            </div>
            <h2 className="mt-3 text-sm font-semibold text-navy">3. Charts, SQL &amp; reports</h2>
            <p className="mt-1 text-sm text-slateBlue">
              Deterministic bar, line, or pie charts, plain-English explanations, one-click CSV
              and PDF exports, and verified few-shot learning.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
