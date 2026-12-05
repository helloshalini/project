import pandas as pd
import streamlit as st
import db


def render():
    st.header("Your results")
    db.init_db()
    attempts = db.get_attempts()

    if not attempts:
        st.info("No tests taken yet. Take a practice test and your progress will appear here.")
        return

    df = pd.DataFrame(attempts)
    df["Test"] = range(1, len(df) + 1)

    c1, c2, c3 = st.columns(3)
    c1.metric("Tests taken", len(df))
    c2.metric("Average score", f"{df['percent'].mean():.0f}%")
    c3.metric("Best score", f"{df['percent'].max():.0f}%")

    st.subheader("Progress over time")
    st.line_chart(df.set_index("Test")["percent"])

    st.subheader("Weak areas")
    weak = [w for w in db.weak_sources() if w["pct"] < 60]
    if not weak:
        st.success("No weak areas found. Keep practising!")
    else:
        st.caption("Parts of your notes where you scored below 60%. Revise these first.")
        for w in weak:
            st.markdown(f"🔻 **{w['source']}**: {w['pct']:.0f}% average over {w['n']} question(s)")
            st.progress(int(w["pct"]) / 100)

    st.subheader("Test history")
    for a in reversed(attempts):
        label = f"{a['taken_at']} | {a['topic'] or 'Random topics'} | {a['percent']:.0f}%"
        with st.expander(label):
            for r in db.get_attempt_answers(a["id"]):
                st.markdown(f"**{r['question']}**")
                st.write(f"Your answer: {r['student_answer'] or '_Not answered_'}")
                st.write(f"Score: {r['score']:.0f} / {r['max_score']:.0f}")
                if r["qtype"] == "descriptive":
                    st.caption(r["feedback"])
                st.divider()

    st.divider()
    if st.checkbox("I want to delete all my test history"):
        if st.button("Delete history", type="primary"):
            db.clear_history()
            st.rerun()