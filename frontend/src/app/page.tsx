"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  BookOpenCheck,
  Briefcase,
  CheckCircle2,
  Clock,
  Code2,
  Database,
  FileSearch,
  GraduationCap,
  HelpCircle,
  Lock,
  ShieldCheck,
  Sparkles,
  Upload,
} from "lucide-react";
import { HeroPreview } from "@/components/HeroPreview";
import { Navbar } from "@/components/Navbar";
import { PdfPreviewCard } from "@/components/PdfPreviewCard";
import { UploadDropzone } from "@/components/UploadDropzone";
import { api } from "@/lib/api";
import type { PdfPreviewResponse } from "@/lib/types";

export default function HomePage() {
  const router = useRouter();
  const uploadSectionRef = useRef<HTMLDivElement>(null);
  const [loading, setLoading] = useState<"upload" | "sample" | null>(null);
  const [pdfPreview, setPdfPreview] = useState<PdfPreviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleUpload = async (files: File[]) => {
    setError(null);
    setPdfPreview(null);
    if (files.length === 1 && files[0].name.toLowerCase().endsWith(".pdf")) {
      setLoading("upload");
      try {
        const preview = await api.previewPdf(files[0]);
        setPdfPreview(preview);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Could not read PDF tables. Try a text-based PDF, or upload CSV or Excel."
        );
      } finally {
        setLoading(null);
      }
      return;
    }

    setLoading("upload");
    try {
      const ds = await api.uploadDataset(files);
      router.push(`/workspace/${ds.id}`);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Upload failed. Check that your file is a valid CSV or XLSX under 10 MB."
      );
    } finally {
      setLoading(null);
    }
  };

  const handleConfirmPdf = async (
    tables: {
      table_name: string;
      include: boolean;
      first_row_is_header: boolean;
      rows: string[][];
    }[]
  ) => {
    if (!pdfPreview) return;
    setError(null);
    setLoading("upload");
    try {
      const ds = await api.confirmPdf(pdfPreview.filename.replace(/\.pdf$/i, ""), tables);
      router.push(`/workspace/${ds.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load selected PDF tables.");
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
          : "Could not load sample data. Make sure the backend server is running on port 8000."
      );
    } finally {
      setLoading(null);
    }
  };

  const scrollToUpload = () => {
    uploadSectionRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="min-h-screen flex flex-col bg-lavender text-ink">
      {/* 1. Sticky glass header */}
      <Navbar isHome />

      <main className="flex-1">
        {/* 2 & 3. Hero + Animated Product Preview */}
        <section className="hero-backdrop border-b border-borderSoft">
          <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 py-12 sm:px-6 lg:grid-cols-12 lg:py-16">
            <div className="lg:col-span-6 space-y-6">
              <div className="inline-flex items-center gap-2 rounded-full border border-goldAccent/40 bg-goldAccent/15 px-3.5 py-1 text-xs font-semibold text-ink">
                <Sparkles className="h-3.5 w-3.5 text-goldAccent" />
                Free to try · No sign-up required
              </div>

              <h1 className="text-4xl font-extrabold tracking-tight text-ink sm:text-5xl lg:text-[3.4rem] leading-[1.08] max-w-[16ch]">
                Ask your data.{" "}
                <span className="bg-royal-gradient bg-clip-text text-transparent">
                  Get answers you can trust.
                </span>
              </h1>

              <p className="text-base sm:text-lg text-slateBlue leading-relaxed max-w-[54ch]">
                Upload a spreadsheet and ask questions in plain English. AskMyData shows its work
                and asks back when a term is unclear.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="button"
                  disabled={loading !== null}
                  onClick={handleSample}
                  className="inline-flex items-center gap-2 rounded-full bg-royal-gradient px-6 py-3.5 text-sm font-semibold text-white shadow-glow hover:opacity-95 transition disabled:opacity-60"
                >
                  {loading === "sample" ? "Preparing sample data..." : "Try sample data"}
                  <ArrowRight className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  disabled={loading !== null}
                  onClick={scrollToUpload}
                  className="inline-flex items-center gap-2 rounded-full border border-borderSoft bg-surface px-6 py-3.5 text-sm font-semibold text-ink shadow-sm hover:border-indigoBrand hover:bg-surfaceMuted transition disabled:opacity-60"
                >
                  <Upload className="h-4 w-4 text-indigoBrand" />
                  Upload your file
                </button>
              </div>

              {error && (
                <div
                  role="alert"
                  className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 dark:border-rose-900/50 dark:bg-rose-950/40 dark:text-rose-200"
                >
                  {error}
                </div>
              )}

              <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs font-medium text-textMuted pt-1">
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-success" />
                  Read-only safe queries
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Clock className="h-4 w-4 text-indigoBrand" />
                  Guest data auto-expires in 24h
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-success" />
                  CSV &amp; multi-sheet Excel
                </span>
              </div>
            </div>

            <div className="lg:col-span-6">
              <HeroPreview />
            </div>
          </div>
        </section>

        {/* Inline Upload Zone anchor ("Get started free" / "Upload your file") */}
        <section
          id="get-started"
          ref={uploadSectionRef}
          className="mx-auto max-w-4xl px-4 py-12 sm:px-6"
        >
          <div className="rounded-[24px] border border-borderSoft bg-surface p-6 sm:p-8 shadow-soft">
            <div className="mb-5 text-center max-w-xl mx-auto">
              <h2 className="text-2xl font-bold text-ink">Start with your own spreadsheet</h2>
              <p className="mt-1.5 text-sm text-slateBlue">
                Drop one or more CSV files, or an Excel workbook with multiple sheets. We clean
                column names and detect relationships automatically.
              </p>
            </div>
            <UploadDropzone onFilesSelected={handleUpload} disabled={loading !== null} />
            {pdfPreview && (
              <PdfPreviewCard
                preview={pdfPreview}
                busy={loading === "upload"}
                onCancel={() => setPdfPreview(null)}
                onConfirm={handleConfirmPdf}
              />
            )}
            {loading === "upload" && (
              <div className="mt-4 rounded-2xl border border-borderSoft bg-surfaceMuted p-4 text-center text-sm font-medium text-ink">
                <div className="mx-auto mb-2 h-2.5 w-48 rounded-full skeleton-shimmer" />
                Preparing your isolated database and detecting column types...
              </div>
            )}
          </div>
        </section>

        {/* 4. "Two tools, one place" */}
        <section id="two-tools" className="mx-auto max-w-7xl px-4 py-14 sm:px-6">
          <div className="text-center max-w-2xl mx-auto mb-10">
            <h2 className="text-3xl font-bold tracking-tight text-ink">Two tools, one place</h2>
            <p className="mt-2 text-base text-slateBlue">
              Built to turn messy files into clear answers without making you learn formulas or
              code.
            </p>
          </div>

          <div className="grid gap-6 md:grid-cols-2">
            {/* Data Assistant card */}
            <div className="rounded-[24px] border border-borderSoft bg-surface p-7 shadow-soft flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-royal-gradient text-white shadow-sm">
                    <Database className="h-6 w-6" />
                  </div>
                  <span className="rounded-full bg-success/15 px-3 py-1 text-xs font-semibold text-success">
                    Available now
                  </span>
                </div>
                <h3 className="mt-5 text-2xl font-bold text-ink">Data Assistant</h3>
                <p className="mt-2 text-sm sm:text-base text-slateBlue leading-relaxed max-w-[48ch]">
                  Upload a spreadsheet and ask questions in plain English. It shows the SQL it ran
                  and asks when a term is unclear.
                </p>
              </div>
              <div className="mt-6">
                <button
                  type="button"
                  disabled={loading !== null}
                  onClick={handleSample}
                  className="inline-flex items-center gap-2 rounded-full border border-indigoBrand/30 bg-surfaceMuted px-5 py-2.5 text-sm font-semibold text-indigoBrand hover:bg-indigoBrand hover:text-white transition"
                >
                  Open with sample data
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>

            {/* Study Corner card */}
            <div
              id="study-corner"
              className="rounded-[24px] border border-borderSoft bg-gradient-to-br from-surface to-blush p-7 shadow-soft flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-royalPurple/15 text-royalPurple">
                    <BookOpen className="h-6 w-6" />
                  </div>
                  <span className="rounded-full bg-success/15 px-3 py-1 text-xs font-semibold text-success">
                    Available now
                  </span>
                </div>
                <h3 className="mt-5 text-2xl font-bold text-ink">Study Corner</h3>
                <p className="mt-2 text-sm sm:text-base text-slateBlue leading-relaxed max-w-[48ch]">
                  Upload notes, slides or a syllabus. Get a summary, important points, key terms
                  and revision questions, each with its source page.
                </p>
              </div>
              <div className="mt-6">
                <Link
                  href="/study"
                  className="inline-flex items-center gap-2 rounded-full border border-royalPurple/30 bg-surfaceMuted px-5 py-2.5 text-sm font-semibold text-royalPurple hover:bg-royalPurple hover:text-white transition"
                >
                  Open Study Corner
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* 5. "Made for everyone" */}
        <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6">
          <div className="text-center max-w-2xl mx-auto mb-10">
            <h2 className="text-3xl font-bold tracking-tight text-ink">Made for everyone</h2>
            <p className="mt-2 text-base text-slateBlue">
              You do not need to write SQL or build pivot tables to get clear insights.
            </p>
          </div>
          <div className="grid gap-5 sm:grid-cols-3">
            {[
              {
                icon: <GraduationCap className="h-5 w-5" />,
                title: "Students",
                desc: "Explore project datasets quickly and verify every chart and query behind your findings.",
              },
              {
                icon: <Briefcase className="h-5 w-5" />,
                title: "Small businesses",
                desc: "Track top customers, monthly sales, and slow-moving items straight from your Excel exports.",
              },
              {
                icon: <BarChart3 className="h-5 w-5" />,
                title: "Analysts",
                desc: "Save shared business definitions once so every follow-up question stays consistent.",
              },
            ].map((item) => (
              <div
                key={item.title}
                className="rounded-[20px] border border-borderSoft bg-surface p-6 shadow-sm"
              >
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-surfaceMuted text-indigoBrand">
                  {item.icon}
                </div>
                <h3 className="mt-4 text-lg font-bold text-ink">{item.title}</h3>
                <p className="mt-1.5 text-sm text-slateBlue leading-relaxed">{item.desc}</p>
              </div>
            ))}
          </div>
        </section>

        {/* 6. "How it works" */}
        <section id="how-it-works" className="border-y border-borderSoft bg-surface/60">
          <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
            <div className="text-center max-w-2xl mx-auto mb-10">
              <h2 className="text-3xl font-bold tracking-tight text-ink">How it works</h2>
              <p className="mt-2 text-base text-slateBlue">
                Three calm steps from a raw spreadsheet to an answer you can share.
              </p>
            </div>
            <div className="grid gap-6 sm:grid-cols-3">
              {[
                {
                  step: "1",
                  icon: <Upload className="h-5 w-5" />,
                  title: "Upload",
                  desc: "Add one or more CSV or Excel files, or start with our sample retail store.",
                },
                {
                  step: "2",
                  icon: <HelpCircle className="h-5 w-5" />,
                  title: "Ask",
                  desc: "Type your question in everyday English. No formulas or column codes needed.",
                },
                {
                  step: "3",
                  icon: <BookOpenCheck className="h-5 w-5" />,
                  title: "Confirm and learn",
                  desc: "Pick what a vague term means once, and AskMyData remembers it for every future question.",
                },
              ].map((s) => (
                <div
                  key={s.step}
                  className="rounded-[20px] border border-borderSoft bg-surface p-6 shadow-sm"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-royal-gradient text-white">
                      {s.icon}
                    </div>
                    <span className="text-xs font-bold uppercase tracking-wider text-textMuted">
                      Step {s.step}
                    </span>
                  </div>
                  <h3 className="mt-4 text-lg font-bold text-ink">{s.title}</h3>
                  <p className="mt-1.5 text-sm text-slateBlue leading-relaxed">{s.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* 7. Feature grid */}
        <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
          <div className="text-center max-w-2xl mx-auto mb-10">
            <h2 className="text-3xl font-bold tracking-tight text-ink">
              Designed for clarity and safety
            </h2>
            <p className="mt-2 text-base text-slateBlue">
              Every detail keeps your data safe and makes results easy to double-check.
            </p>
          </div>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {[
              {
                icon: <BookOpenCheck className="h-5 w-5 text-indigoBrand" />,
                title: "Learns your definitions",
                desc: "Your glossary saves what terms like “best customer” mean for your dataset.",
              },
              {
                icon: <HelpCircle className="h-5 w-5 text-royalPurple" />,
                title: "Asks instead of guessing",
                desc: "When a question can mean two different things, it pauses and offers clear choices.",
              },
              {
                icon: <ShieldCheck className="h-5 w-5 text-success" />,
                title: "Read-only and safe",
                desc: "Every query is checked against your schema and blocked from editing or deleting data.",
              },
              {
                icon: <Code2 className="h-5 w-5 text-royalBlue" />,
                title: "Shows its work",
                desc: "Expand “View SQL” on any answer to see the exact query, assumptions, and timing.",
              },
              {
                icon: <Clock className="h-5 w-5 text-goldAccent" />,
                title: "Your data is temporary",
                desc: "Guest uploads expire automatically after 24 hours, and you can delete data anytime.",
              },
              {
                icon: <FileSearch className="h-5 w-5 text-indigoBrand" />,
                title: "Answers cite their sources",
                desc: "See the exact tables, glossary definitions, and confidence label behind each result.",
              },
            ].map((f) => (
              <div
                key={f.title}
                className="rounded-[20px] border border-borderSoft bg-surface p-6 shadow-sm hover:border-indigoBrand/40 transition"
              >
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-surfaceMuted">
                  {f.icon}
                </div>
                <h3 className="mt-4 text-base font-bold text-ink">{f.title}</h3>
                <p className="mt-1.5 text-sm text-slateBlue leading-relaxed">{f.desc}</p>
              </div>
            ))}
          </div>
        </section>

        {/* 8. Trust strip */}
        <section className="mx-auto max-w-7xl px-4 pb-14 sm:px-6">
          <div className="rounded-[24px] bg-royal-gradient p-7 sm:p-9 text-white shadow-glow">
            <div className="grid gap-6 sm:grid-cols-3 text-center sm:text-left">
              <div className="flex flex-col sm:flex-row items-center sm:items-start gap-3">
                <Clock className="h-6 w-6 text-goldAccent shrink-0 mt-0.5" />
                <div>
                  <div className="font-bold">Temporary data</div>
                  <p className="text-sm text-white/80">
                    Guest datasets are automatically cleaned up after 24 hours.
                  </p>
                </div>
              </div>
              <div className="flex flex-col sm:flex-row items-center sm:items-start gap-3">
                <Lock className="h-6 w-6 text-goldAccent shrink-0 mt-0.5" />
                <div>
                  <div className="font-bold">Read-only access</div>
                  <p className="text-sm text-white/80">
                    Isolated SQLite database blocks writes, drops, and timeouts safely.
                  </p>
                </div>
              </div>
              <div className="flex flex-col sm:flex-row items-center sm:items-start gap-3">
                <Sparkles className="h-6 w-6 text-goldAccent shrink-0 mt-0.5" />
                <div>
                  <div className="font-bold">Free to try</div>
                  <p className="text-sm text-white/80">
                    Explore the sample retail store immediately with no account needed.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* Friendly Footer */}
      <footer className="border-t border-borderSoft bg-surface py-8">
        <div className="mx-auto flex max-w-7xl flex-col sm:flex-row items-center justify-between gap-4 px-4 sm:px-6 text-sm text-slateBlue">
          <div className="flex items-center gap-2 font-semibold text-ink">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-royal-gradient text-white">
              <Sparkles className="h-3.5 w-3.5 text-goldAccent" />
            </span>
            AskMyData
          </div>
          <p className="text-xs text-textMuted">
            Ask your data in plain English. Clear SQL, honest assumptions, safe by design.
          </p>
          <div className="flex items-center gap-5 text-xs font-semibold">
            <a
              href="https://github.com"
              target="_blank"
              rel="noreferrer"
              className="hover:text-indigoBrand transition"
            >
              GitHub
            </a>
            <a
              href="https://github.com#readme"
              target="_blank"
              rel="noreferrer"
              className="hover:text-indigoBrand transition"
            >
              README
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
