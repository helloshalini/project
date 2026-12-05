import os
import json
from dotenv import load_dotenv
from google import genai
from google.genai import types
import ingest

load_dotenv()
_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

PROMPT = """You are a fair and encouraging examiner.
Grade each student answer below out of 10.
- Use the SOURCE TEXT and MODEL ANSWER as the reference.
- Do not penalise different wording if the meaning is correct.
- Do not reward statements that are wrong or not supported by the source.
- Write feedback directly to the student (2-3 sentences): what was good, what to improve.
- "missing" lists the key points the student left out (empty list if none).

Return ONLY a JSON list with exactly {n} objects, in the same order:
{{"score": <integer 0-10>, "feedback": "...", "missing": ["...", "..."]}}

{items}
"""


def _format_items(items):
    parts = []
    for i, it in enumerate(items, start=1):
        chunks = ingest.search(it["question"], k=2)
        source = "\n".join(c["text"] for c in chunks)
        parts.append(
            f"### ANSWER {i}\n"
            f"Question: {it['question']}\n"
            f"Model answer: {it['model_answer']}\n"
            f"Source text: {source}\n"
            f"Student answer: {it['student_answer']}\n"
        )
    return "\n".join(parts)


def _valid(res, n):
    if not isinstance(res, list) or len(res) != n:
        return False
    for r in res:
        if not isinstance(r, dict):
            return False
        if not isinstance(r.get("score"), (int, float)) or "feedback" not in r:
            return False
    return True


def grade_batch(items):
    """items: list of dicts with question, model_answer, student_answer.
    Returns a list of dicts: score (0-10), feedback, missing."""
    results = [None] * len(items)
    to_grade, positions = [], []

    for i, it in enumerate(items):
        if not it["student_answer"].strip():
            results[i] = {"score": 0, "feedback": "No answer was given.", "missing": []}
        else:
            to_grade.append(it)
            positions.append(i)

    if to_grade:
        prompt = PROMPT.format(n=len(to_grade), items=_format_items(to_grade))
        config = types.GenerateContentConfig(response_mime_type="application/json")
        graded, last_error = None, None
        for _ in range(3):
            try:
                resp = _client.models.generate_content(
                    model=MODEL, contents=prompt, config=config
                )
                text = resp.text.strip().replace("```json", "").replace("```", "")
                data = json.loads(text)
                if _valid(data, len(to_grade)):
                    graded = data
                    break
                last_error = "The AI returned grades in the wrong shape."
            except Exception as e:
                last_error = str(e)
        if graded is None:
            raise RuntimeError(f"Could not grade answers: {last_error}")

        for pos, g in zip(positions, graded):
            results[pos] = {
                "score": max(0, min(10, int(g["score"]))),
                "feedback": g["feedback"],
                "missing": g.get("missing", []),
            }
    return results