import type { StudySourceCitation, StudyTabResult } from "./types";

function formatSourceTags(sources: StudySourceCitation[] | undefined): string {
  if (!sources || sources.length === 0) return "";
  const verified = sources.filter((s) => s.verified !== false);
  const list = verified;
  const seen = new Set<string>();
  const tags: string[] = [];
  for (const s of list) {
    const r = s.ref.trim();
    if (r && !seen.has(r)) {
      seen.add(r);
      tags.push(`[${r}]`);
    }
  }
  return tags.join(" ");
}

export function formatTabResultToMarkdown(result: StudyTabResult): string {
  const { tab, data } = result;
  const lines: string[] = result.notice ? [`> ${result.notice}`, ""] : [];

  if (tab === "summary" || tab === "executive_summary") {
    if (data.overview) {
      lines.push(data.overview.trim());
    }
    if (data.diagram_mermaid && data.diagram_mermaid.trim()) {
      const cleaned = data.diagram_mermaid
        .trim()
        .replace(/^```(?:mermaid)?\s*/i, "")
        .replace(/\s*```$/i, "")
        .trim();
      if (cleaned) {
        lines.push("", "### Concept Map", "", "```mermaid", cleaned, "```");
      }
    }
    if (data.sections && data.sections.length > 0) {
      lines.push("", "### Topic Breakdown");
      for (const sec of data.sections) {
        const tags = formatSourceTags(sec.sources);
        lines.push("", `#### ${sec.title}`, `${sec.summary.trim()}${tags ? ` ${tags}` : ""}`);
      }
    }
    return lines.join("\n").trim();
  }

  if (tab === "important_points" || tab === "key_decisions" || tab === "risks_questions") {
    if (data.overview && result.basic_mode) {
      lines.push(`> ${data.overview.trim()}`, "");
    }
    for (const item of data.items || []) {
      const tags = formatSourceTags(item.sources);
      const headingParts = [item.section_ref, item.title].filter(
        (v, idx, arr) => v && v.trim() && arr.indexOf(v) === idx
      );
      if (headingParts.length > 0) {
        lines.push(`### ${headingParts.join(" — ")}${tags ? ` ${tags}` : ""}`);
        lines.push((item.point || "").trim(), "");
      } else {
        lines.push(`- ${(item.point || "").trim()}${tags ? ` ${tags}` : ""}`);
      }
    }
    return lines.join("\n").trim();
  }

  if (tab === "key_terms") {
    if (data.overview && result.basic_mode) {
      lines.push(`> ${data.overview.trim()}`, "");
    }
    for (const item of data.items || []) {
      const tags = formatSourceTags(item.sources);
      const topicNote = item.topic ? ` *(${item.topic})*` : "";
      lines.push(`### ${item.term || "Term"}${topicNote}${tags ? ` ${tags}` : ""}`);
      if (item.definition) {
        lines.push(item.definition.trim());
      }
      if (item.why_it_matters) {
        lines.push(`- **Why it matters:** ${item.why_it_matters.trim()}`);
      }
      lines.push("");
    }
    return lines.join("\n").trim();
  }

  if (tab === "revision_questions") {
    if (data.overview && result.basic_mode) {
      lines.push(`> ${data.overview.trim()}`, "");
    }
    const items = data.items || [];
    if (!items.length && !result.basic_mode) {
      return data.overview || "No verified questions yet. Choose a chapter under Focus on and select Regenerate.";
    }
    const tiers: ("2-mark" | "5-mark" | "10-mark")[] = ["2-mark", "5-mark", "10-mark"];
    const tierLabels: Record<string, string> = {
      "2-mark": "2-Mark Questions (Short Recall & Definitions)",
      "5-mark": "5-Mark Questions (Structured Explanations & Comparisons)",
      "10-mark": "10-Mark Questions (Deep Analytical & Scenario)",
    };

    for (const tier of tiers) {
      const group = items.filter((it) => (it.marks || "2-mark") === tier);
      if (group.length === 0) continue;
      lines.push(`## ${tierLabels[tier]}`, "");
      group.forEach((item, idx) => {
        const tags = formatSourceTags(item.sources);
        lines.push(`### Q${idx + 1}. ${item.question || ""}${tags ? ` ${tags}` : ""}`);
        if (item.model_answer) {
          lines.push("", result.basic_mode ? "**Answer status:**" : "**Model Answer:**", "", item.model_answer.trim());
        }
        lines.push("");
      });
    }
    return lines.join("\n").trim();
  }

  if (tab === "action_items") {
    for (const item of data.items || []) {
      const tags = formatSourceTags(item.sources);
      lines.push(
        `- **${item.action || ""}** — **Owner:** ${item.owner || "Not stated in document"} | **Deadline:** ${item.deadline || "Not stated in document"}${tags ? ` ${tags}` : ""}`
      );
    }
    return lines.join("\n").trim();
  }

  return (data.overview || "").trim();
}
