import re
import time
import streamlit as st
import generator
import evaluator
import ingest
import db
import pdf_export
import utils


def _build_test(topic, n_mcq, n_desc, n_case, difficulty, chunks=None):
    """Generate questions and put them in one common list."""
    qs = []
    if n_mcq:
        for q in generator.generate("mcq", topic, n_mcq, difficulty, chunks=chunks):
            qs.append({
                "type": "mcq",
                "question": q["question"],
                "options": q["options"],
                "answer_index": q["answer_index"],
                "explanation": q.get("explanation", ""),
                "source": q.get("source", ""),
            })
    if n_desc:
        for q in generator.generate("descriptive", topic, n_desc, difficulty, chunks=chunks):
            qs.append({
                "type": "descriptive",
                "context": "",
                "question": q["question"],
                "model_answer": q["model_answer"],
                "source": q.get("source", ""),
            })
    if n_case:
        for c in generator.generate("case", topic, n_case, difficulty, chunks=chunks):
            for sub in c["questions"]:
                qs.append({
                    "type": "descriptive",
                    "context": c["scenario"],
                    "question": sub["question"],
                    "model_answer": sub["model_answer"],
                    "source": c.get("source", ""),
                })
    return qs


@st.fragment(run_every=1)
def _timer():
    """Counts down every second without reloading the whole page."""
    test = st.session_state.test
    left = int(test["end_time"] - time.time())
    if left <= 0:
        test["submitted"] = True
        st.rerun()
    m, s = divmod(left, 60)
    st.metric("⏱ Time left", f"{m:02d}:{s:02d}")


def _weak_chunks():
    """Chunks from the pages where the student scored below 60%."""
    chunks = []
    for w in db.weak_sources(5):
        if w["pct"] >= 60:
            continue
        m = re.match(r"^(.*),\s*p\.?\s*(\d+)$", w["source"].strip())
        if m:
            chunks += ingest.get_page_chunks(m.group(1).strip(), int(m.group(2)))
    return chunks[:8]


def _weak_section():
    db.init_db()
    chunks = _weak_chunks()
    if not chunks:
        return
    st.info("🎯 Exam Buddy found weak areas in your past tests.")
    if st.button("Practice my weak topics"):
        with st.spinner("Building a test from your weak areas..."):
            try:
                qs = _build_test("", 5, 2, 0, "medium", chunks=chunks)
            except Exception as e:
                st.error(utils.friendly_error(e))
                return
        st.session_state.test = {
            "questions": qs,
            "answers": {},
            "current": 0,
            "end_time": time.time() + 10 * 60,
            "submitted": False,
            "topic": "Weak topics",
        }
        st.rerun()
    st.divider()


def _setup_screen():
    st.subheader("Create a practice test")
    _weak_section()
    topic = st.text_input("Topic (leave empty for random parts of your notes)")
    c1, c2, c3 = st.columns(3)
    n_mcq = c1.number_input("MCQs", 0, 15, 5)
    n_desc = c2.number_input("Descriptive", 0, 10, 2)
    n_case = c3.number_input("Case-based", 0, 3, 1)
    c4, c5 = st.columns(2)
    difficulty = c4.selectbox("Difficulty", ["easy", "medium", "hard"], index=1)
    minutes = c5.number_input("Time limit (minutes)", 1, 180, 15)

    if st.button("Start test", type="primary"):
        if n_mcq + n_desc + n_case == 0:
            st.warning("Choose at least one question.")
            return
        with st.spinner("Preparing your test..."):
            try:
                qs = _build_test(topic, n_mcq, n_desc, n_case, difficulty)
            except Exception as e:
                st.error(utils.friendly_error(e))
                return
        st.session_state.test = {
            "questions": qs,
            "answers": {},
            "current": 0,
            "end_time": time.time() + minutes * 60,
            "submitted": False,
            "topic": topic.strip() or "Random topics",
        }
        st.rerun()


def _question_screen():
    test = st.session_state.test
    qs = test["questions"]
    i = test["current"]
    q = qs[i]

    _timer()
    answered = sum(1 for a in test["answers"].values() if a not in (None, ""))
    st.progress((i + 1) / len(qs), text=f"Question {i + 1} of {len(qs)}  |  Answered: {answered}")

    if q.get("context"):
        st.info(q["context"])
    st.markdown(f"### Q{i + 1}. {q['question']}")

    saved = test["answers"].get(i)
    if q["type"] == "mcq":
        choice = st.radio(
            "Choose one",
            options=[0, 1, 2, 3],
            format_func=lambda x: f"{'ABCD'[x]}. {q['options'][x]}",
            index=saved,
            key=f"q{i}",
        )
        test["answers"][i] = choice
    else:
        text = st.text_area("Your answer", value=saved or "", height=200, key=f"q{i}")
        test["answers"][i] = text

    c1, c2, c3 = st.columns(3)
    if c1.button("⬅ Previous", disabled=(i == 0)):
        test["current"] -= 1
        st.rerun()
    if c2.button("Next ➡", disabled=(i == len(qs) - 1)):
        test["current"] += 1
        st.rerun()
    if c3.button("Submit test", type="primary"):
        test["submitted"] = True
        st.rerun()

    with st.expander("Jump to question"):
        cols = st.columns(min(len(qs), 10))
        for n in range(len(qs)):
            mark = "✅" if test["answers"].get(n) not in (None, "") else "⬜"
            if cols[n % len(cols)].button(f"{mark}{n + 1}", key=f"jump{n}"):
                test["current"] = n
                st.rerun()


