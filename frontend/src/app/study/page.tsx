"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import {
  AlertTriangle,
  BookOpen,
  Briefcase,
  Check,
  CheckCircle2,
  ClipboardPaste,
  Copy,
  Database,
  Download,
  FileText,
  Filter,
  GraduationCap,
  HelpCircle,
  Home,
  Image as ImageIcon,
  ListChecks,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Pencil,
  Plus,
  Printer,
  RefreshCw,
  Send,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { AIStatusIndicator } from "@/components/AIStatusIndicator";
import { useAIStatus } from "@/hooks/useAIStatus";
import { RichAnswer } from "@/components/RichAnswer";
import { api } from "@/lib/api";
import { formatTabResultToMarkdown } from "@/lib/studyFormat";
import type {
  QuotaInfo,
  StudyChatMessage,
  StudyChunk,
  StudyDocumentSummary,
  StudyGlossaryEntry,
  StudySourceCitation,
  StudyTabResult,
} from "@/lib/types";

const STUDY_TOOLS = [
  { id: "summary", label: "Summary", icon: BookOpen },
  { id: "important_points", label: "Slide-by-Slide Key Points", icon: ListChecks },
  { id: "key_terms", label: "Key Terms", icon: Sparkles },
  { id: "revision_questions", label: "Revision Questions (2/5/10-mark)", icon: HelpCircle },
] as const;

const WORK_TOOLS = [
  { id: "executive_summary", label: "Executive Summary", icon: BookOpen },
  { id: "key_decisions", label: "Key Decisions", icon: ListChecks },
  { id: "action_items", label: "Action Items", icon: CheckCircle2 },
  { id: "risks_questions", label: "Risks & Open Questions", icon: AlertTriangle },
] as const;

const EMPTY_QUICK_ACTIONS = [
  { label: "Summarize my slides", kind: "doc" as const, tab: "summary" },
  { label: "Make slide-by-slide notes", kind: "doc" as const, tab: "important_points" },
  { label: "Generate 2/5/10-mark exam questions", kind: "doc" as const, tab: "revision_questions" },
  { label: "Explain this diagram", kind: "image" as const, tab: null },
];

