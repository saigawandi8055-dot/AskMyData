"""Optional live tutor checkpoint evaluation against local running backend.

This is a lexical checkpoint test, not a substitute for human factual review.
No API credentials are read or printed by this script. Basic results are not
counted as live model responses. Uses an original synthetic notes fixture.
"""
import json
import os
import time
from pathlib import Path

import httpx

def main():
    fixture = json.loads(Path(__file__).with_name("tutor_cases.json").read_text(encoding="utf-8"))
    base = os.getenv("ASKMYDATA_EVAL_URL", "http://localhost:8000/api/v1")
    with httpx.Client(base_url=base, timeout=40, trust_env=False) as c:
        up = c.post("/study/upload", data={"pasted_text": fixture["document"], "title": "Tutor evaluation"})
        up.raise_for_status()
        doc = up.json()["id"]
        history = []
        results = []
        try:
            for case in fixture["cases"]:
                start = time.monotonic()
                question = case["question"]
                r = c.post(f"/study/{doc}/chat", json={"message": question, "history": history if case.get("followup") else [], "regenerate": True})
                r.raise_for_status()
                result = r.json()
                answer = result["answer"]
                history = (history if case.get("followup") else []) + [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]
                if result.get("basic_mode"):
                    print("Live evaluation blocked: backend returned Basic mode. No live accuracy claimed.")
                    return 1
                matched = [term for term in case["expected"] if term.casefold() in answer.casefold()]
                results.append({"question": question, "matched": matched, "expected": case["expected"], "latency_seconds": round(time.monotonic()-start, 3), "answer": answer, "citations": result.get("citations", [])})
            out = Path(__file__).with_name("results") / "tutor_live_local.json"
            out.parent.mkdir(exist_ok=True)
            out.write_text(json.dumps({"note": "Lexical checkpoint presence only. Review answers and source support manually.", "results": results}, indent=2), encoding="utf-8")
            print(f"Completed {len(results)} live answers; review {out} for factual correctness. Do not treat keyword presence as accuracy.")
            return 0
        finally:
            c.delete(f"/study/{doc}")

if __name__ == "__main__":
    raise SystemExit(main())