def _grade_once(test):
    """Grade and save the test one time. Returns True when results are ready."""
    if "results" in test:
        return True

    qs = test["questions"]
    desc_idx = [n for n, q in enumerate(qs) if q["type"] == "descriptive"]
    items = [
        {
            "question": qs[n]["question"],
            "model_answer": qs[n]["model_answer"],
            "student_answer": test["answers"].get(n) or "",
        }
        for n in desc_idx
    ]

    try:
        with st.spinner("Grading your answers..."):
            graded = evaluator.grade_batch(items) if items else []
    except Exception as e:
        st.error(utils.friendly_error(e))
        st.button("Retry grading")  # any click reruns and tries again
        return False

    graded_by_idx = dict(zip(desc_idx, graded))
    rows = []
    for n, q in enumerate(qs):
        ans = test["answers"].get(n)
        if q["type"] == "mcq":
            right = q["answer_index"]
            rows.append({
                "qtype": "mcq",
                "question": q["question"],
                "student_answer": f"{'ABCD'[ans]}. {q['options'][ans]}" if ans is not None else "",
                "correct_answer": f"{'ABCD'[right]}. {q['options'][right]}",
                "score": 1 if ans == right else 0,
                "max_score": 1,
                "feedback": q["explanation"],
                "source": q["source"],
            })
        else:
            g = graded_by_idx[n]
            feedback = g["feedback"]
            if g["missing"]:
                feedback += "\n\nMissing points: " + "; ".join(g["missing"])
            rows.append({
                "qtype": "descriptive",
                "question": q["question"],
                "student_answer": ans or "",
                "correct_answer": q["model_answer"],
                "score": g["score"],
                "max_score": 10,
                "feedback": feedback,
                "source": q["source"],
            })

    db.init_db()
    db.save_attempt(test.get("topic", ""), rows)
    test["results"] = rows
    return True


def _result_screen():
    test = st.session_state.test
    qs = test["questions"]
    st.subheader("Test results")

    if not _grade_once(test):
        return
    rows = test["results"]

    percent = sum(r["score"] / r["max_score"] for r in rows) / len(rows) * 100
    mcq = [r for r in rows if r["qtype"] == "mcq"]
    desc = [r for r in rows if r["qtype"] == "descriptive"]

    c1, c2, c3 = st.columns(3)
    c1.metric("Overall", f"{percent:.0f}%")
    if mcq:
        c2.metric("MCQs", f"{sum(r['score'] for r in mcq):.0f} / {len(mcq)}")
    if desc:
        c3.metric("Descriptive", f"{sum(r['score'] for r in desc)} / {10 * len(desc)}")
    st.caption("This attempt has been saved.")

    try:
        pdf = pdf_export.markdown_to_pdf(
            pdf_export.results_to_markdown(test.get("topic", ""), rows),
            "Exam Buddy - Test Report",
        )
        st.download_button(
            "⬇ Download report (PDF)", pdf, "exam_buddy_report.pdf", "application/pdf"
        )
    except Exception as e:
        st.caption(f"PDF export unavailable: {e}")

    for n, (q, r) in enumerate(zip(qs, rows)):
        st.divider()
        if q.get("context"):
            st.info(q["context"])
        st.markdown(f"**Q{n + 1}. {q['question']}**")

        if r["qtype"] == "mcq":
            if not r["student_answer"]:
                st.warning("Not answered")
            elif r["score"] == 1:
                st.success(f"Your answer: {r['student_answer']}  ✅")
            else:
                st.error(f"Your answer: {r['student_answer']}  ❌")
                st.write(f"Correct: **{r['correct_answer']}**")
            st.caption(r["feedback"])
        else:
            st.write("**Your answer:**")
            st.write(r["student_answer"] or "_Not answered_")
            st.markdown(f"**Score: {r['score']} / 10**")
            st.write(r["feedback"])
            with st.expander("Model answer"):
                st.write(r["correct_answer"])
        st.caption(f"Source: {r['source']}")

    if st.button("Take another test"):
        del st.session_state.test
        st.rerun()


def render():
    st.header("Practice test")
    if "test" not in st.session_state:
        _setup_screen()
    elif st.session_state.test["submitted"]:
        _result_screen()
    else:
        _question_screen()