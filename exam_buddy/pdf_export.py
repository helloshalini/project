import io
import html
import fitz  # PyMuPDF
import markdown

CSS = """
body { font-family: sans-serif; font-size: 11pt; line-height: 1.4; }
h1 { font-size: 20pt; color: #1f3a5f; }
h2 { font-size: 15pt; color: #1f3a5f; }
h3 { font-size: 12pt; }
"""


def markdown_to_pdf(md_text: str, title: str) -> bytes:
    """Convert Markdown text to PDF bytes (A4, multi-page)."""
    body = markdown.markdown(md_text, extensions=["extra"])
    story = fitz.Story(html=f"<h1>{html.escape(title)}</h1>{body}", user_css=CSS)

    buffer = io.BytesIO()
    writer = fitz.DocumentWriter(buffer)
    page_rect = fitz.paper_rect("a4")
    content_rect = page_rect + (50, 50, -50, -50)

    more = True
    while more:
        device = writer.begin_page(page_rect)
        more, _ = story.place(content_rect)
        story.draw(device)
        writer.end_page()
    writer.close()
    return buffer.getvalue()


def results_to_markdown(topic: str, rows) -> str:
    """Turn graded test rows into a Markdown report."""
    percent = sum(r["score"] / r["max_score"] for r in rows) / len(rows) * 100
    blocks = [
        f"**Topic:** {html.escape(topic or 'Random topics')}",
        f"**Overall score:** {percent:.0f}%",
    ]
    for n, r in enumerate(rows, start=1):
        blocks.append(f"## Q{n}. {html.escape(r['question'])}")
        blocks.append(f"**Your answer:** {html.escape(r['student_answer'] or 'Not answered')}")
        blocks.append(f"**Score:** {r['score']:.0f} / {r['max_score']:.0f}")
        label = "Correct answer" if r["qtype"] == "mcq" else "Model answer"
        blocks.append(f"**{label}:** {html.escape(r['correct_answer'])}")
        blocks.append(f"**Feedback:** {html.escape(r['feedback'])}")
        blocks.append(f"*Source: {html.escape(r['source'])}*")
    return "\n\n".join(blocks)