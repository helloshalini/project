# 📚 Exam Buddy

An AI study assistant. Upload your notes or PDFs and Exam Buddy answers questions
with citations, generates practice questions, runs timed tests, gives feedback,
tracks your weak topics and creates summaries.

## Features
1. Answer questions from uploaded materials (RAG)
2. Generate MCQs and descriptive questions
3. Create case-based questions
4. Explain answers with citations (file name and page number)
5. Timed practice tests
6. AI evaluation and feedback, with progress tracking and weak-area detection
7. Practice my weak topics: builds a test from the pages where you scored below 60%
8. Summaries (short summary, detailed notes, key terms) with PDF export
9. Download a PDF report of any completed test

## Tech stack
Python, Streamlit, PyMuPDF, LangChain text splitters, sentence-transformers,
ChromaDB, Google Gemini, SQLite

## How it works
Upload → extract text with page numbers → chunk → embed → store in ChromaDB.
Each question retrieves the top chunks, and Gemini answers only from them.
Test results are saved in SQLite, which is used to find weak topics.

## Setup
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
Create a `.env` file (no spaces, no quotes):
```
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=your_model_name_here
```
Run:
```bash
streamlit run app.py
```

## Project structure
- `app.py`: main app and pages (Upload, Ask, Generate, Test, Summaries, Results)
- `ingest.py`: reading, chunking, embedding, search
- `rag.py`: Q&A with citations
- `generator.py`: MCQ, descriptive and case questions
- `test_page.py`: timed practice test, grading and weak-topic practice
- `evaluator.py`: AI grading of descriptive answers
- `db.py`: SQLite results
- `results_page.py`: progress and weak areas
- `summarizer.py`: summaries for a page range
- `pdf_export.py`: PDF export for summaries and test reports
- `utils.py`: friendly error messages

## Limitations
- Scanned PDFs (images) are not supported yet (OCR is a future improvement)
- AI grading is an estimate
- The free Gemini API has rate limits
- Summaries work on about 30 pages at a time