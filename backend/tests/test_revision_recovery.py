from app.services.study_extract import StudyChunk
from app.services.study_pipeline import StudyPipeline, revision_request, revision_sources

TEXT = "A decoder converts a binary input into one of several output lines."
CHUNKS = [StudyChunk("Page 1", 1, "Decoders", TEXT)]
ITEM = {"marks": "2-mark", "question": "What does a decoder do?",
        "model_answer": "A decoder selects an output line based on a binary input.",
        "sources": [{"ref": "Page 1", "snippet": TEXT}]}


def test_broad_chat_uses_revision_evidence(client, mock_llm):
    assert not revision_request("give me questions about multiplexers")
    mock_llm.queue({"items": [{"broken": True}, ITEM]})
    service = StudyPipeline(mock_llm, client.app.state.container.quota)
    out = service.chat(session_id="test", chunks=CHUNKS, message="provide me all important ques")
    assert TEXT in mock_llm.calls[0][1]
    assert ITEM["question"] in out["answer"] and ITEM["model_answer"] in out["answer"]
    assert out["citations"][0]["verified"]


def test_recover_empty_and_never_cache_failed_revision(client, mock_llm):
    doc = client.post("/api/v1/study/upload", data={"pasted_text": TEXT}).json()
    url = f"/api/v1/study/{doc['id']}/generate"
    body = {"mode": "study", "tab": "revision_questions"}
    item = {**ITEM, "sources": [{"ref": doc["chunks"][0]["ref"], "snippet": TEXT}]}
    mock_llm.queue({"items": []}, {"items": [{**ITEM, "sources": [{"ref": "Page 99", "snippet": TEXT}]}]},
                   {"items": []}, {"items": [item]})
    failed = client.post(url, json=body).json()
    assert failed["basic_mode"] and "Regenerate" in failed["notice"]
    good = client.post(url, json=body).json()
    assert good["llm_calls"] == 2 and good["data"]["items"][0]["question"] == ITEM["question"]
    assert client.post(url, json=body).json()["cached"]
    assert len(mock_llm.calls) == 4


def test_long_notes_include_later_material():
    chunks = [StudyChunk(f"Page {i}", i, "Digital logic", f"Lesson {i} explains binary circuits and output line {i}.")
              for i in range(1, 122)]
    selected = revision_sources(chunks)
    assert len(selected) == 14 and selected[-1].page_number > 110
