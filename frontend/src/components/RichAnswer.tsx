"use client";

import React, { useEffect, useId, useMemo, useRef, useState } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import "katex/dist/katex.min.css";
import { Check, Code2, Copy, Eye, FileText } from "lucide-react";
import styles from "./RichAnswer.module.css";

export interface RichAnswerProps {
  content: string;
  onCitationClick?: (ref: string) => void;
  isValidCitation?: (ref: string) => boolean;
  className?: string;
}

const CITE_TAG_RE = /\[((?:Slide|Page|Section)\s*:?\s*[^\]\n]{1,60})\](?!\()/gi;

function preprocessCitations(markdown: string, enableCitations: boolean): string {
  if (!enableCitations || !markdown) return markdown;
  // Split out fenced code blocks and inline code so we never rewrite code examples
  const segments = markdown.split(/(```[\s\S]*?```|`[^`\n]+`)/g);
  return segments
    .map((seg, idx) => {
      if (idx % 2 === 1) return seg;
      return seg.replace(CITE_TAG_RE, (_full, inner: string) => {
        const clean = inner.trim();
        return `[cite:${clean}](#cite:${encodeURIComponent(clean)})`;
      });
    })
    .join("");
}

function extractText(node: React.ReactNode): string {
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(extractText).join("");
  if (React.isValidElement<{ children?: React.ReactNode }>(node)) {
    return extractText(node.props.children);
  }
  return "";
}

function isNumericCellText(text: string): boolean {
  const cleaned = text.trim();
  if (!cleaned || cleaned === "—") return false;
  return /^[+-]?[$€£¥₹]?\d{1,3}(?:,\d{3})*(?:\.\d+)?%?$|^[+-]?\d+(?:\.\d+)?%?$/.test(cleaned);
}

function isSafeHref(href?: string): boolean {
  if (!href) return false;
  const trimmed = href.trim().toLowerCase();
  if (trimmed.startsWith("#") || trimmed.startsWith("/")) return true;
  return trimmed.startsWith("https://") || trimmed.startsWith("http://") || trimmed.startsWith("mailto:");
}

function CodeBlock({ code, language }: { code: string; language: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // ignore clipboard errors
    }
  };

  return (
    <div className="my-3 overflow-hidden rounded-xl border border-borderSoft bg-slate-900 text-slate-100 shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-800 px-3.5 py-1.5 text-[11px] text-slate-300">
        <span className="font-mono uppercase tracking-wide">{language || "code"}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-medium text-slate-200 hover:bg-slate-800 transition"
        >
          {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="overflow-x-auto p-3.5 text-xs leading-relaxed">
        <code>{code}</code>
      </pre>
    </div>
  );
}

let mermaidInitialized = false;
let mermaidRenderSeq = 0;

/**
 * Fix common LLM Mermaid syntax mistakes before parse/render:
 * - Strip accidental outer code fences
 * - Auto-quote unquoted [...] node labels containing (), :, /, &, or commas
 */
