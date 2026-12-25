"use client";

import { useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  Briefcase,
  Check,
  CheckCircle2,
  Copy,
  Download,
  FileText,
  GraduationCap,
  Pencil,
  Printer,
  RefreshCw,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { api } from "@/lib/api";
import type {
  QuotaInfo,
  StudyChunk,
  StudyDocumentSummary,
  StudyGlossaryEntry,
  StudySourceCitation,
  StudyTabResult,
} from "@/lib/types";

const STUDY_TABS = [
  { id: "summary", label: "Summary" },
  { id: "important_points", label: "Important points" },
  { id: "key_terms", label: "Key terms" },
  { id: "revision_questions", label: "Revision questions" },
] as const;

const WORK_TABS = [
  { id: "executive_summary", label: "Executive summary" },
  { id: "key_decisions", label: "Key decisions" },
  { id: "action_items", label: "Action items" },
  { id: "risks_questions", label: "Risks & open questions" },
] as const;

export default function StudyCornerPage() {
  const [docs, setDocs] = useState<StudyDocumentSummary[]>([]);
  const [activeDoc, setActiveDoc] = useState<StudyDocumentSummary | null>(null);
  const [quota, setQuota] = useState<QuotaInfo | null>(null);

  const [mode, setMode] = useState<"study" | "work">("study");
  const [activeTab, setActiveTab] = useState<string>("summary");
  const [focusOn, setFocusOn] = useState("");
  const [tabCache, setTabCache] = useState<Record<string, StudyTabResult>>({});

  const [pastedText, setPastedText] = useState("");
  const [pasteTitle, setPasteTitle] = useState("");
  const [showPaste, setShowPaste] = useState(false);

  const [uploading, setUploading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [progressMsg, setProgressMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  // Side panel for inspecting exact source passage
  const [inspectedCitation, setInspectedCitation] = useState<{
    citation: StudySourceCitation;
    chunk: StudyChunk | null;
  } | null>(null);

  // Per-document glossary editing
  const [glossary, setGlossary] = useState<StudyGlossaryEntry[]>([]);
  const [editingTerm, setEditingTerm] = useState<string | null>(null);
  const [editDef, setEditDef] = useState("");

  useEffect(() => {
    Promise.all([api.listStudyDocs(), api.quota()])
      .then(([list, q]) => {
        setDocs(list);
        if (list.length > 0) setActiveDoc(list[0]);
        setQuota(q);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!activeDoc) return;
    api.listStudyGlossary(activeDoc.id).then(setGlossary).catch(() => {});
  }, [activeDoc]);

  const currentTabs = mode === "study" ? STUDY_TABS : WORK_TABS;

  const handleModeSwitch = (nextMode: "study" | "work") => {
    setMode(nextMode);
    setActiveTab(nextMode === "study" ? "summary" : "executive_summary");
  };

  const handleUploadFile = async (file: File) => {
    setError(null);
    setUploading(true);
    try {
      const doc = await api.uploadStudyDoc(file);
      setDocs((prev) => [doc, ...prev]);
      setActiveDoc(doc);
      setTabCache({});
      setInspectedCitation(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not read document.");
    } finally {
      setUploading(false);
    }
  };

  const handlePasteSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pastedText.trim()) return;
    setError(null);
    setUploading(true);
    try {
      const doc = await api.uploadStudyDoc(null, pastedText, pasteTitle || "Pasted Notes");
      setDocs((prev) => [doc, ...prev]);
      setActiveDoc(doc);
      setTabCache({});
      setPastedText("");
      setPasteTitle("");
      setShowPaste(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not process pasted text.");
    } finally {
      setUploading(false);
    }
  };

  const loadTab = async (tabId: string, regenerate = false) => {
    if (!activeDoc) return;
    setActiveTab(tabId);
    const cacheKey = `${activeDoc.id}:${mode}:${tabId}:${focusOn.trim().toLowerCase()}`;
    if (!regenerate && tabCache[cacheKey]) return;

    setError(null);
    setGenerating(true);
    setProgressMsg(`Reading ${activeDoc.chunks[0]?.ref || "document"}–${activeDoc.chunks[activeDoc.chunks.length - 1]?.ref || ""}...`);
    try {
      const res = await api.generateStudyTab(activeDoc.id, mode, tabId, focusOn, regenerate);
      setTabCache((prev) => ({ ...prev, [cacheKey]: res }));
      if (res.remaining_quota !== undefined && res.daily_quota_cap !== undefined) {
        setQuota((q) => ({
          used_today: (res.daily_quota_cap ?? 0) - (res.remaining_quota ?? 0),
          cap: res.daily_quota_cap ?? 100,
          remaining: res.remaining_quota ?? 0,
          reset_date: q?.reset_date ?? "",
        }));
      }
      if (tabId === "key_terms") {
        api.listStudyGlossary(activeDoc.id).then(setGlossary).catch(() => {});
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate this tab.");
    } finally {
      setGenerating(false);
      setProgressMsg(null);
    }
  };

  const openCitation = (citation: StudySourceCitation) => {
    if (!activeDoc) return;
    const refLow = citation.ref.trim().toLowerCase();
    const matched =
      activeDoc.chunks.find((c) => c.ref.trim().toLowerCase() === refLow) ||
      activeDoc.chunks.find((c) => c.ref.toLowerCase().includes(refLow) || refLow.includes(c.ref.toLowerCase())) ||
      null;
    setInspectedCitation({ citation, chunk: matched });
  };

  const handleCopyText = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(null), 1500);
    } catch {
      // ignore
    }
  };

  const handleSaveTerm = async (term: string, sources: string[]) => {
    if (!activeDoc || !editDef.trim()) return;
    await api.upsertStudyGlossary(activeDoc.id, term, editDef.trim(), sources);
    setEditingTerm(null);
    const updated = await api.listStudyGlossary(activeDoc.id);
    setGlossary(updated);
  };

  const handleDeleteDoc = async (docId: string) => {
    await api.deleteStudyDoc(docId);
    const remaining = docs.filter((d) => d.id !== docId);
    setDocs(remaining);
    setActiveDoc(remaining[0] || null);
  };

  const currentCacheKey = activeDoc
    ? `${activeDoc.id}:${mode}:${activeTab}:${focusOn.trim().toLowerCase()}`
    : "";
  const currentResult = currentCacheKey ? tabCache[currentCacheKey] : undefined;

  const renderSourceChips = (sources: StudySourceCitation[]) => (
    <div className="mt-2 flex flex-wrap gap-1.5 print:hidden">
      {sources.map((s, idx) => (
        <button
          key={idx}
          type="button"
          onClick={() => openCitation(s)}
          className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold transition ${
            s.verified === false
              ? "border-goldAccent/60 bg-goldAccent/15 text-ink"
              : "border-indigoBrand/30 bg-indigoBrand/10 text-indigoBrand hover:bg-indigoBrand hover:text-white"
          }`}
        >
          <FileText className="h-3 w-3" />
          {s.ref}
        </button>
      ))}
    </div>
  );

  return (
    <div className="min-h-screen flex flex-col bg-lavender">
      <div className="print:hidden">
        <Navbar quota={quota} />
      </div>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 space-y-6">
        {/* Header & Mode Switch */}
        <div className="flex flex-wrap items-start justify-between gap-4 print:hidden">
          <div>
            <h1 className="text-2xl sm:text-3xl font-bold text-ink flex items-center gap-2.5">
              <BookOpen className="h-7 w-7 text-indigoBrand" />
              Study Corner
            </h1>
            <p className="mt-1 text-sm text-slateBlue max-w-[60ch]">
              Upload notes, slides, or a syllabus to get grounded summaries, key terms, and
              revision questions — every point links back to its exact source page.
            </p>
          </div>

          <div className="inline-flex rounded-full border border-borderSoft bg-surface p-1 shadow-sm">
            <button
              type="button"
              onClick={() => handleModeSwitch("study")}
              className={`inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold transition ${
                mode === "study" ? "bg-royal-gradient text-white shadow-sm" : "text-slateBlue"
              }`}
            >
              <GraduationCap className="h-4 w-4" /> Study mode
            </button>
            <button
              type="button"
              onClick={() => handleModeSwitch("work")}
              className={`inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold transition ${
                mode === "work" ? "bg-royal-gradient text-white shadow-sm" : "text-slateBlue"
              }`}
            >
              <Briefcase className="h-4 w-4" /> Work mode
            </button>
          </div>
        </div>

        {/* Upload Card */}
        <section className="rounded-[24px] border border-borderSoft bg-surface p-6 shadow-soft space-y-4 print:hidden">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-ink">Upload a document</h2>
              <p className="text-xs text-slateBlue">
                Supports text-based PDF, PowerPoint (.pptx), Word (.docx), TXT, and Markdown (.md)
                up to 15 MB. Scanned PDFs are not supported.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setShowPaste((v) => !v)}
              className="rounded-full border border-borderSoft px-3.5 py-1.5 text-xs font-semibold text-indigoBrand hover:bg-surfaceMuted transition"
            >
              {showPaste ? "Upload a file instead" : "Or paste text directly"}
            </button>
          </div>

          {!showPaste ? (
            <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-borderSoft bg-surfaceMuted/50 p-6 text-center hover:border-indigoBrand transition">
              <input
                type="file"
                accept=".pdf,.pptx,.docx,.txt,.md"
                className="hidden"
                disabled={uploading}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) handleUploadFile(f);
                }}
              />
              <UploadCloud className="h-8 w-8 text-indigoBrand" />
              <span className="mt-2 text-sm font-semibold text-ink">
                {uploading ? "Extracting text and page references..." : "Choose a PDF, PPTX, DOCX, TXT, or MD file"}
              </span>
              <span className="mt-1 text-xs text-textMuted">
                Temporary guest documents auto-expire in 24 hours
              </span>
            </label>
          ) : (
            <form onSubmit={handlePasteSubmit} className="space-y-3">
              <input
                type="text"
                value={pasteTitle}
                onChange={(e) => setPasteTitle(e.target.value)}
                placeholder="Document title (optional)"
                className="w-full rounded-full border border-borderSoft bg-surfaceMuted px-4 py-2 text-sm text-ink focus:border-indigoBrand focus:bg-surface focus:outline-none"
              />
              <textarea
                rows={4}
                value={pastedText}
                onChange={(e) => setPastedText(e.target.value)}
                placeholder="Paste your lecture notes, syllabus, or meeting transcript here..."
                className="w-full rounded-2xl border border-borderSoft bg-surfaceMuted p-4 text-sm text-ink focus:border-indigoBrand focus:bg-surface focus:outline-none"
              />
              <button
                type="submit"
                disabled={uploading || !pastedText.trim()}
                className="rounded-full bg-royal-gradient px-5 py-2.5 text-sm font-semibold text-white shadow-sm disabled:opacity-50"
              >
                {uploading ? "Processing..." : "Load pasted text"}
              </button>
            </form>
          )}
        </section>

        {error && (
          <div
            role="alert"
            className="rounded-2xl border border-goldAccent/60 bg-goldAccent/10 px-4 py-3 text-sm text-ink print:hidden"
          >
            <p className="font-bold">AI unavailable</p>
            <p className="mt-0.5 text-xs text-slateBlue">{error}</p>
          </div>
        )}

        {activeDoc && (
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Main Result Area */}
            <div className="lg:col-span-8 space-y-4">
              {/* Document Header + Focus + Actions */}
              <div className="rounded-[24px] border border-borderSoft bg-surface p-5 shadow-soft space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-bold text-ink">{activeDoc.filename}</h2>
                    <p className="text-xs text-textMuted">
                      {activeDoc.page_count} section{activeDoc.page_count === 1 ? "" : "s"} extracted
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 print:hidden">
                    <a
                      href={api.studyExportUrl(activeDoc.id, mode)}
                      className="inline-flex items-center gap-1 rounded-full border border-borderSoft px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surfaceMuted"
                    >
                      <Download className="h-3.5 w-3.5" /> Markdown
                    </a>
                    <button
                      type="button"
                      onClick={() => window.print()}
                      className="inline-flex items-center gap-1 rounded-full border border-borderSoft px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surfaceMuted"
                    >
                      <Printer className="h-3.5 w-3.5" /> Print / PDF
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDeleteDoc(activeDoc.id)}
                      title="Delete document"
                      className="rounded-full p-2 text-textMuted hover:bg-rose-50 hover:text-rose-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>

                {activeDoc.truncated && activeDoc.truncation_note && (
                  <div className="rounded-2xl border border-goldAccent/50 bg-goldAccent/10 px-4 py-2.5 text-xs text-ink flex items-start gap-2">
                    <AlertTriangle className="h-4 w-4 text-goldAccent shrink-0 mt-0.5" />
                    <span>{activeDoc.truncation_note}</span>
                  </div>
                )}

                {/* Focus filter + Tabs */}
                <div className="flex flex-wrap items-center gap-2 print:hidden">
                  <input
                    type="text"
                    value={focusOn}
                    onChange={(e) => setFocusOn(e.target.value)}
                    placeholder="Focus on (optional, e.g., Chapter 3 or unit 2)"
                    className="flex-1 min-w-[200px] rounded-full border border-borderSoft bg-surfaceMuted px-4 py-2 text-xs text-ink focus:border-indigoBrand focus:bg-surface focus:outline-none"
                  />
                  <button
                    type="button"
                    disabled={generating}
                    onClick={() => loadTab(activeTab, true)}
                    className="inline-flex items-center gap-1.5 rounded-full bg-royal-gradient px-4 py-2 text-xs font-semibold text-white shadow-sm hover:opacity-95 disabled:opacity-50"
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${generating ? "animate-spin" : ""}`} />
                    {currentResult ? "Regenerate this tab" : "Generate"}
                  </button>
                </div>

                <div className="flex flex-wrap gap-1.5 border-b border-borderSoft pb-3 print:hidden">
                  {currentTabs.map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => loadTab(t.id, false)}
                      className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                        activeTab === t.id
                          ? "bg-royal-gradient text-white shadow-sm"
                          : "bg-surfaceMuted text-slateBlue hover:text-ink"
                      }`}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>

                {/* Tab Content */}
                {generating && (
                  <div className="space-y-3 py-4">
                    <p className="text-xs font-semibold text-indigoBrand">{progressMsg}</p>
                    <div className="h-4 w-3/4 rounded-full skeleton-shimmer" />
                    <div className="h-24 w-full rounded-2xl skeleton-shimmer" />
                  </div>
                )}

                {!generating && !currentResult && (
                  <div className="rounded-2xl border border-dashed border-borderSoft bg-surfaceMuted/50 p-8 text-center space-y-3">
                    <p className="text-sm font-medium text-ink">
                      Ready to generate{" "}
                      <span className="font-bold">
                        {currentTabs.find((t) => t.id === activeTab)?.label}
                      </span>
                    </p>
                    <p className="text-xs text-slateBlue">
                      Tabs are generated on demand to save your free-tier AI quota.
                    </p>
                    <button
                      type="button"
                      onClick={() => loadTab(activeTab, false)}
                      className="rounded-full bg-royal-gradient px-5 py-2 text-xs font-semibold text-white shadow-sm"
                    >
                      Generate now
                    </button>
                  </div>
                )}

                {!generating && currentResult && (
                  <div className="space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="inline-flex items-center gap-1 rounded-full bg-success/15 px-2.5 py-1 font-semibold text-success">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        {currentResult.verified_citations} verified citation
                        {currentResult.verified_citations === 1 ? "" : "s"}
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          handleCopyText(
                            "tab",
                            JSON.stringify(currentResult.data, null, 2)
                          )
                        }
                        className="inline-flex items-center gap-1 rounded-full border border-borderSoft px-3 py-1 text-xs font-medium text-ink hover:bg-surfaceMuted print:hidden"
                      >
                        {copiedKey === "tab" ? <Check className="h-3.5 w-3.5 text-success" /> : <Copy className="h-3.5 w-3.5" />}
                        {copiedKey === "tab" ? "Copied" : "Copy"}
                      </button>
                    </div>

                    {currentResult.data.overview && (
                      <div className="rounded-2xl bg-surfaceMuted p-4 text-sm leading-relaxed text-ink">
                        {currentResult.data.overview}
                      </div>
                    )}

                    {currentResult.data.sections?.map((sec, idx) => (
                      <div key={idx} className="rounded-2xl border border-borderSoft p-4 space-y-1.5">
                        <h3 className="text-sm font-bold text-ink">{sec.title}</h3>
                        <p className="text-sm text-slateBlue leading-relaxed">{sec.summary}</p>
                        {renderSourceChips(sec.sources)}
                      </div>
                    ))}

                    {currentResult.data.items?.map((item, idx) => (
                      <div key={idx} className="rounded-2xl border border-borderSoft p-4 space-y-1.5">
                        {item.marks && (
                          <span className="inline-block rounded-full bg-goldAccent/20 px-2.5 py-0.5 text-[11px] font-bold text-ink">
                            {item.marks}
                          </span>
                        )}
                        {item.question && (
                          <>
                            <p className="text-sm font-bold text-ink">{item.question}</p>
                            <p className="text-sm text-slateBlue leading-relaxed">
                              <span className="font-semibold text-ink">Model answer: </span>
                              {item.model_answer}
                            </p>
                          </>
                        )}
                        {item.term && (
                          <>
                            <p className="text-sm font-bold text-ink">{item.term}</p>
                            <p className="text-sm text-slateBlue">{item.definition}</p>
                          </>
                        )}
                        {item.action && (
                          <>
                            <p className="text-sm font-bold text-ink">{item.action}</p>
                            <p className="text-xs text-textMuted">
                              Owner: <span className="text-ink font-medium">{item.owner}</span> ·
                              Deadline: <span className="text-ink font-medium">{item.deadline}</span>
                            </p>
                          </>
                        )}
                        {item.point && (
                          <p className="text-sm text-ink leading-relaxed">{item.point}</p>
                        )}
                        {renderSourceChips(item.sources)}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Per-document Glossary */}
              {glossary.length > 0 && (
                <div className="rounded-[24px] border border-borderSoft bg-surface p-5 shadow-soft space-y-3">
                  <h3 className="text-base font-bold text-ink">Document Key Terms Glossary</h3>
                  <p className="text-xs text-slateBlue">
                    Edit any extracted term to refine your study notes.
                  </p>
                  <div className="space-y-2">
                    {glossary.map((g) => (
                      <div key={g.id} className="rounded-2xl border border-borderSoft p-3 text-xs">
                        <div className="flex items-start justify-between gap-2">
                          <span className="font-bold text-ink">{g.term}</span>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingTerm(g.term);
                              setEditDef(g.definition);
                            }}
                            className="text-textMuted hover:text-indigoBrand print:hidden"
                            title="Edit term"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </button>
                        </div>
                        {editingTerm === g.term ? (
                          <div className="mt-2 flex gap-2">
                            <input
                              type="text"
                              value={editDef}
                              onChange={(e) => setEditDef(e.target.value)}
                              className="flex-1 rounded-full border border-borderSoft px-3 py-1 text-xs"
                            />
                            <button
                              type="button"
                              onClick={() => handleSaveTerm(g.term, g.source_pages)}
                              className="rounded-full bg-royal-gradient px-3 py-1 text-xs font-semibold text-white"
                            >
                              Save
                            </button>
                          </div>
                        ) : (
                          <p className="mt-1 text-slateBlue">{g.definition}</p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Side Panel: Source Passage Inspector */}
            <aside className="lg:col-span-4 space-y-4 print:hidden">
              <div className="rounded-[24px] border border-borderSoft bg-surface p-5 shadow-soft sticky top-20 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-ink">Source Passage</h3>
                  {inspectedCitation && (
                    <button
                      type="button"
                      onClick={() => setInspectedCitation(null)}
                      className="rounded-full p-1 text-textMuted hover:bg-surfaceMuted"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  )}
                </div>

                {inspectedCitation ? (
                  <div className="space-y-3 text-xs">
                    <div className="rounded-xl bg-indigoBrand/10 px-3 py-2 font-semibold text-indigoBrand">
                      {inspectedCitation.citation.ref}
                    </div>
                    <div className="rounded-xl border border-goldAccent/50 bg-goldAccent/10 p-3 text-ink italic">
                      &ldquo;{inspectedCitation.citation.snippet}&rdquo;
                    </div>
                    {inspectedCitation.chunk ? (
                      <div className="max-h-96 overflow-y-auto rounded-xl border border-borderSoft bg-surfaceMuted p-3 text-slateBlue leading-relaxed whitespace-pre-wrap">
                        {inspectedCitation.chunk.text}
                      </div>
                    ) : (
                      <p className="text-textMuted">
                        Full passage text for this reference is not available.
                      </p>
                    )}
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    <p className="text-xs text-textMuted leading-relaxed">
                      Click any source chip or choose an extracted section below to read the exact
                      passage from your document:
                    </p>
                    <div className="max-h-72 overflow-y-auto space-y-1.5">
                      {activeDoc.chunks.map((ch) => (
                        <button
                          key={ch.ref}
                          type="button"
                          onClick={() =>
                            setInspectedCitation({
                              citation: { ref: ch.ref, snippet: ch.text.slice(0, 140) },
                              chunk: ch,
                            })
                          }
                          className="w-full rounded-xl border border-borderSoft bg-surfaceMuted px-3 py-2 text-left text-xs hover:border-indigoBrand transition"
                        >
                          <div className="font-semibold text-ink">{ch.ref}</div>
                          <div className="truncate text-textMuted">{ch.text}</div>
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </aside>
          </div>
        )}
      </main>
    </div>
  );
}
