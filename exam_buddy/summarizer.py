import os
from dotenv import load_dotenv
from google import genai
import ingest

load_dotenv()
_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

MAX_CHARS = 15000   # text sent per Gemini call
MAX_PARTS = 6       # keeps us inside the free limit (about 30 pages)

STYLES = {
    "Short summary": "Write a short summary of about 150 to 250 words covering the main ideas.",
    "Detailed study notes": "Write detailed exam-oriented study notes with clear ## headings and bullet points.",
    "Key terms and definitions": "List the important terms and definitions as a glossary, one bullet per term.",
}

PROMPT = """You are Exam Buddy, a study assistant.
{style}
Rules:
- Use ONLY the text below. Do not add outside facts.
- Write in Markdown (## headings, bullet lists). No emojis.
- Add source tags like [Notes.pdf, p.12] at the end of the points they come from.

TEXT:
{text}
"""

MERGE_PROMPT = """Below are partial notes from different parts of one document.
Combine them into one clean, well-organised result. {style}
Keep the source tags. Remove repetition. Markdown only, no emojis.

PARTIAL NOTES:
{text}
"""


def _ask(prompt: str) -> str:
    return _client.models.generate_content(model=MODEL, contents=prompt).text


def summarize(filename: str, start: int, end: int, style: str) -> str:
    pages = ingest.get_file_pages(filename, start, end)
    if not pages:
        raise ValueError("No text found in that page range.")

    parts, current = [], ""
    for page, text in pages:
        block = f"[{filename}, p.{page}]\n{text}\n\n"
        if current and len(current) + len(block) > MAX_CHARS:
            parts.append(current)
            current = ""
        current += block
    if current:
        parts.append(current)

    if len(parts) > MAX_PARTS:
        raise ValueError("That range is too long. Choose fewer pages (about 30 at a time).")

    notes = [_ask(PROMPT.format(style=STYLES[style], text=p)) for p in parts]
    if len(notes) == 1:
        return notes[0]
    return _ask(MERGE_PROMPT.format(style=STYLES[style], text="\n\n=====\n\n".join(notes)))