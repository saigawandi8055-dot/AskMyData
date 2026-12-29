import pytest

from app.llm.base import LLMInvalidKeyError
from app.llm.router import RoutedLLMProvider
from app.services.study_extract import StudyChunk
from app.services.study_pipeline import SourceCitation, validate_inline_citations, verify_citation
from app.services.study_retrieval import contextual_query, coverage_passages, retrieve
from tests.test_llm_router import _StubGemini

NOTES = [
    StudyChunk("Page 1", 1, "Digital systems", "Digital electronics represents discrete binary values, 0 and 1."),
    StudyChunk("Page 2", 2, "Moore's Law", "Moore's Law concerns transistor counts doubling approximately every two years."),
    StudyChunk("Page 3", 3, "Analog versus digital", "Analog signals vary continuously; digital signals use discrete levels."),
    StudyChunk("Page 4", 4, "BJT switch", "The BJT switch is off at cut-off and on at saturation."),
    StudyChunk("Page 5", 5, "BJT inverter", "A common-emitter NPN circuit with a pull-up resistor inverts its input."),
    StudyChunk("Page 6", 6, "Binary conversion", "Convert binary 1011 by summing 8 + 2 + 1 = 11."),
]

@pytest.mark.parametrize("question,ref", [
    ("Explain digital systems", "Page 1"),
    ("What is Moore's Law?", "Page 2"),
    ("Compare analog signals with digital", "Page 3"),
    ("Explain BJT as switch", "Page 4"),
    ("How does a BJT inverter work?", "Page 5"),
    ("Convert binary 1011", "Page 6"),
])
def test_ranked_retrieval(question, ref):
    assert retrieve(NOTES, question)[0].ref == ref

def test_unrelated_followup_and_budget():
    assert retrieve(NOTES, "photosynthesis chlorophyll") == []
    query = contextual_query("Make it simpler", [{"role":"user", "content":"Explain Moore's Law"}])
    assert retrieve(NOTES, query)[0].ref == "Page 2"
    assert len(coverage_passages(NOTES, 700)) == 6

def test_exact_source_not_prefix():
    texts = {"page 1": "a valid long source sentence here", "page 10": "a different section"}
    assert not verify_citation(SourceCitation(ref="Page 1", snippet="a valid long source sentence here but fabricated"), texts, "")
    assert not verify_citation(SourceCitation(ref="Page 10", snippet="a valid long source sentence here"), texts, "")
    answer, refs = validate_inline_citations("Claim [Page 10] and [Page 1]", [NOTES[0]])
    assert "Page 10" not in answer and refs[0]["verified"] is False

def test_rejected_key_marks_all_models_and_skips_next_call():
    p = _StubGemini("primary", "primary", [LLMInvalidKeyError()])
    f = _StubGemini("fallback", "fallback", [LLMInvalidKeyError()])
    router = RoutedLLMProvider([p,f])
    for _ in range(2):
        with pytest.raises(LLMInvalidKeyError):
            router.generate("test","test")
    assert p.call_count == 1 and f.call_count == 0
