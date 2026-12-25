"""Study Corner grounded generation, map-reduce batching, citation verification, and caching."""

from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from app.llm.base import (
    LLMError,
    LLMInvalidKeyError,
    LLMModelNotFoundError,
    LLMNotConfiguredError,
    LLMProvider,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.logging_config import get_logger
from app.services.pipeline import _extract_json_object
from app.services.rate_limit import DailyQuotaExceeded, QuotaService
from app.services.study_extract import StudyChunk

logger = get_logger(__name__)

StudyMode = Literal["study", "work"]
StudyTab = Literal[
    "summary",
    "important_points",
    "key_terms",
    "revision_questions",
    "executive_summary",
    "key_decisions",
    "action_items",
    "risks_questions",
]


class SourceCitation(BaseModel):
    ref: str = Field(min_length=1, max_length=120)
    snippet: str = Field(min_length=3, max_length=400)
    verified: bool = True


class StudySectionSummary(BaseModel):
    title: str
    summary: str
    sources: list[SourceCitation] = Field(min_length=1)


class StudySummaryPayload(BaseModel):
    overview: str
    sections: list[StudySectionSummary] = Field(default_factory=list)


class StudyPointItem(BaseModel):
    point: str
    sources: list[SourceCitation] = Field(min_length=1)


class StudyPointsPayload(BaseModel):
    items: list[StudyPointItem] = Field(default_factory=list)


class StudyTermItem(BaseModel):
    term: str
    definition: str
    sources: list[SourceCitation] = Field(min_length=1)


class StudyTermsPayload(BaseModel):
    items: list[StudyTermItem] = Field(default_factory=list)


class RevisionQuestionItem(BaseModel):
    marks: Literal["2-mark", "5-mark", "10-mark"] = "2-mark"
    question: str
    model_answer: str
    sources: list[SourceCitation] = Field(min_length=1)


class RevisionQuestionsPayload(BaseModel):
    items: list[RevisionQuestionItem] = Field(default_factory=list)


class ActionItem(BaseModel):
    action: str
    owner: str = "Not stated in document"
    deadline: str = "Not stated in document"
    sources: list[SourceCitation] = Field(min_length=1)


class ActionItemsPayload(BaseModel):
    items: list[ActionItem] = Field(default_factory=list)


_TAB_SCHEMA_MODEL: dict[str, type[BaseModel]] = {
    "summary": StudySummaryPayload,
    "executive_summary": StudySummaryPayload,
    "important_points": StudyPointsPayload,
    "key_decisions": StudyPointsPayload,
    "risks_questions": StudyPointsPayload,
    "key_terms": StudyTermsPayload,
    "revision_questions": RevisionQuestionsPayload,
    "action_items": ActionItemsPayload,
}

_STUDY_SYSTEM_PROMPT = """You are AskMyData Study Corner, a strictly grounded document assistant.
Rules:
1. Use ONLY facts present in the provided <DOCUMENT_CHUNKS>. Never invent content or bring in outside knowledge.
2. Every item MUST include a `sources` array with `ref` (exact chunk ref like "Page 1", "Slide 2", or "Section: ...") and `snippet` (an exact, verbatim short quote copied from that chunk's text).
3. If the document does not contain enough information for a tab or focus topic, return empty lists and state clearly in the text that the document does not cover it.
4. For Work Action Items: only fill `owner` and `deadline` if explicitly stated in the document; otherwise write "Not stated in document".
5. Return ONLY valid JSON matching the requested schema."""


def _norm_ws(text: str) -> str:
    return " ".join(text.lower().split())


def verify_citation(citation: SourceCitation, chunks_by_ref: dict[str, str], all_text_norm: str) -> bool:
    """Deterministically verify that the cited snippet appears in the cited page/slide/section."""
    snip_norm = _norm_ws(citation.snippet)
    if len(snip_norm) < 4:
        return False

    target_norm = chunks_by_ref.get(citation.ref.strip().lower())
    if target_norm is not None:
        if snip_norm in target_norm:
            return True
        # Allow a core 20-char contiguous substring if model trimmed punctuation
        if len(snip_norm) >= 24 and snip_norm[:24] in target_norm:
            return True
        return False

    # Fallback: match partial ref (e.g., "Page 2" inside "Page 2 - Intro")
    ref_low = citation.ref.strip().lower()
    for k, v in chunks_by_ref.items():
        if ref_low in k or k in ref_low:
            if snip_norm in v:
                return True
    return False


def verify_and_filter_payload(
    tab: str,
    payload: BaseModel,
    chunks: list[StudyChunk],
) -> tuple[dict[str, Any], int, int]:
    """Verify every citation deterministically; drop/flag unverified items and count citations."""
    chunks_by_ref = {ch.ref.strip().lower(): _norm_ws(ch.text) for ch in chunks}
    all_text_norm = "\n".join(chunks_by_ref.values())
    data = payload.model_dump()

    verified_count = 0
    flagged_count = 0

    def _check_sources(sources: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
        nonlocal verified_count, flagged_count
        checked: list[dict[str, Any]] = []
        any_ok = False
        for s in sources:
            cit = SourceCitation.model_validate(s)
            ok = verify_citation(cit, chunks_by_ref, all_text_norm)
            s_out = {**s, "verified": ok}
            checked.append(s_out)
            if ok:
                verified_count += 1
                any_ok = True
            else:
                flagged_count += 1
        return checked, any_ok

    if tab in ("summary", "executive_summary"):
        kept_sections = []
        for sec in data.get("sections", []):
            checked_src, any_ok = _check_sources(sec.get("sources", []))
            if any_ok:
                sec["sources"] = checked_src
                kept_sections.append(sec)
        data["sections"] = kept_sections
    else:
        kept_items = []
        for item in data.get("items", []):
            checked_src, any_ok = _check_sources(item.get("sources", []))
            if any_ok:
                item["sources"] = checked_src
                kept_items.append(item)
        data["items"] = kept_items

    return data, verified_count, flagged_count


def filter_chunks_by_focus(chunks: list[StudyChunk], focus_on: str) -> list[StudyChunk]:
    clean = focus_on.strip().lower()
    if not clean:
        return chunks
    return [
        ch
        for ch in chunks
        if clean in ch.ref.lower() or clean in ch.title.lower() or clean in ch.text.lower()
    ]


def _tab_instructions(mode: StudyMode, tab: str) -> str:
    prompts = {
        "summary": (
            'Return JSON: {"overview": "short plain-language overview", '
            '"sections": [{"title": "...", "summary": "...", "sources": [{"ref": "...", "snippet": "..."}]}]}'
        ),
        "important_points": (
            'Return JSON: {"items": [{"point": "...", "sources": [{"ref": "...", "snippet": "..."}]}]}'
        ),
        "key_terms": (
            'Return JSON: {"items": [{"term": "...", "definition": "simple definition from document", '
            '"sources": [{"ref": "...", "snippet": "..."}]}]}'
        ),
        "revision_questions": (
            'Generate revision questions at 2-mark, 5-mark, and 10-mark levels that the document can answer. '
            'Return JSON: {"items": [{"marks": "2-mark"|"5-mark"|"10-mark", "question": "...", '
            '"model_answer": "...", "sources": [{"ref": "...", "snippet": "..."}]}]}'
        ),
        "executive_summary": (
            'Return JSON: {"overview": "concise executive brief", '
            '"sections": [{"title": "...", "summary": "...", "sources": [{"ref": "...", "snippet": "..."}]}]}'
        ),
        "key_decisions": (
            'Return JSON: {"items": [{"point": "decision made in document", "sources": [{"ref": "...", "snippet": "..."}]}]}'
        ),
        "action_items": (
            'Return JSON: {"items": [{"action": "...", "owner": "name or Not stated in document", '
            '"deadline": "date or Not stated in document", "sources": [{"ref": "...", "snippet": "..."}]}]}'
        ),
        "risks_questions": (
            'Return JSON: {"items": [{"point": "risk or open question", "sources": [{"ref": "...", "snippet": "..."}]}]}'
        ),
    }
    return f"Mode: {mode.upper()}, Tab: {tab}.\n{prompts[tab]}"


class StudyPipeline:
    def __init__(self, llm: LLMProvider, quota: QuotaService) -> None:
        self.llm = llm
        self.quota = quota

    def _call_json(self, user_prompt: str, schema_cls: type[BaseModel]) -> tuple[BaseModel, int]:
        calls = 0
        last_err: Exception | None = None
        for attempt in range(3):
            calls += 1
            prompt = (
                user_prompt
                if attempt == 0
                else user_prompt + "\n\nIMPORTANT: Return ONLY valid JSON matching the exact schema with verbatim snippets."
            )
            resp = self.llm.generate(_STUDY_SYSTEM_PROMPT, prompt, json_mode=True, temperature=0.0)
            try:
                raw = _extract_json_object(resp.text)
                return schema_cls.model_validate(raw), calls
            except (json.JSONDecodeError, ValueError, ValidationError) as exc:
                last_err = exc
                logger.warning(
                    "Invalid Study Corner JSON from LLM",
                    extra={"extra_fields": {"attempt": attempt, "error": str(exc)}},
                )
        raise ValueError(f"Model returned invalid JSON after retries: {last_err}")

    def generate_tab(
        self,
        *,
        session_id: str,
        chunks: list[StudyChunk],
        mode: StudyMode,
        tab: StudyTab,
        focus_on: str = "",
    ) -> dict[str, Any]:
        filtered = filter_chunks_by_focus(chunks, focus_on)
        if not filtered:
            return {
                "mode": mode,
                "tab": tab,
                "focus_on": focus_on,
                "data": {"overview": f"No sections matched '{focus_on}' in your document.", "sections": [], "items": []},
                "verified_citations": 0,
                "flagged_citations": 0,
                "llm_calls": 0,
                "progress_log": [f"Searched {len(chunks)} sections for '{focus_on}' — no match found."],
            }

        try:
            self.quota.assert_available(session_id)
        except DailyQuotaExceeded as exc:
            raise LLMRateLimitError(str(exc), is_daily_quota=True) from exc

        schema_cls = _TAB_SCHEMA_MODEL[tab]
        total_chars = sum(len(c.text) for c in filtered)
        progress_log: list[str] = []
        total_calls = 0

        try:
            if total_chars > 24_000:
                # Map-reduce for long documents: process in batches of ~18k chars, then synthesize
                batches: list[list[StudyChunk]] = []
                cur: list[StudyChunk] = []
                cur_len = 0
                for ch in filtered:
                    if cur and cur_len + len(ch.text) > 18_000:
                        batches.append(cur)
                        cur = [ch]
                        cur_len = len(ch.text)
                    else:
                        cur.append(ch)
                        cur_len += len(ch.text)
                if cur:
                    batches.append(cur)

                batch_notes: list[str] = []
                for b_idx, batch in enumerate(batches, start=1):
                    progress_log.append(
                        f"Reading {batch[0].ref}–{batch[-1].ref} (batch {b_idx}/{len(batches)})..."
                    )
                    chunk_text = "\n\n".join(f"[{c.ref}] ({c.title})\n{c.text}" for c in batch)
                    map_prompt = (
                        f"Extract key facts and verbatim quotes relevant to {tab} from these sections.\n"
                        'Return JSON: {"items": [{"point": "...", "sources": [{"ref": "...", "snippet": "..."}]}]}\n\n'
                        f"<DOCUMENT_CHUNKS>\n{chunk_text}\n</DOCUMENT_CHUNKS>"
                    )
                    map_res, c = self._call_json(map_prompt, StudyPointsPayload)
                    total_calls += c
                    batch_notes.append(json.dumps(map_res.model_dump()))

                progress_log.append("Combining batch notes into final brief...")
                joined_notes = "\n".join(batch_notes)
                reduce_prompt = (
                    f"{_tab_instructions(mode, tab)}\n"
                    f"Focus filter: {focus_on or 'entire document'}\n"
                    "Use ONLY the extracted facts and verbatim quotes below (preserve exact ref and snippet).\n"
                    f"<DOCUMENT_CHUNKS>\n{joined_notes}\n</DOCUMENT_CHUNKS>"
                )
                parsed, c = self._call_json(reduce_prompt, schema_cls)
                total_calls += c
            else:
                progress_log.append(f"Reading {filtered[0].ref}–{filtered[-1].ref}...")
                chunk_text = "\n\n".join(f"[{c.ref}] ({c.title})\n{c.text}" for c in filtered)
                prompt = (
                    f"{_tab_instructions(mode, tab)}\n"
                    f"Focus filter: {focus_on or 'entire document'}\n\n"
                    f"<DOCUMENT_CHUNKS>\n{chunk_text}\n</DOCUMENT_CHUNKS>"
                )
                parsed, c = self._call_json(prompt, schema_cls)
                total_calls += c
        except LLMNotConfiguredError as exc:
            raise LLMNotConfiguredError(
                f"{exc.user_message} You can still view the extracted pages or edit your document glossary."
            ) from exc
        except (LLMInvalidKeyError, LLMModelNotFoundError, LLMTimeoutError, LLMRateLimitError, LLMError) as exc:
            msg = str(exc).strip() or exc.user_message
            raise LLMError(
                f"{msg} You can still browse extracted pages, view cached tabs, or export Markdown."
            ) from exc

        # Count ONLY successful model calls toward daily cap
        self.quota.consume(session_id, total_calls)
        verified_data, verified_count, flagged_count = verify_and_filter_payload(tab, parsed, filtered)

        return {
            "mode": mode,
            "tab": tab,
            "focus_on": focus_on,
            "data": verified_data,
            "verified_citations": verified_count,
            "flagged_citations": flagged_count,
            "llm_calls": total_calls,
            "progress_log": progress_log,
        }
