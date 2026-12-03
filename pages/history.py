import streamlit as st
from utils.quiz_engine import (
    ACTIVE_QUIZ_QUESTION_COUNT,
    ACTIVE_QUIZ_TOPIC_COUNT,
    summarize_quiz_scores,
)
from utils.theme import render_hero

render_hero(
    "ประวัติคะแนนและการเรียนรู้ (Learning History)",
    "บันทึกผลคะแนนแบบทดสอบและสถิติการเรียนรู้ในเซสชันปัจจุบัน",
)

quiz_scores = st.session_state.get("quiz_scores", {})
summary = summarize_quiz_scores(quiz_scores)

if not summary["rows"]:
    st.markdown(
        f"""
        <div style="background-color: #FFFFFF; border: 2.5px dashed #18181B; border-radius: 14px; padding: 24px; text-align: center; box-shadow: 4px 4px 0px #18181B; margin: 16px 0 24px 0;">
            <div style="margin-bottom: 8px;"><span class="material-symbols-rounded" style="font-size: 42px; color: #F59E0B;">lightbulb</span></div>
            <h4 style="font-family: 'Fredoka', 'Mali', sans-serif; font-size: 1.15rem; color: #18181B; margin: 0 0 6px 0;">
                ยังไม่มีบันทึกคะแนนในเซสชันนี้
            </h4>
            <p style="font-family: 'Mali', sans-serif; font-size: 0.95rem; color: #4B5563; margin: 0 0 16px 0;">
                ไปลองฝึกทำแบบทดสอบความเข้าใจ {ACTIVE_QUIZ_QUESTION_COUNT} ข้อ ครอบคลุม {ACTIVE_QUIZ_TOPIC_COUNT} บทเรียน พร้อมระบบคำใบ้และสุ่มตัวเลือกกันเลย!
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("เริ่มทำแบบทดสอบความเข้าใจ", icon=":material/quiz:", type="primary", use_container_width=True):
        st.switch_page("pages/quiz.py")
else:
    table_data = [
        {
            "หัวข้อแบบทดสอบ": row["label"],
            "คะแนนที่ได้": row["score"],
            "คะแนนเต็ม": row["total"],
            "คิดเป็นร้อยละ (%)": f"{row['pct']:.1f}%",
        }
        for row in summary["rows"]
    ]

    mcol1, mcol2, mcol3 = st.columns(3)
    with mcol1:
        st.metric("คะแนนสะสมรวม", f"{summary['total_correct']} / {summary['total_questions']}")
    with mcol2:
        st.metric("ความแม่นยำเฉลี่ย", f"{summary['overall_pct']:.1f}%")
    with mcol3:
        st.metric("จำนวนหมวดที่ทำแล้ว", f"{summary['topics_completed']} หมวด")

    st.write("")
    if table_data:
        st.table(table_data)

    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        if st.button("ทำแบบทดสอบเพิ่ม", icon=":material/quiz:", type="primary", use_container_width=True):
            st.switch_page("pages/quiz.py")
    with col_btn2:
        if st.button("กลับสู่หน้าหลัก", icon=":material/home:", use_container_width=True):
            st.switch_page("pages/home.py")