export default function StudyCornerPage() {
  const [docs, setDocs] = useState<StudyDocumentSummary[]>([]);
  const [activeDoc, setActiveDoc] = useState<StudyDocumentSummary | null>(null);
  const [latestDatasetId, setLatestDatasetId] = useState<string | null>(null);
  const [quota, setQuota] = useState<QuotaInfo | null>(null);
  const { aiStatus, refresh: refreshAIStatus } = useAIStatus(quota?.remaining);

  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);

  const [mode, setMode] = useState<"study" | "work">("study");
  const [activeTab, setActiveTab] = useState<string | null>(null);
  const [tabCache, setTabCache] = useState<Record<string, StudyTabResult>>({});
  const [chatMessages, setChatMessages] = useState<StudyChatMessage[]>([]);

  const [focusOn, setFocusOn] = useState("");
  const [showFocusInput, setShowFocusInput] = useState(false);
  const [composerText, setComposerText] = useState("");
  const [attachedImage, setAttachedImage] = useState<File | null>(null);
  const [attachedImageUrl, setAttachedImageUrl] = useState<string | null>(null);
  const [showAttachMenu, setShowAttachMenu] = useState(false);

  const [showPasteModal, setShowPasteModal] = useState(false);
  const [pastedText, setPastedText] = useState("");
  const [pasteTitle, setPasteTitle] = useState("");

  const [uploading, setUploading] = useState(false);
  const [generatingTab, setGeneratingTab] = useState(false);
  const [sendingChat, setSendingChat] = useState(false);
  const [queuedTabAfterUpload, setQueuedTabAfterUpload] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  // Right Source Passage / Glossary Drawer
  const [sourceDrawerOpen, setSourceDrawerOpen] = useState(false);
  const [drawerTab, setDrawerTab] = useState<"source" | "glossary">("source");
  const [inspectedCitation, setInspectedCitation] = useState<{
    citation: StudySourceCitation;
    chunk: StudyChunk | null;
  } | null>(null);
  const [glossary, setGlossary] = useState<StudyGlossaryEntry[]>([]);
  const [editingTerm, setEditingTerm] = useState<string | null>(null);
  const [editDef, setEditDef] = useState("");

  const chatRequestRef = useRef<AbortController | null>(null);
  const tabRequestRef = useRef(false);
  const docInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);
  const canvasEndRef = useRef<HTMLDivElement>(null);
  const attachMenuRef = useRef<HTMLDivElement>(null);

  const llmConfigured = aiStatus.state !== "unavailable";

  useEffect(() => {
    Promise.all([
      api.listStudyDocs().catch(() => [] as StudyDocumentSummary[]),
      api.quota().catch(() => null),
      api.listDatasets().catch(() => []),
    ]).then(([docList, q, dsList]) => {
      setDocs(docList);
      setQuota(q);
      if (dsList.length > 0) setLatestDatasetId(dsList[0].id);
    });
  }, []);

  useEffect(() => {
    if (!attachedImage) {
      setAttachedImageUrl(null);
      return;
    }
    const url = URL.createObjectURL(attachedImage);
    setAttachedImageUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [attachedImage]);

  useEffect(() => {
    const onDocClick = (ev: MouseEvent) => {
      if (attachMenuRef.current && !attachMenuRef.current.contains(ev.target as Node)) {
        setShowAttachMenu(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  useEffect(() => {
    canvasEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chatMessages, generatingTab, sendingChat, activeTab]);

  const loadDocContext = useCallback(async (doc: StudyDocumentSummary) => {
    chatRequestRef.current?.abort();
    chatRequestRef.current = null;
    setSendingChat(false);
    setActiveDoc(doc);
    setActiveTab(null);
    setInspectedCitation(null);
    setError(null);
    setMobileSidebarOpen(false);
    try {
      const [hist, gl] = await Promise.all([
        api.listStudyChat(doc.id).catch(() => [] as StudyChatMessage[]),
        api.listStudyGlossary(doc.id).catch(() => [] as StudyGlossaryEntry[]),
      ]);
      setChatMessages(hist);
      setGlossary(gl);
    } catch {
      setChatMessages([]);
      setGlossary([]);
    }
  }, []);

  const currentTools = mode === "study" ? STUDY_TOOLS : WORK_TOOLS;

  const handleModeSwitch = (nextMode: "study" | "work") => {
    setMode(nextMode);
    setActiveTab(null);
  };

  const handleNewSession = () => {
    chatRequestRef.current?.abort();
    chatRequestRef.current = null;
    setSendingChat(false);
    setActiveDoc(null);
    setActiveTab(null);
    setChatMessages([]);
    setGlossary([]);
    setInspectedCitation(null);
    setSourceDrawerOpen(false);
    setFocusOn("");
    setShowFocusInput(false);
    setComposerText("");
    setAttachedImage(null);
    setError(null);
    setMobileSidebarOpen(false);
  };

  const runStudyTool = useCallback(
    async (doc: StudyDocumentSummary, tabId: string, regenerate = false) => {
      setActiveTab(tabId);
      setMobileSidebarOpen(false);
      const cacheKey = `${doc.id}:${mode}:${tabId}:${focusOn.trim().toLowerCase()}`;
      if (tabRequestRef.current || (!regenerate && tabCache[cacheKey] && !tabCache[cacheKey].basic_mode)) return;
      tabRequestRef.current = true;

      setError(null);
      setGeneratingTab(true);
      try {
        const res = await api.generateStudyTab(doc.id, mode, tabId, focusOn, regenerate);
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
          api.listStudyGlossary(doc.id).then(setGlossary).catch(() => {});
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not generate this study view.");
      } finally {
        tabRequestRef.current = false;
        setGeneratingTab(false);
        void refreshAIStatus();
      }
    },
    [focusOn, mode, tabCache, refreshAIStatus]
  );

  const handleUploadFile = async (file: File) => {
    setError(null);
    setShowAttachMenu(false);
    const lower = file.name.toLowerCase();
    if (lower.endsWith(".png") || lower.endsWith(".jpg") || lower.endsWith(".jpeg") || lower.endsWith(".webp")) {
      setAttachedImage(file);
      return;
    }
    setUploading(true);
    try {
      const doc = await api.uploadStudyDoc(file);
      setDocs((prev) => [doc, ...prev.filter((d) => d.id !== doc.id)]);
      chatRequestRef.current?.abort();
    chatRequestRef.current = null;
    setSendingChat(false);
    setActiveDoc(doc);
      setChatMessages([]);
      setGlossary([]);
      setInspectedCitation(null);
      setActiveTab(null);
      if (queuedTabAfterUpload) {
        const nextTab = queuedTabAfterUpload;
        setQueuedTabAfterUpload(null);
        await runStudyTool(doc, nextTab, false);
      }
    } catch (err) {
      setQueuedTabAfterUpload(null);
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
      chatRequestRef.current?.abort();
    chatRequestRef.current = null;
    setSendingChat(false);
    setActiveDoc(doc);
      setChatMessages([]);
      setGlossary([]);
      setInspectedCitation(null);
      setActiveTab(null);
      setPastedText("");
      setPasteTitle("");
      setShowPasteModal(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not process pasted text.");
    } finally {
      setUploading(false);
    }
  };

  const handleSendChat = async (
    overrideMessage?: string,
    opts?: { regenerate?: boolean; replaceAssistantIndex?: number; historyEnd?: number }
  ) => {
    const text = (overrideMessage !== undefined ? overrideMessage : composerText).trim();
    if ((!text && !attachedImage) || chatRequestRef.current) return;
    const controller = new AbortController();
    chatRequestRef.current = controller;

    const isRegen = Boolean(opts?.regenerate);
    const imageToSend = isRegen ? null : attachedImage;
    const displayMsg = text || `Explain attached image (${imageToSend?.name || "image"})`;

    setError(null);
    if (!isRegen) {
      setComposerText("");
      setAttachedImage(null);
    }
    setSendingChat(true);

    const historySlice =
      isRegen && opts?.replaceAssistantIndex !== undefined
        ? chatMessages.slice(0, Math.max(0, opts.replaceAssistantIndex - 1))
        : opts?.historyEnd !== undefined ? chatMessages.slice(0, opts.historyEnd) : chatMessages;
    const prevHistory = historySlice.slice(-8).map((m) => ({ role: m.role, content: m.content }));

    if (!isRegen) {
      const tempUserId = `tmp-u-${Date.now()}`;
      const optimisticUser: StudyChatMessage = {
        id: tempUserId,
        role: "user",
        content: displayMsg,
        citations: [],
        has_image: Boolean(imageToSend),
        image_name: imageToSend?.name ?? null,
        created_at: new Date().toISOString(),
      };
      setChatMessages((prev) => [...prev, optimisticUser]);
    }

    try {
      const res = activeDoc
        ? await api.chatStudyDoc(activeDoc.id, {
            message: text,
            focusOn,
            history: prevHistory,
            image: imageToSend,
            regenerate: isRegen,
            signal: controller.signal,
          })
        : await api.chatStudyStandalone({
            message: text,
            focusOn,
            history: prevHistory,
            image: imageToSend,
            regenerate: isRegen,
            signal: controller.signal,
          });

      if (controller.signal.aborted) return;
      const assistantMsg: StudyChatMessage = {
        id: res.id || `tmp-a-${Date.now()}`,
        role: "assistant",
        content: res.answer,
        citations: res.citations || [],
        basic_mode: res.basic_mode,
        image_requires_gemini: res.image_requires_gemini,
        created_at: new Date().toISOString(),
      };

      if (isRegen && opts?.replaceAssistantIndex !== undefined) {
        const targetIdx = opts.replaceAssistantIndex;
        setChatMessages((prev) => prev.map((m, i) => (i === targetIdx ? assistantMsg : m)));
      } else {
        setChatMessages((prev) => [...prev, assistantMsg]);
      }

      if (res.remaining_quota !== undefined && res.daily_quota_cap !== undefined) {
        setQuota((q) => ({
          used_today: (res.daily_quota_cap ?? 0) - (res.remaining_quota ?? 0),
          cap: res.daily_quota_cap ?? 100,
          remaining: res.remaining_quota ?? 0,
          reset_date: q?.reset_date ?? "",
        }));
      }
    } catch (err) {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "Could not send message.");
    } finally {
      if (chatRequestRef.current === controller) {
        chatRequestRef.current = null;
        setSendingChat(false);
      }
      void refreshAIStatus();
    }
  };

  const handleRegenerateLastChat = async (index: number) => {
    for (let i = index - 1; i >= 0; i--) {
      if (chatMessages[i].role === "user") {
        await handleSendChat(chatMessages[i].content, {
          regenerate: true,
          replaceAssistantIndex: index,
        });
        break;
      }
    }
  };

  const isValidCitationRef = useCallback(
    (refText: string) => {
      if (!activeDoc) return false;
      const refLow = refText.trim().toLowerCase();
      return activeDoc.chunks.some(
        (c) =>
          c.ref.trim().toLowerCase() === refLow
      );
    },
    [activeDoc]
  );

  const openCitationByRef = useCallback(
    (refText: string, snippet?: string) => {
      if (!activeDoc) return;
      const refLow = refText.trim().toLowerCase();
      const matched =
        activeDoc.chunks.find((c) => c.ref.trim().toLowerCase() === refLow) ||
        null;
      setInspectedCitation({
        citation: {
          ref: matched?.ref || refText,
          snippet: snippet || matched?.text.slice(0, 160) || "",
        },
        chunk: matched,
      });
      setDrawerTab("source");
      setSourceDrawerOpen(true);
    },
    [activeDoc]
  );

  const handleCopyMarkdown = async (key: string, markdown: string) => {
    try {
      await navigator.clipboard.writeText(markdown);
      setCopiedId(key);
      setTimeout(() => setCopiedId(null), 1600);
    } catch {
      // ignore
    }
  };

  const handleDownloadChatMarkdown = (filenamePrefix: string, markdown: string) => {
    const blob = new Blob([markdown], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${filenamePrefix}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDeleteDoc = async (docId: string, e?: React.MouseEvent) => {
    e?.stopPropagation();
    await api.deleteStudyDoc(docId);
    const remaining = docs.filter((d) => d.id !== docId);
    setDocs(remaining);
    if (activeDoc?.id === docId) {
      if (remaining[0]) {
        await loadDocContext(remaining[0]);
      } else {
        handleNewSession();
      }
    }
  };

  const handleSaveTerm = async (term: string, sources: string[]) => {
    if (!activeDoc || !editDef.trim()) return;
    await api.upsertStudyGlossary(activeDoc.id, term, editDef.trim(), sources);
    setEditingTerm(null);
    const updated = await api.listStudyGlossary(activeDoc.id);
    setGlossary(updated);
  };

  const currentTabCacheKey =
    activeDoc && activeTab
      ? `${activeDoc.id}:${mode}:${activeTab}:${focusOn.trim().toLowerCase()}`
      : "";
  const currentTabResult = currentTabCacheKey ? tabCache[currentTabCacheKey] : undefined;
  const currentTabMarkdown = useMemo(
    () => (currentTabResult ? formatTabResultToMarkdown(currentTabResult) : ""),
    [currentTabResult]
  );

  const isEmptyState = !activeDoc && chatMessages.length === 0 && !currentTabResult;

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-surface border-r border-borderSoft">
      <div className="flex-1 overflow-y-auto p-3.5 space-y-5">
        {/* Top New Session + Collapse */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleNewSession}
            className="flex flex-1 items-center gap-2 rounded-xl border border-borderSoft bg-surfaceMuted/70 px-3.5 py-2.5 text-xs font-semibold text-ink hover:border-indigoBrand hover:bg-indigoBrand/5 transition"
          >
            <Plus className="h-4 w-4 text-indigoBrand" />
            New study session
          </button>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            title="Collapse sidebar"
            className="hidden lg:inline-flex rounded-xl p-2 text-textMuted hover:bg-surfaceMuted hover:text-ink transition"
          >
            <PanelLeftClose className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setMobileSidebarOpen(false)}
            className="lg:hidden rounded-xl p-2 text-textMuted hover:bg-surfaceMuted"
            aria-label="Close sidebar"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Navigation / Switchers */}
        <div className="space-y-1">
          <p className="px-2 text-[11px] font-semibold uppercase tracking-wider text-textMuted">
            Switch Workspace
          </p>
          <Link
            href={latestDatasetId ? `/workspace/${latestDatasetId}` : "/#get-started"}
            className="flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-xs font-medium text-slateBlue hover:bg-surfaceMuted hover:text-ink transition"
          >
            <Database className="h-4 w-4 text-indigoBrand shrink-0" />
            <span className="truncate">Data &amp; Business Assistant</span>
          </Link>
          <Link
            href="/"
            className="flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-xs font-medium text-slateBlue hover:bg-surfaceMuted hover:text-ink transition"
          >
            <Home className="h-4 w-4 text-textMuted shrink-0" />
            <span>Home</span>
          </Link>
        </div>

        {/* Study Tools */}
        <div className="space-y-1.5">
          <div className="flex items-center justify-between px-2">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-textMuted">
              {mode === "study" ? "Study Tools" : "Work Tools"}
            </p>
            <div className="inline-flex rounded-lg bg-surfaceMuted p-0.5 text-[10px] font-semibold">
              <button
                type="button"
                onClick={() => handleModeSwitch("study")}
                className={`rounded-md px-1.5 py-0.5 transition ${
                  mode === "study" ? "bg-surface text-ink shadow-sm" : "text-textMuted"
                }`}
              >
                Study
              </button>
              <button
                type="button"
                onClick={() => handleModeSwitch("work")}
                className={`rounded-md px-1.5 py-0.5 transition ${
                  mode === "work" ? "bg-surface text-ink shadow-sm" : "text-textMuted"
                }`}
              >
                Work
              </button>
            </div>
          </div>

          <div className="space-y-1">
            {currentTools.map((tool) => {
              const Icon = tool.icon;
              const isSelected = activeTab === tool.id;
              return (
                <button
                  key={tool.id}
                  type="button"
                  disabled={generatingTab}
                  onClick={() => {
                    if (activeDoc) {
                      runStudyTool(activeDoc, tool.id, false);
                    } else {
                      setQueuedTabAfterUpload(tool.id);
                      docInputRef.current?.click();
                    }
                  }}
                  className={`flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-left text-xs font-medium transition ${
                    isSelected
                      ? "bg-indigoBrand/10 text-indigoBrand font-semibold"
                      : "text-slateBlue hover:bg-surfaceMuted hover:text-ink"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate">{tool.label}</span>
                </button>
              );
            })}
            {mode === "study" && (
              <Link href={activeDoc ? `/study/practice?document=${encodeURIComponent(activeDoc.id)}` : "/study/practice"}
                className="flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-left text-xs font-medium text-slateBlue transition hover:bg-surfaceMuted hover:text-ink">
                <GraduationCap className="h-3.5 w-3.5 shrink-0" />
                <span>Practice Centre</span>
              </Link>
            )}
          </div>
        </div>

        {/* Recent Study Sessions */}
        <div className="space-y-1.5">
          <p className="px-2 text-[11px] font-semibold uppercase tracking-wider text-textMuted">
            Recent Files ({docs.length})
          </p>
          {docs.length === 0 ? (
            <p className="px-2.5 py-2 text-xs text-textMuted">
              No uploaded files yet.
            </p>
          ) : (
            <div className="space-y-1">
              {docs.map((d) => {
                const isCurrent = activeDoc?.id === d.id;
                return (
                  <div
                    key={d.id}
                    onClick={() => loadDocContext(d)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        loadDocContext(d);
                      }
                    }}
                    className={`group flex items-center justify-between gap-2 rounded-xl px-2.5 py-2 text-xs cursor-pointer transition ${
                      isCurrent
                        ? "bg-surfaceMuted font-semibold text-ink border border-borderSoft"
                        : "text-slateBlue hover:bg-surfaceMuted/70 hover:text-ink"
                    }`}
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <FileText className="h-3.5 w-3.5 shrink-0 text-indigoBrand" />
                      <div className="min-w-0">
                        <div className="truncate">{d.filename}</div>
                        <div className="text-[10px] text-textMuted">
                          {d.page_count} section{d.page_count === 1 ? "" : "s"}
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => handleDeleteDoc(d.id, e)}
                      title="Delete document"
                      className="opacity-0 group-hover:opacity-100 rounded-md p-1 text-textMuted hover:text-rose-600 transition"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Subtle Bottom Engine Status */}
      <div className="border-t border-borderSoft px-4 py-3 text-[11px] text-textMuted space-y-1">
        <div className="flex items-center gap-2 min-w-0">
          <span aria-hidden="true" className={`h-2 w-2 rounded-full shrink-0 ${aiStatus.state === "available" ? "bg-success" : aiStatus.state === "unavailable" ? "bg-rose-500" : "bg-textMuted"}`} />
          <span className="truncate font-medium text-ink" title={aiStatus.detail}>
            {aiStatus.label}
          </span>
        </div>
        {quota && (
          <div className="text-[10px] text-textMuted pl-4 tabular-nums">
            {quota.remaining}/{quota.cap} AI calls left today
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex h-screen overflow-hidden bg-surface text-ink">
      {/* Hidden file inputs */}
      <input
        ref={docInputRef}
        type="file"
        accept=".pdf,.pptx,.docx,.txt,.md"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (f) handleUploadFile(f);
        }}
      />
      <input
        ref={imageInputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (f) {
            setAttachedImage(f);
            setShowAttachMenu(false);
          }
        }}
      />

      {/* Desktop Collapsible Left Sidebar */}
      {sidebarOpen && (
        <aside className="hidden lg:block w-72 shrink-0 h-full print:hidden">
          {sidebarContent}
        </aside>
      )}

      {/* Mobile Slide-Over Sidebar Drawer */}
      {mobileSidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden print:hidden">
          <div
            className="fixed inset-0 bg-black/30 backdrop-blur-sm"
            onClick={() => setMobileSidebarOpen(false)}
          />
          <aside className="relative z-10 w-72 max-w-[85vw] h-full shadow-xl">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Workspace Column */}
      <div className="flex flex-1 flex-col min-w-0 h-full bg-surface">
        {/* Clean Minimal Top Bar */}
        <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-borderSoft/70 px-4 sm:px-6 print:hidden">
          <div className="flex items-center gap-2.5 min-w-0">
            {!sidebarOpen && (
              <button
                type="button"
                onClick={() => setSidebarOpen(true)}
                title="Open sidebar"
                className="hidden lg:inline-flex rounded-xl p-2 text-textMuted hover:bg-surfaceMuted hover:text-ink transition"
              >
                <PanelLeftOpen className="h-4 w-4" />
              </button>
            )}
            <button
              type="button"
              onClick={() => setMobileSidebarOpen(true)}
              className="lg:hidden rounded-xl p-2 text-textMuted hover:bg-surfaceMuted hover:text-ink"
              aria-label="Open study menu"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="flex items-center gap-2 min-w-0">
              <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-royal-gradient text-white shrink-0">
                <BookOpen className="h-3.5 w-3.5 text-goldAccent" />
              </div>
              <span className="min-w-0 font-bold text-sm text-ink truncate" title={activeDoc?.filename || "Study Corner"}>
                {activeDoc ? activeDoc.filename : "Study Corner"}
              </span>
              {activeDoc && (
                <span className="hidden sm:inline-flex rounded-full bg-surfaceMuted px-2.5 py-0.5 text-[11px] font-medium text-textMuted shrink-0">
                  {activeDoc.page_count} section{activeDoc.page_count === 1 ? "" : "s"}
                </span>
              )}
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <AIStatusIndicator status={aiStatus} />
            <div className="hidden sm:inline-flex rounded-full border border-borderSoft bg-surfaceMuted/60 p-0.5 text-xs font-semibold">
              <button
                type="button"
                onClick={() => handleModeSwitch("study")}
                className={`inline-flex items-center gap-1 rounded-full px-3 py-1 transition ${
                  mode === "study" ? "bg-surface text-ink shadow-sm" : "text-slateBlue"
                }`}
              >
                <GraduationCap className="h-3.5 w-3.5" /> Study
              </button>
              <button
                type="button"
                onClick={() => handleModeSwitch("work")}
                className={`inline-flex items-center gap-1 rounded-full px-3 py-1 transition ${
                  mode === "work" ? "bg-surface text-ink shadow-sm" : "text-slateBlue"
                }`}
              >
                <Briefcase className="h-3.5 w-3.5" /> Work
              </button>
            </div>

            {activeDoc && (
              <button
                type="button"
                onClick={() => {
                  setDrawerTab("source");
                  setSourceDrawerOpen((v) => !v);
                }}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
                  sourceDrawerOpen
                    ? "border-indigoBrand bg-indigoBrand/10 text-indigoBrand"
                    : "border-borderSoft text-ink hover:bg-surfaceMuted"
                }`}
              >
                <FileText className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Sources</span>
              </button>
            )}
          </div>
        </header>

        {/* Availability describes new requests, not the origin of a saved answer. */}
        {aiStatus.state === "unavailable" && (
          <div role="status" className="border-b border-goldAccent/40 bg-goldAccent/10 px-4 py-2 text-center text-xs leading-relaxed text-ink print:hidden [overflow-wrap:anywhere]">
            <span className="font-semibold">AI currently unavailable.</span> New requests may use local excerpts. Previously generated answers remain available.
          </div>
        )}

        {/* Main Canvas + Optional Source Drawer */}
        <div className="flex flex-1 overflow-hidden">
          <div className="flex flex-1 flex-col min-w-0 overflow-hidden">
            {/* Scrollable Centered Reading Canvas */}
            <div className="flex-1 overflow-y-auto px-4 sm:px-8 py-6 sm:py-8">
              <div className="mx-auto w-full max-w-3xl space-y-8">
                {/* Active Document Truncation Notice */}
                {activeDoc?.truncated && activeDoc.truncation_note && (
                  <div className="flex items-start gap-2 rounded-2xl border border-goldAccent/50 bg-goldAccent/10 px-4 py-2.5 text-xs text-ink">
                    <AlertTriangle className="h-4 w-4 shrink-0 text-goldAccent mt-0.5" />
                    <span>{activeDoc.truncation_note}</span>
                  </div>
                )}

                {error && (
                  <div
                    role="alert"
                    className="flex items-start justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50/80 px-4 py-3 text-xs text-rose-900 print:hidden"
                  >
                    <div>
                      <p className="font-semibold">Could not complete request</p>
                      <p className="mt-0.5 opacity-90">{error}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setError(null)}
                      className="rounded-md p-1 hover:bg-rose-100"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                )}

                {/* Empty State (before upload & no chat) */}
                {isEmptyState && (
                  <div className="py-8 sm:py-14 space-y-8 text-center">
                    <div className="space-y-2.5">
                      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-royal-gradient text-white shadow-sm">
                        <Sparkles className="h-5 w-5 text-goldAccent" />
                      </div>
                      <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-ink">
                        What are we studying today?
                      </h1>
                      <p className="mx-auto max-w-lg text-sm text-slateBlue leading-relaxed">
                        Upload slides, notes, or a diagram to get structured summaries, concept
                        diagrams, 2/5/10-mark exam answers, and cited Q&amp;A.
                      </p>
                    </div>

                    {/* Quick Action Chips */}
                    <div className="flex flex-wrap justify-center gap-2">
                      {EMPTY_QUICK_ACTIONS.map((action) => (
                        <button
                          key={action.label}
                          type="button"
                          onClick={() => {
                            if (action.kind === "image") {
                              imageInputRef.current?.click();
                            } else if (action.tab) {
                              setQueuedTabAfterUpload(action.tab);
                              docInputRef.current?.click();
                            }
                          }}
                          className="rounded-full border border-borderSoft bg-surfaceMuted/60 px-4 py-2 text-xs font-semibold text-ink hover:border-indigoBrand hover:bg-indigoBrand/10 transition"
                        >
                          {action.label}
                        </button>
                      ))}
                    </div>

                    {/* Calm Drag-Free Upload Zone */}
                    <div className="mx-auto max-w-xl space-y-3">
                      <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border border-dashed border-borderSoft bg-surfaceMuted/40 px-6 py-7 text-center hover:border-indigoBrand hover:bg-surfaceMuted/70 transition">
                        <input
                          type="file"
                          accept=".pdf,.pptx,.docx,.txt,.md"
                          className="hidden"
                          disabled={uploading}
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            e.target.value = "";
                            if (f) handleUploadFile(f);
                          }}
                        />
                        <Upload className="h-6 w-6 text-indigoBrand" />
                        <span className="mt-2 text-sm font-semibold text-ink">
                          {uploading
                            ? "Extracting text and page references..."
                            : "Upload PDF, PPTX, DOCX, TXT, or Markdown"}
                        </span>
                        <span className="mt-1 text-xs text-textMuted">
                          Up to 15 MB · Guest files auto-expire in 24 hours
                        </span>
                      </label>

                      <button
                        type="button"
                        onClick={() => setShowPasteModal(true)}
                        className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigoBrand hover:underline"
                      >
                        <ClipboardPaste className="h-3.5 w-3.5" />
                        Or paste notes / syllabus directly
                      </button>
                    </div>
                  </div>
                )}

                {/* Uploaded Doc Welcome (when doc active, no tool selected yet & no chat yet) */}
                {activeDoc && !activeTab && !generatingTab && chatMessages.length === 0 && (
                  <div className="py-6 space-y-5">
                    <div className="space-y-1.5">
                      <h2 className="text-xl font-bold text-ink">{activeDoc.filename}</h2>
                      <p className="text-sm text-slateBlue">
                        {activeDoc.page_count} section{activeDoc.page_count === 1 ? "" : "s"} ready.
                        Pick a study tool below or ask anything in the composer.
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {currentTools.map((tool) => {
                        const Icon = tool.icon;
                        return (
                          <button
                            key={tool.id}
                            type="button"
                            onClick={() => runStudyTool(activeDoc, tool.id, false)}
                            className="inline-flex items-center gap-1.5 rounded-full border border-borderSoft bg-surfaceMuted/60 px-4 py-2 text-xs font-semibold text-ink hover:border-indigoBrand hover:bg-indigoBrand/10 transition"
                          >
                            <Icon className="h-3.5 w-3.5 text-indigoBrand" />
                            {tool.label}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* Active Study Tool Output (rendered directly on clean canvas) */}
                {generatingTab && (
                  <div className="space-y-3 py-2">
                    <div className="flex items-center gap-2 text-xs font-semibold text-indigoBrand">
                      <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                      Reading {activeDoc?.chunks[0]?.ref || "document"}
                      {activeDoc && activeDoc.chunks.length > 1
                        ? `–${activeDoc.chunks[activeDoc.chunks.length - 1].ref}`
                        : ""}
                      ...
                    </div>
                    <div className="h-4 w-3/4 rounded-full skeleton-shimmer" />
                    <div className="h-28 w-full rounded-2xl skeleton-shimmer" />
                  </div>
                )}

                {!generatingTab && activeTab && currentTabResult && activeDoc && (
                  <article className="space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 pb-1 border-b border-borderSoft/60">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold uppercase tracking-wider text-indigoBrand">
                          {currentTools.find((t) => t.id === activeTab)?.label || activeTab}
                        </span>
                        {currentTabResult.focus_on && (
                          <span className="rounded-full bg-surfaceMuted px-2.5 py-0.5 text-[11px] font-medium text-slateBlue">
                            Focus: {currentTabResult.focus_on}
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-2 text-xs">
                        {currentTabResult.verified_citations > 0 ? <span className="inline-flex items-center gap-1 rounded-full bg-success/15 px-2.5 py-0.5 font-semibold text-success">
                          <CheckCircle2 className="h-3 w-3" />
                          {currentTabResult.verified_citations} source quotes matched
                        </span> : <span className="text-slateBlue">No verified quotes</span>}
                        {currentTabResult.basic_mode && (
                          <span className="rounded-full bg-goldAccent/20 px-2.5 py-0.5 font-semibold text-ink">
                            Basic mode
                          </span>
                        )}
                      </div>
                    </div>

                    <RichAnswer
                      content={currentTabMarkdown}
                      onCitationClick={(ref) => openCitationByRef(ref)}
                      isValidCitation={isValidCitationRef}
                    />

                    {/* Slim Action Row */}
                    <div className="flex flex-wrap items-center gap-2 pt-2 text-xs text-textMuted print:hidden">
                      <button
                        type="button"
                        onClick={() => handleCopyMarkdown("tab", currentTabMarkdown)}
                        className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-medium hover:bg-surfaceMuted hover:text-ink transition"
                      >
                        {copiedId === "tab" ? (
                          <Check className="h-3.5 w-3.5 text-success" />
                        ) : (
                          <Copy className="h-3.5 w-3.5" />
                        )}
                        {copiedId === "tab" ? "Copied" : "Copy Markdown"}
                      </button>
                      <button
                        type="button"
                        disabled={generatingTab}
                        onClick={() => runStudyTool(activeDoc, activeTab, true)}
                        className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-medium hover:bg-surfaceMuted hover:text-ink transition"
                      >
                        <RefreshCw className="h-3.5 w-3.5" />
                        Regenerate
                      </button>
                      <a
                        href={api.studyExportUrl(activeDoc.id, mode)}
                        className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-medium hover:bg-surfaceMuted hover:text-ink transition"
                      >
                        <Download className="h-3.5 w-3.5" />
                        Export Markdown
                      </a>
                      <button
                        type="button"
                        onClick={() => window.print()}
                        className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-medium hover:bg-surfaceMuted hover:text-ink transition"
                      >
                        <Printer className="h-3.5 w-3.5" />
                        Print / PDF
                      </button>
                    </div>
                  </article>
                )}

                {/* Conversational Follow-up Thread */}
                {chatMessages.length > 0 && (
                  <div className="space-y-6 pt-2">
                    {chatMessages.map((msg, idx) =>
                      msg.role === "user" ? (
                        <div key={msg.id} className="flex justify-end">
                          <div className="max-w-[82%] rounded-2xl rounded-br-sm bg-surfaceMuted border border-borderSoft/80 px-4 py-2.5 text-sm text-ink shadow-sm space-y-1.5">
                            {msg.has_image && (
                              <div className="inline-flex items-center gap-1.5 rounded-lg bg-indigoBrand/10 px-2 py-0.5 text-[11px] font-semibold text-indigoBrand">
                                <ImageIcon className="h-3 w-3" />
                                {msg.image_name || "Attached image"}
                              </div>
                            )}
                            <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                          </div>
                        </div>
                      ) : (
                        <div key={msg.id} className="space-y-3">
                          {msg.basic_mode && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-goldAccent/20 px-2.5 py-0.5 text-[11px] font-semibold text-ink">
                              {msg.image_requires_gemini
                                ? "Gemini key required for images"
                                : "Basic mode · local excerpts"}
                            </span>
                          )}

                          <RichAnswer
                            content={msg.content}
                            onCitationClick={(ref) => openCitationByRef(ref)}
                            isValidCitation={isValidCitationRef}
                          />

                          {msg.citations && msg.citations.length > 0 && (
                            <div className="flex flex-wrap items-center gap-1.5 pt-1 print:hidden">
                              <span className="text-[11px] font-medium text-textMuted">Sources:</span>
                              {msg.citations.map((c, cIdx) => (
                                <button
                                  key={`${c.ref}-${cIdx}`}
                                  type="button"
                                  onClick={() => openCitationByRef(c.ref, c.snippet)}
                                  className="inline-flex items-center gap-1 rounded-full border border-indigoBrand/30 bg-indigoBrand/10 px-2.5 py-0.5 text-[11px] font-semibold text-indigoBrand hover:bg-indigoBrand hover:text-white transition"
                                >
                                  <FileText className="h-3 w-3" />
                                  {c.ref}{c.verified === false ? " · reference only" : ""}
                                </button>
                              ))}
                            </div>
                          )}

                          {/* Answer follow-ups use the selected turn's history. */}
                          {!msg.basic_mode && (
                            <div className="flex flex-wrap gap-2 print:hidden">
                              {["Make simpler", "Make shorter", "Explain in detail", "Give an example", "Convert to exam format", "Explain step by step"].map((action) => (
                                <button key={action} type="button" disabled={sendingChat}
                                  className="rounded-full border border-indigoBrand/25 px-3 py-1.5 text-xs font-medium text-indigoBrand hover:bg-indigoBrand/10 disabled:opacity-50"
                                  onClick={() => handleSendChat(action + " for the previous answer.", { historyEnd: idx + 1 })}>{action}</button>
                              ))}
                            </div>
                          )}
                          {/* Slim Action Row under AI Chat Answer */}
                          <div className="flex flex-wrap items-center gap-2 text-xs text-textMuted print:hidden">
                            <button
                              type="button"
                              onClick={() => handleCopyMarkdown(msg.id, msg.content)}
                              className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 font-medium hover:bg-surfaceMuted hover:text-ink transition"
                            >
                              {copiedId === msg.id ? (
                                <Check className="h-3.5 w-3.5 text-success" />
                              ) : (
                                <Copy className="h-3.5 w-3.5" />
                              )}
                              {copiedId === msg.id ? "Copied" : "Copy Markdown"}
                            </button>
                            <button
                              type="button"
                              disabled={sendingChat}
                              onClick={() => handleRegenerateLastChat(idx)}
                              className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 font-medium hover:bg-surfaceMuted hover:text-ink transition"
                            >
                              <RefreshCw className="h-3.5 w-3.5" />
                              Regenerate
                            </button>
                            {activeDoc ? (
                              <a
                                href={api.studyExportUrl(activeDoc.id, mode)}
                                className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 font-medium hover:bg-surfaceMuted hover:text-ink transition"
                              >
                                <Download className="h-3.5 w-3.5" />
                                Export Markdown
                              </a>
                            ) : (
                              <button
                                type="button"
                                onClick={() =>
                                  handleDownloadChatMarkdown("study-answer", msg.content)
                                }
                                className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 font-medium hover:bg-surfaceMuted hover:text-ink transition"
                              >
                                <Download className="h-3.5 w-3.5" />
                                Export Markdown
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => window.print()}
                              className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 font-medium hover:bg-surfaceMuted hover:text-ink transition"
                            >
                              <Printer className="h-3.5 w-3.5" />
                              Print / PDF
                            </button>
                          </div>
                        </div>
                      )
                    )}
                  </div>
                )}

                {sendingChat && (
                  <div className="space-y-2.5 py-2">
                    <div className="h-4 w-2/3 rounded-full skeleton-shimmer" />
                    <div className="h-20 w-full rounded-2xl skeleton-shimmer" />
                  </div>
                )}

                <div ref={canvasEndRef} />
              </div>
            </div>

            {/* Floating Rounded Composer Bar */}
            <div className="shrink-0 px-4 sm:px-8 pb-4 pt-2 bg-gradient-to-t from-surface via-surface to-transparent print:hidden">
              <div className="mx-auto w-full max-w-3xl space-y-2">
                {/* Image Thumbnail Preview + Honest Gemini Warning if Disconnected */}
                {attachedImage && (
                  <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-borderSoft bg-surfaceMuted/70 px-3.5 py-2.5">
                    {attachedImageUrl && (
                      <Image
                        src={attachedImageUrl}
                        alt={attachedImage.name}
                        width={48}
                        height={48}
                        unoptimized
                        className="h-12 w-12 rounded-xl object-cover border border-borderSoft shrink-0"
                      />
                    )}
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-semibold text-ink">
                        {attachedImage.name}
                      </p>
                      {!llmConfigured ? (
                        <p className="text-[11px] font-medium text-amber-700 dark:text-amber-300">
                          Image analysis needs a working AI model. You can try again when the status recovers.
                        </p>
                      ) : (
                        <p className="text-[11px] text-textMuted">
                          Image attached for AI analysis
                        </p>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => setAttachedImage(null)}
                      aria-label="Remove attached image"
                      className="rounded-full p-1 text-textMuted hover:bg-surface hover:text-ink"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>
                )}

                {/* Focus On Filter Input (when active) */}
                {showFocusInput && (
                  <div className="flex items-center gap-2 rounded-xl border border-borderSoft bg-surfaceMuted/60 px-3 py-1.5 text-xs">
                    <Filter className="h-3.5 w-3.5 text-indigoBrand shrink-0" />
                    <input
                      type="text"
                      value={focusOn}
                      onChange={(e) => setFocusOn(e.target.value)}
                      placeholder="Focus on (e.g., Slide 1-5 or Chapter 3)"
                      className="flex-1 bg-transparent text-ink placeholder:text-textMuted focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        setFocusOn("");
                        setShowFocusInput(false);
                      }}
                      className="text-textMuted hover:text-ink"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                )}

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    handleSendChat();
                  }}
                  className="relative flex items-end gap-2 rounded-2xl border border-borderSoft bg-surface p-2 shadow-soft focus-within:border-indigoBrand transition"
                >
                  {/* "+" Attach Menu */}
                  <div className="relative" ref={attachMenuRef}>
                    <button
                      type="button"
                      onClick={() => setShowAttachMenu((v) => !v)}
                      title="Attach document, image, or paste notes"
                      aria-label="Attach file or image"
                      className="flex h-9 w-9 items-center justify-center rounded-xl text-slateBlue hover:bg-surfaceMuted hover:text-ink transition"
                    >
                      <Plus className="h-5 w-5" />
                    </button>

                    {showAttachMenu && (
                      <div className="absolute bottom-12 left-0 z-30 w-60 rounded-2xl border border-borderSoft bg-surface p-1.5 shadow-lg space-y-0.5">
                        <button
                          type="button"
                          onClick={() => docInputRef.current?.click()}
                          className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-medium text-ink hover:bg-surfaceMuted transition"
                        >
                          <FileText className="h-4 w-4 text-indigoBrand" />
                          <div>
                            <div>Upload document</div>
                            <div className="text-[10px] text-textMuted">PDF, PPTX, DOCX, TXT, MD</div>
                          </div>
                        </button>
                        <button
                          type="button"
                          onClick={() => imageInputRef.current?.click()}
                          className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-medium text-ink hover:bg-surfaceMuted transition"
                        >
                          <ImageIcon className="h-4 w-4 text-indigoBrand" />
                          <div>
                            <div>Attach image</div>
                            <div className="text-[10px] text-textMuted">PNG, JPG, WEBP</div>
                          </div>
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setShowAttachMenu(false);
                            setShowPasteModal(true);
                          }}
                          className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-medium text-ink hover:bg-surfaceMuted transition"
                        >
                          <ClipboardPaste className="h-4 w-4 text-indigoBrand" />
                          <div>
                            <div>Paste text notes</div>
                            <div className="text-[10px] text-textMuted">Syllabus or lecture text</div>
                          </div>
                        </button>
                      </div>
                    )}
                  </div>

                  {/* Focus Chip Toggle */}
                  {activeDoc && (
                    <button
                      type="button"
                      onClick={() => setShowFocusInput((v) => !v)}
                      title="Filter by slide, page, or topic"
                      className={`hidden sm:inline-flex items-center gap-1 rounded-xl px-2.5 py-2 text-xs font-medium shrink-0 transition ${
                        focusOn.trim() || showFocusInput
                          ? "bg-indigoBrand/10 text-indigoBrand"
                          : "text-textMuted hover:bg-surfaceMuted hover:text-ink"
                      }`}
                    >
                      <Filter className="h-3.5 w-3.5" />
                      <span>{focusOn.trim() ? focusOn.trim() : "Focus on"}</span>
                    </button>
                  )}

                  {/* Prompt Textarea */}
                  <textarea
                    rows={1}
                    value={composerText}
                    onChange={(e) => setComposerText(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !e.shiftKey) {
                        e.preventDefault();
                        handleSendChat();
                      }
                    }}
                    placeholder="Ask anything about your notes, slides, or image..."
                    disabled={sendingChat}
                    className="max-h-36 flex-1 resize-none bg-transparent py-2 px-1 text-sm text-ink placeholder:text-textMuted focus:outline-none"
                  />

                  {/* Send or cancel the pending request */}
                  {sendingChat ? <button type="button" onClick={() => { chatRequestRef.current?.abort(); }} className="rounded-xl border border-indigoBrand/30 px-3 py-2 text-xs font-semibold text-indigoBrand">Stop</button> : <button
                    type="submit"
                    disabled={sendingChat || (!composerText.trim() && !attachedImage)}
                    aria-label="Send message"
                    className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-royal-gradient text-white shadow-sm hover:opacity-95 disabled:opacity-40 transition"
                  >
                    <Send className="h-4 w-4" />
                  </button>}
                </form>
              </div>
            </div>
          </div>

          {/* Right Side Drawer: Source Passage & Glossary Inspector */}
          {activeDoc && sourceDrawerOpen && (
            <aside className="fixed inset-y-0 right-0 z-40 w-80 sm:w-96 border-l border-borderSoft bg-surface shadow-xl lg:static lg:shadow-none flex flex-col print:hidden">
              <div className="flex items-center justify-between border-b border-borderSoft px-4 py-3">
                <div className="flex items-center gap-1 rounded-full bg-surfaceMuted p-0.5 text-xs font-semibold">
                  <button
                    type="button"
                    onClick={() => setDrawerTab("source")}
                    className={`rounded-full px-3 py-1 transition ${
                      drawerTab === "source" ? "bg-surface text-ink shadow-sm" : "text-textMuted"
                    }`}
                  >
                    Source Passage
                  </button>
                  <button
                    type="button"
                    onClick={() => setDrawerTab("glossary")}
                    className={`rounded-full px-3 py-1 transition ${
                      drawerTab === "glossary" ? "bg-surface text-ink shadow-sm" : "text-textMuted"
                    }`}
                  >
                    Glossary ({glossary.length})
                  </button>
                </div>
                <button
                  type="button"
                  onClick={() => setSourceDrawerOpen(false)}
                  aria-label="Close source drawer"
                  className="rounded-lg p-1.5 text-textMuted hover:bg-surfaceMuted"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <div className="flex-1 overflow-y-auto p-4 space-y-4">
                {drawerTab === "source" ? (
                  inspectedCitation ? (
                    <div className="space-y-3 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="rounded-lg bg-indigoBrand/10 px-2.5 py-1 font-semibold text-indigoBrand">
                          {inspectedCitation.citation.ref}
                        </span>
                        <button
                          type="button"
                          onClick={() => setInspectedCitation(null)}
                          className="text-textMuted hover:text-ink underline"
                        >
                          All sections
                        </button>
                      </div>
                      {inspectedCitation.citation.snippet && (
                        <div className="rounded-xl border border-goldAccent/50 bg-goldAccent/10 p-3 text-ink italic leading-relaxed">
                          &ldquo;{inspectedCitation.citation.snippet}&rdquo;
                        </div>
                      )}
                      {inspectedCitation.chunk ? (
                        <div className="rounded-xl border border-borderSoft bg-surfaceMuted/60 p-3.5 text-slateBlue leading-relaxed whitespace-pre-wrap">
                          {inspectedCitation.chunk.text}
                        </div>
                      ) : (
                        <p className="text-textMuted">
                          Full passage text for this reference is not available.
                        </p>
                      )}
                    </div>
                  ) : (
                    <div className="space-y-2">
                      <p className="text-xs text-textMuted leading-relaxed">
                        Click any inline citation chip or choose a section below to inspect the
                        original source text:
                      </p>
                      {activeDoc.chunks.map((ch) => (
                        <button
                          key={ch.ref}
                          type="button"
                          onClick={() =>
                            setInspectedCitation({
                              citation: { ref: ch.ref, snippet: ch.text.slice(0, 160) },
                              chunk: ch,
                            })
                          }
                          className="w-full rounded-xl border border-borderSoft bg-surfaceMuted/50 px-3 py-2.5 text-left text-xs hover:border-indigoBrand transition"
                        >
                          <div className="font-semibold text-ink">{ch.ref}</div>
                          <div className="truncate text-textMuted mt-0.5">{ch.text}</div>
                        </button>
                      ))}
                    </div>
                  )
                ) : (
                  <div className="space-y-2.5">
                    {glossary.length === 0 ? (
                      <p className="text-xs text-textMuted leading-relaxed">
                        Generate <strong>Key Terms</strong> from Study Tools to populate and edit
                        your document glossary here.
                      </p>
                    ) : (
                      glossary.map((g) => (
                        <div key={g.id} className="rounded-xl border border-borderSoft p-3 text-xs">
                          <div className="flex items-start justify-between gap-2">
                            <span className="font-bold text-ink">{g.term}</span>
                            <button
                              type="button"
                              onClick={() => {
                                setEditingTerm(g.term);
                                setEditDef(g.definition);
                              }}
                              className="text-textMuted hover:text-indigoBrand"
                              title="Edit term"
                            >
                              <Pencil className="h-3.5 w-3.5" />
                            </button>
                          </div>
                          {editingTerm === g.term ? (
                            <div className="mt-2 flex gap-1.5">
                              <input
                                type="text"
                                value={editDef}
                                onChange={(e) => setEditDef(e.target.value)}
                                className="flex-1 rounded-lg border border-borderSoft px-2.5 py-1 text-xs"
                              />
                              <button
                                type="button"
                                onClick={() => handleSaveTerm(g.term, g.source_pages)}
                                className="rounded-lg bg-royal-gradient px-2.5 py-1 text-xs font-semibold text-white"
                              >
                                Save
                              </button>
                            </div>
                          ) : (
                            <p className="mt-1 text-slateBlue leading-relaxed">{g.definition}</p>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                )}
              </div>
            </aside>
          )}
        </div>
      </div>

      {/* Paste Notes Modal */}
      {showPasteModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 print:hidden">
          <div className="w-full max-w-lg rounded-2xl border border-borderSoft bg-surface p-5 shadow-xl space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold text-ink">Paste notes or syllabus</h2>
              <button
                type="button"
                onClick={() => setShowPasteModal(false)}
                className="rounded-lg p-1 text-textMuted hover:bg-surfaceMuted"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handlePasteSubmit} className="space-y-3">
              <input
                type="text"
                value={pasteTitle}
                onChange={(e) => setPasteTitle(e.target.value)}
                placeholder="Document title (optional)"
                className="w-full rounded-xl border border-borderSoft bg-surfaceMuted px-3.5 py-2 text-sm text-ink focus:border-indigoBrand focus:bg-surface focus:outline-none"
              />
              <textarea
                rows={7}
                value={pastedText}
                onChange={(e) => setPastedText(e.target.value)}
                placeholder="Paste your lecture notes, chapter text, or meeting transcript..."
                className="w-full rounded-xl border border-borderSoft bg-surfaceMuted p-3.5 text-sm text-ink focus:border-indigoBrand focus:bg-surface focus:outline-none"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowPasteModal(false)}
                  className="rounded-xl border border-borderSoft px-4 py-2 text-xs font-semibold text-ink hover:bg-surfaceMuted"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={uploading || !pastedText.trim()}
                  className="rounded-xl bg-royal-gradient px-4 py-2 text-xs font-semibold text-white shadow-sm disabled:opacity-50"
                >
                  {uploading ? "Loading..." : "Load notes"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