function sanitizeMermaid(raw: string): string {
  let text = (raw || "").trim();
  if (text.startsWith("```")) {
    text = text.replace(/^```(?:mermaid)?\s*/i, "").replace(/\s*```$/i, "").trim();
  }
  // Auto-quote unquoted rectangular node labels like A[Input (Data)] -> A["Input (Data)"]
  text = text.replace(/(\b[A-Za-z0-9_]+)\[([^"\[\]\n]+)\]/g, (_m, id: string, label: string) => {
    const trimmed = label.trim();
    if (/[():\/,&;]/.test(trimmed)) {
      const safe = trimmed.replace(/"/g, "'");
      return `${id}["${safe}"]`;
    }
    return `${id}[${trimmed}]`;
  });
  return text;
}

function MermaidDiagram({ chart }: { chart: string }) {
  const rawId = useId();
  const safeId = `mmd-${rawId.replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const svgContainerRef = useRef<HTMLDivElement>(null);

  const [viewMode, setViewMode] = useState<"diagram" | "code">("diagram");
  const [renderFailed, setRenderFailed] = useState(false);
  const [rendered, setRendered] = useState(false);
  const [copied, setCopied] = useState(false);

  const sanitizedChart = useMemo(() => sanitizeMermaid(chart), [chart]);

  useEffect(() => {
    let active = true;
    setRenderFailed(false);
    setRendered(false);

    async function renderMermaid() {
      try {
        const mod = await import("mermaid");
        const mermaid = mod.default;
        if (!mermaidInitialized) {
          mermaid.initialize({
            startOnLoad: false,
            theme: "base",
            securityLevel: "strict",
            suppressErrorRendering: true,
            themeVariables: {
              primaryColor: "#eef2ff",
              primaryTextColor: "#1e1b4b",
              primaryBorderColor: "#c7d2fe",
              lineColor: "#6366f1",
              secondaryColor: "#f5f3ff",
              tertiaryColor: "#ffffff",
              fontFamily: "var(--font-plus-jakarta), Inter, system-ui, sans-serif",
              fontSize: "13px",
            },
          });
          mermaidInitialized = true;
        }

        // Validate sanitized syntax before rendering so malformed LLM output degrades gracefully
        await mermaid.parse(sanitizedChart);
        mermaidRenderSeq += 1;
        const { svg } = await mermaid.render(`${safeId}-${mermaidRenderSeq}`, sanitizedChart);
        if (!active) return;

        // Parse SVG into DOM safely without raw innerHTML injection
        const parser = new DOMParser();
        const doc = parser.parseFromString(svg, "image/svg+xml");
        const svgEl = doc.documentElement;
        if (!svgEl || svgEl.nodeName.toLowerCase() !== "svg") {
          throw new Error("Invalid SVG output");
        }
        // Strip any script nodes or inline event attributes defensively
        svgEl.querySelectorAll("script").forEach((s) => s.remove());
        svgEl.querySelectorAll("*").forEach((el) => {
          for (const attr of Array.from(el.attributes)) {
            if (attr.name.toLowerCase().startsWith("on")) {
              el.removeAttribute(attr.name);
            }
          }
        });

        if (svgContainerRef.current) {
          const imported = document.importNode(svgEl, true);
          svgContainerRef.current.replaceChildren(imported);
          setRendered(true);
        }
      } catch {
        if (active) {
          setRenderFailed(true);
        }
      }
    }

    renderMermaid();
    return () => {
      active = false;
    };
  }, [sanitizedChart, safeId]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(chart);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // ignore
    }
  };

  if (renderFailed) {
    return (
      <div className="my-3 overflow-hidden rounded-2xl border border-borderSoft bg-surfaceMuted/70">
        <div className="flex items-center justify-between border-b border-borderSoft px-3.5 py-2 text-xs text-textMuted">
          <span>Diagram preview unavailable — view source</span>
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1 rounded-md px-2 py-0.5 font-medium text-ink hover:bg-surface transition"
          >
            {copied ? <Check className="h-3 w-3 text-success" /> : <Copy className="h-3 w-3" />}
            {copied ? "Copied" : "Copy"}
          </button>
        </div>
        <pre className="overflow-x-auto p-3.5 text-xs text-slateBlue leading-relaxed">
          <code>{chart}</code>
        </pre>
      </div>
    );
  }

  return (
    <div className="my-3 overflow-hidden rounded-2xl border border-borderSoft bg-white shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-borderSoft bg-slate-50/80 px-3.5 py-2 text-xs">
        <span className="font-semibold text-slate-600">Diagram</span>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setViewMode((m) => (m === "diagram" ? "code" : "diagram"))}
            className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100 transition"
          >
            {viewMode === "diagram" ? (
              <>
                <Code2 className="h-3 w-3" /> View Code
              </>
            ) : (
              <>
                <Eye className="h-3 w-3" /> View Diagram
              </>
            )}
          </button>
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100 transition"
          >
            {copied ? <Check className="h-3 w-3 text-emerald-600" /> : <Copy className="h-3 w-3" />}
            {copied ? "Copied" : "Copy Mermaid"}
          </button>
        </div>
      </div>

      {viewMode === "code" ? (
        <pre className="overflow-x-auto bg-slate-900 p-3.5 text-xs text-slate-100 leading-relaxed">
          <code>{chart}</code>
        </pre>
      ) : (
        <div className="p-4 overflow-x-auto">
          {!rendered && (
            <div className="h-24 w-full rounded-xl skeleton-shimmer" aria-label="Rendering diagram" />
          )}
          <div
            ref={svgContainerRef}
            className={`${styles.mermaidContainer} ${rendered ? "block" : "hidden"}`}
          />
        </div>
      )}
    </div>
  );
}

export function RichAnswer({
  content,
  onCitationClick,
  isValidCitation,
  className = "",
}: RichAnswerProps) {
  const processed = useMemo(
    () => preprocessCitations(content || "", Boolean(onCitationClick)),
    [content, onCitationClick]
  );

  const components = useMemo<Components>(
    () => ({
      a: ({ href, children }) => {
        if (href && href.startsWith("#cite:") && onCitationClick) {
          const refText = decodeURIComponent(href.slice("#cite:".length));
          if (isValidCitation && !isValidCitation(refText)) {
            return <span className="text-textMuted">[{refText}]</span>;
          }
          return (
            <button
              type="button"
              onClick={() => onCitationClick(refText)}
              className="mx-0.5 inline-flex items-center gap-1 rounded-full border border-indigoBrand/30 bg-indigoBrand/10 px-2 py-0.5 align-baseline text-[11px] font-semibold text-indigoBrand hover:bg-indigoBrand hover:text-white transition"
            >
              <FileText className="h-2.5 w-2.5 shrink-0" />
              {refText}
            </button>
          );
        }
        if (!isSafeHref(href)) {
          return <span>{children}</span>;
        }
        return (
          <a
            href={href}
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-indigoBrand underline underline-offset-2 hover:opacity-80"
          >
            {children}
          </a>
        );
      },
      code: ({ className: codeClass, children }) => {
        const match = /language-([a-zA-Z0-9_-]+)/.exec(codeClass || "");
        const lang = (match?.[1] || "").toLowerCase();
        const codeStr = String(children).replace(/\n$/, "");
        const isBlock = Boolean(match) || codeStr.includes("\n");

        if (isBlock && lang === "mermaid") {
          return <MermaidDiagram chart={codeStr} />;
        }
        if (isBlock) {
          return <CodeBlock code={codeStr} language={lang} />;
        }
        return (
          <code className="rounded-md bg-surfaceMuted px-1.5 py-0.5 font-mono text-[0.86em] text-ink">
            {children}
          </code>
        );
      },
      pre: ({ children }) => <>{children}</>,
      table: ({ children }) => (
        <div className="my-3 max-h-96 overflow-auto rounded-2xl border border-borderSoft bg-surface">
          <table className="min-w-full divide-y divide-borderSoft text-sm">{children}</table>
        </div>
      ),
      thead: ({ children }) => (
        <thead className="sticky top-0 z-10 bg-surfaceMuted">{children}</thead>
      ),
      th: ({ children }) => (
        <th className="whitespace-nowrap px-3.5 py-2.5 text-left text-xs font-semibold text-slateBlue">
          {children}
        </th>
      ),
      tbody: ({ children }) => (
        <tbody className="divide-y divide-borderSoft bg-surface">{children}</tbody>
      ),
      tr: ({ children }) => (
        <tr className="hover:bg-surfaceMuted/50 transition-colors">{children}</tr>
      ),
      td: ({ children }) => {
        const text = extractText(children);
        const numeric = isNumericCellText(text);
        return (
          <td
            className={`px-3.5 py-2 text-ink ${
              numeric ? "text-right tabular-nums font-medium whitespace-nowrap" : "text-left"
            }`}
          >
            {children}
          </td>
        );
      },
    }),
    [onCitationClick, isValidCitation]
  );

  return (
    <div className={`${styles.richRoot} ${className}`}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[rehypeKatex]}
        components={components}
      >
        {processed}
      </ReactMarkdown>
    </div>
  );
}
