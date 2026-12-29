"""Local paragraph-aware BM25 retrieval; raw source excerpts remain verifiable."""
from __future__ import annotations

import math
import re
from collections import Counter

from app.services.study_extract import StudyChunk

STOP = set("a an the is are was were be to of in on at by with for from as and or it this that these those me my you your can do does did what how why which explain describe define give show please answer make simpler shorter detailed detail more less example examples marks mark question questions first second one ones types type same about".split())
FOLLOW_UP = re.compile(r"\b(it|its|that|this|them|those|same|first|second|previous|above|simpler|shorter|more detailed|in detail|again|example|step by step)\b", re.I)


def tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[^\W_]+", text.casefold()) if len(w) > 1 and w not in STOP]


def contextual_query(message: str, history: list[dict[str, str]] | None = None) -> str:
    """Only inherit the prior topic for elliptical or explicitly referential turns."""
    if not history or (len(tokens(message)) >= 3 and not FOLLOW_UP.search(message)):
        return message
    previous = [str(h.get("content", ""))[:500] for h in history[-8:] if h.get("role") == "user"]
    # Include the previous assistant response for 'first one' references.
    replies = [str(h.get("content", ""))[:650] for h in history[-4:] if h.get("role") == "assistant"]
    return " ".join(previous[-2:] + replies[-1:] + [message])


def passages(chunks: list[StudyChunk], target: int = 1300) -> list[StudyChunk]:
    """Split at whitespace/paragraph boundaries; preserve exact source references and slices."""
    result: list[StudyChunk] = []
    for c in chunks:
        start = 0
        while start < len(c.text):
            end = min(start + target, len(c.text))
            if end < len(c.text):
                boundary = max(c.text.rfind("\n", start + target // 2, end),
                               c.text.rfind(" ", start + target // 2, end))
                if boundary > start:
                    end = boundary
            piece = c.text[start:end].strip()
            if piece:
                result.append(StudyChunk(c.ref, c.page_number, c.title, piece))
            if end == len(c.text):
                break
            # Overlap only at word boundaries.
            overlap = c.text.find(" ", max(start + 1, end - 140), end)
            start = overlap + 1 if overlap >= 0 else end
    return result


def retrieve(chunks: list[StudyChunk], query: str, *, budget: int = 10000, limit: int = 10) -> list[StudyChunk]:
    docs = passages(chunks)
    terms = set(tokens(query))
    if not docs or not terms:
        return []
    counts = [Counter(tokens(c.title + " " + c.text)) for c in docs]
    lengths = [sum(t.values()) for t in counts]
    avg = max(1, sum(lengths) / len(docs))
    df = {t: sum(t in d for d in counts) for t in terms}
    ranked = []
    for i, d in enumerate(counts):
        score = 0.0
        for t in terms & d.keys():
            idf = math.log(1 + (len(docs) - df[t] + .5) / (df[t] + .5))
            tf = d[t]
            score += idf * tf * 2.2 / (tf + 1.2 * (.25 + .75 * lengths[i] / avg))
            if t in tokens(docs[i].title):
                score += .25 * idf
        if score:
            ranked.append((score, i))
    ranked.sort(key=lambda r: (-r[0], r[1]))
    selected: list[StudyChunk] = []
    used = 0
    refs: Counter[str] = Counter()
    for _, i in ranked:
        c = docs[i]
        size = len(c.text) + len(c.title) + len(c.ref) + 20
        if refs[c.ref] >= 2 or used + size > budget:
            continue
        selected.append(c)
        used += size
        refs[c.ref] += 1
        if len(selected) >= limit:
            break
    return selected


def coverage_passages(chunks: list[StudyChunk], budget: int = 10500) -> list[StudyChunk]:
    """Represent all sections within a bounded budget instead of many serial LLM calls."""
    if not chunks:
        return []
    per = max(100, (budget - sum(len(c.ref) + len(c.title) + 20 for c in chunks)) // len(chunks))
    out = []
    used = 0
    for c in chunks:
        s = c.text[:per]
        if len(s) < len(c.text):
            s = s.rsplit(" ", 1)[0] or s
        size = len(s) + len(c.title) + len(c.ref) + 20
        if used + size > budget:
            continue
        out.append(StudyChunk(c.ref, c.page_number, c.title, s))
        used += size
    return out
