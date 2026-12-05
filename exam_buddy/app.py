import summarizer
import pdf_export
import streamlit as st
import ingest
import rag
import generator
import test_page
import results_page
import utils

st.set_page_config(page_title="Exam Buddy", page_icon="📚")
st.title("📚 Exam Buddy")

page = st.sidebar.radio("Go to", ["Upload", "Ask", "Generate", "Test", "Summaries", "Results"])

if page in ("Ask", "Generate", "Test", "Summaries") and not ingest.list_files():
    st.warning("Please upload and process a document on the Upload page first.")
    st.stop()

# ---------------- Upload page ----------------
if page == "Upload":
    st.header("Upload study materials")
    uploaded = st.file_uploader(
        "Upload PDFs or text notes",
        type=["pdf", "txt"],
        accept_multiple_files=True,
    )

    if st.button("Process files") and uploaded:
        for f in uploaded:
            try:
                with st.spinner(f"Processing {f.name}..."):
                    n = ingest.ingest_file(f.read(), f.name)
            except Exception as e:
                st.error(f"{f.name}: could not be processed ({e})")
                continue
            if n == 0:
                st.warning(f"{f.name}: no text found (maybe a scanned PDF).")
            else:
                st.success(f"{f.name}: {n} chunks added.")

    st.subheader("Your documents")
    files = ingest.list_files()
    if not files:
        st.info("No documents yet.")
    for name in files:
        col1, col2 = st.columns([4, 1])
        col1.write(f"📄 {name}")
        if col2.button("Delete", key=name):
            ingest.delete_file(name)
            st.rerun()

# ---------------- Ask page ----------------
elif page == "Ask":
    st.header("Ask your study material")

    if "chat" not in st.session_state:
        st.session_state.chat = []

    for msg in st.session_state.chat:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("sources"):
                with st.expander("📎 Sources"):
                    for s in msg["sources"]:
                        st.markdown(f"**{s['file']}, p.{s['page']}**")
                        st.caption(s["text"])

    question = st.chat_input("Ask a question from your notes...")
    if question:
        st.session_state.chat.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            with st.spinner("Searching your notes..."):
                try:
                    answer, sources = rag.ask(question)
                except Exception as e:
                    answer, sources = f"⚠️ {utils.friendly_error(e)}", []
            st.markdown(answer)
            if sources:
                with st.expander("📎 Sources"):
                    for s in sources:
                        st.markdown(f"**{s['file']}, p.{s['page']}**")
                        st.caption(s["text"])

        st.session_state.chat.append(
            {"role": "assistant", "content": answer, "sources": sources}
        )

# ---------------- Generate page ----------------
elif page == "Generate":
    st.header("Generate practice questions")

    topic = st.text_input("Topic (leave empty for random parts of your notes)")
    col1, col2, col3 = st.columns(3)
    qtype_label = col1.selectbox("Type", ["MCQ", "Descriptive", "Case-based"])
    n = col2.slider("How many", 1, 10, 5)
    difficulty = col3.selectbox("Difficulty", ["easy", "medium", "hard"], index=1)

    qtype = {"MCQ": "mcq", "Descriptive": "descriptive", "Case-based": "case"}[qtype_label]

    if st.button("Generate", type="primary"):
        with st.spinner("Writing questions..."):
            try:
                st.session_state.questions = generator.generate(qtype, topic, n, difficulty)
                st.session_state.qtype = qtype
            except Exception as e:
                st.error(utils.friendly_error(e))

    questions = st.session_state.get("questions", [])
    shown_type = st.session_state.get("qtype")

    for i, q in enumerate(questions, start=1):
        st.divider()
        if shown_type == "mcq":
            st.markdown(f"**Q{i}. {q['question']}**")
            for letter, opt in zip("ABCD", q["options"]):
                st.write(f"{letter}. {opt}")
            with st.expander("Show answer"):
                right = "ABCD"[q["answer_index"]]
                st.success(f"Answer: {right}. {q['options'][q['answer_index']]}")
                st.write(q.get("explanation", ""))
                st.caption(f"Source: {q.get('source', '')}")
        elif shown_type == "descriptive":
            st.markdown(f"**Q{i}. {q['question']}**")
            with st.expander("Show model answer"):
                st.write(q["model_answer"])
                st.caption(f"Source: {q.get('source', '')}")
        else:  # case-based
            st.markdown(f"**Case {i}**")
            st.info(q["scenario"])
            for j, sub in enumerate(q["questions"], start=1):
                st.markdown(f"**{i}.{j} {sub['question']}**")
                with st.expander("Show model answer"):
                    st.write(sub["model_answer"])
            st.caption(f"Source: {q.get('source', '')}")

# ---------------- Test page ----------------
elif page == "Test":
    test_page.render()

# ---------------- Results page ----------------
elif page == "Results":
    results_page.render()

# ---------------- Summaries page ----------------
elif page == "Summaries":
    st.header("Summaries and PDF export")

    filename = st.selectbox("Document", ingest.list_files())
    pages = ingest.get_file_pages(filename)
    lo, hi = pages[0][0], pages[-1][0]

    c1, c2 = st.columns(2)
    start = c1.number_input("From page", lo, hi, lo)
    end = c2.number_input("To page", lo, hi, min(hi, lo + 9))
    style = st.selectbox("Style", list(summarizer.STYLES))

    if st.button("Summarize", type="primary"):
        if start > end:
            st.warning("'From page' must be smaller than 'To page'.")
        else:
            with st.spinner("Reading and summarizing..."):
                try:
                    st.session_state.summary = {
                        "text": summarizer.summarize(filename, int(start), int(end), style),
                        "title": f"{style}: {filename}, pages {int(start)}-{int(end)}",
                    }
                except Exception as e:
                    st.error(utils.friendly_error(e))

    summary = st.session_state.get("summary")
    if summary:
        st.divider()
        st.markdown(summary["text"])
        try:
            pdf = pdf_export.markdown_to_pdf(summary["text"], summary["title"])
            st.download_button("⬇ Download as PDF", pdf, "exam_buddy_summary.pdf", "application/pdf")
        except Exception as e:
            st.caption(f"PDF export unavailable: {e}")