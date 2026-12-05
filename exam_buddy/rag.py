import os
from dotenv import load_dotenv
from google import genai
import ingest

load_dotenv()
_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# MODEL = "gemini-2.5-flash"  # change here if Google renames or retires the model
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

PROMPT = """You are Exam Buddy, a study assistant.
Answer the student's question using ONLY the context below.
- If the answer is not in the context, say: "I couldn't find this in your uploaded materials."
- Explain clearly and simply, like a good teacher.
- After each fact, add its source tag exactly as given, e.g. [Notes.pdf, p.12].

CONTEXT:
{context}

QUESTION: {question}

ANSWER:"""


def build_context(chunks):
    parts = []
    for c in chunks:
        parts.append(f"[{c['file']}, p.{c['page']}]\n{c['text']}")
    return "\n\n---\n\n".join(parts)


def ask(question: str, k: int = 5):
    """Return (answer_text, source_chunks)."""
    chunks = ingest.search(question, k=k)
    if not chunks:
        return "Please upload some study materials first.", []

    prompt = PROMPT.format(context=build_context(chunks), question=question)
    response = _client.models.generate_content(model=MODEL, contents=prompt)
    return response.text, chunks