import os
import json
from dotenv import load_dotenv
from google import genai
from google.genai import types
import ingest

load_dotenv()
_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

RULES = """Use ONLY the context below. Do not invent facts.
Difficulty: {difficulty}.
Return ONLY valid JSON, with no extra text and no markdown fences.

CONTEXT:
{context}
"""

PROMPTS = {
    "mcq": """Create {n} multiple-choice questions.
JSON format: a list of objects like
{{"question": "...", "options": ["...", "...", "...", "..."],
  "answer_index": 0, "explanation": "...", "source": "file.pdf, p.3"}}
Exactly 4 options. answer_index is 0 to 3.
""",
    "descriptive": """Create {n} descriptive (long-answer) questions.
JSON format: a list of objects like
{{"question": "...", "model_answer": "...", "marks": 10,
  "source": "file.pdf, p.3"}}
""",
    "case": """Create {n} case-based question(s). Each has a short real-life
scenario based on the context, followed by 2 or 3 questions on it.
JSON format: a list of objects like
{{"scenario": "...",
  "questions": [{{"question": "...", "model_answer": "..."}}],
  "source": "file.pdf, p.3"}}
""",
}


def _get_context(topic: str, chunks=None):
    if chunks is None:
        if topic.strip():
            chunks = ingest.search(topic, k=6)
        else:
            chunks = ingest.sample_chunks(6)
    return "\n\n---\n\n".join(
        f"[{c['file']}, p.{c['page']}]\n{c['text']}" for c in chunks
    )


def _valid(qtype, items):
    if not isinstance(items, list) or not items:
        return False
    for q in items:
        if not isinstance(q, dict):
            return False
        if qtype == "mcq":
            if len(q.get("options", [])) != 4 or q.get("answer_index") not in (0, 1, 2, 3):
                return False
        elif qtype == "descriptive":
            if "question" not in q or "model_answer" not in q:
                return False
        elif qtype == "case":
            if "scenario" not in q or not q.get("questions"):
                return False
    return True


def generate(qtype: str, topic: str, n: int, difficulty: str, chunks=None):
    """Return a list of question dicts. Retries up to 3 times if the JSON is bad."""
    context = _get_context(topic, chunks)
    if not context.strip():
        raise ValueError("No study material found. Upload a file first.")

    prompt = (
        RULES.format(difficulty=difficulty, context=context)
        + "\n"
        + PROMPTS[qtype].format(n=n)
    )
    config = types.GenerateContentConfig(response_mime_type="application/json")

    last_error = None
    for _ in range(3):
        try:
            resp = _client.models.generate_content(
                model=MODEL, contents=prompt, config=config
            )
            text = resp.text.strip().replace("```json", "").replace("```", "")
            items = json.loads(text)
            if _valid(qtype, items):
                return items
            last_error = "The AI returned questions in the wrong shape."
        except Exception as e:
            last_error = str(e)
    raise RuntimeError(f"Could not generate questions: {last_error}")