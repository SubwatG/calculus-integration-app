import streamlit as st
from utils.math_render import format_math_spacing
from utils.quiz_engine import (
    ACTIVE_QUIZ_QUESTION_COUNT,
    apply_quiz_submission,
    get_question_feedback,
    get_question_hints,
    get_quiz_questions,
    get_review_recommendation,
    group_quiz_results,
    prepare_shuffled_questions,
    resolve_question_topic_label,
    summarize_quiz_concepts,
)
from utils.theme import inject_css, render_hero

QUIZ_OPTIONS = {
    f"[ทั้งหมด] ทำโจทย์ทุกบท ({ACTIVE_QUIZ_QUESTION_COUNT} ข้อ)": "all",
    "[บทที่ 1] ลิมิตและความต่อเนื่อง (10 ข้อ)": "limits",
    "[บทที่ 2] เส้นสัมผัสและอนุพันธ์ (10 ข้อ)": "tangent",
    "[บทที่ 3] การหาปริพันธ์โดยการแทนตัวแปร (10 ข้อ)": "substitution",
    "[บทที่ 4] การหาปริพันธ์ทีละส่วน (10 ข้อ)": "by_parts",
    "[บทที่ 5] พื้นที่ระหว่างเส้นโค้ง (10 ข้อ)": "area_between",
    "[บทที่ 6] ปริพันธ์ไม่ตรงแบบ (10 ข้อ)": "improper_integrals",
}

inject_css()

# Custom Bauhaus styling for Quiz components
st.markdown(
    """
    <style>
    /* Radio options styled as tactile Bauhaus cards */
    div[data-testid="stRadio"] div[role="radiogroup"]:not([aria-orientation="horizontal"]) {
        display: flex !important;
        flex-direction: column !important;
        gap: 12px !important;
        margin-top: 10px !important;
        margin-bottom: 16px !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"]:not([aria-orientation="horizontal"]) > label {
        background-color: #FFFFFF !important;
        border: 2.5px solid #18181B !important;
        border-radius: 14px !important;
        box-shadow: 3.5px 3.5px 0px #18181B !important;
        padding: 14px 18px !important;
        margin: 0 !important;
        cursor: pointer !important;
        transition: all 0.12s ease-out !important;
        width: 100% !important;
        display: flex !important;
        align-items: center !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"]:not([aria-orientation="horizontal"]) > label:hover {
        background-color: #FEF08A !important;
        transform: translate(-1.5px, -1.5px) !important;
        box-shadow: 5px 5px 0px #18181B !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"]:not([aria-orientation="horizontal"]) > label:has(input:checked) {
        background-color: #FEF9C3 !important;
        border: 2.5px solid #18181B !important;
        box-shadow: 4px 4px 0px #18181B !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"]:not([aria-orientation="horizontal"]) > label p {
        font-family: "Mali", "Outfit", sans-serif !important;
        font-size: 1.05rem !important;
        font-weight: 600 !important;
        line-height: 1.5 !important;
        margin: 0 !important;
        color: #18181B !important;
    }
    /* Horizontal radio badges for Topic Selector */
    div[data-testid="stRadio"] div[role="radiogroup"][aria-orientation="horizontal"] {
        gap: 10px !important;
        flex-wrap: wrap !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"][aria-orientation="horizontal"] > label {
        background-color: #FFFFFF !important;
        border: 2px solid #18181B !important;
        border-radius: 999px !important;
        padding: 6px 16px !important;
        box-shadow: 2px 2px 0px #18181B !important;
        transition: all 0.12s ease-out !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"][aria-orientation="horizontal"] > label:hover {
        background-color: #FEF08A !important;
        transform: translate(-1px, -1px) !important;
        box-shadow: 3px 3px 0px #18181B !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"][aria-orientation="horizontal"] > label:has(input:checked) {
        background-color: #BAE6FD !important;
        font-weight: 700 !important;
        box-shadow: 3px 3px 0px #18181B !important;
    }
    /* Question Bauhaus Card typography and inner spacing */
    div.st-key-quiz_question_box,
    div[data-testid="stVerticalBlock"].st-key-quiz_question_box {
        border: none !important;
        box-shadow: none !important;
        padding: 0 !important;
    }
    div.st-key-quiz_question_box p,
    div[data-testid="stVerticalBlock"].st-key-quiz_question_box p {
        font-family: "Mali", "Outfit", sans-serif !important;
        font-size: 1.12rem !important;
        font-weight: 600 !important;
        line-height: 1.6 !important;
        color: #18181B !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "quiz_round" not in st.session_state:
    st.session_state.quiz_round = 0
if "quiz_q_index" not in st.session_state:
    st.session_state.quiz_q_index = 0
if "quiz_score" not in st.session_state:
    st.session_state.quiz_score = 0
if "quiz_user_answers" not in st.session_state:
    st.session_state.quiz_user_answers = {}
if "quiz_revealed" not in st.session_state:
    st.session_state.quiz_revealed = False
if "quiz_show_hint" not in st.session_state:
    st.session_state.quiz_show_hint = False
if "quiz_hint_count" not in st.session_state:
    st.session_state.quiz_hint_count = 0
if "quiz_records" not in st.session_state:
    st.session_state.quiz_records = {}
if "quiz_done" not in st.session_state:
    st.session_state.quiz_done = False
if "quiz_current_choice" not in st.session_state:
    st.session_state.quiz_current_choice = None
if "quiz_attempt_count" not in st.session_state:
    st.session_state.quiz_attempt_count = 0
if "quiz_scored_indices" not in st.session_state:
    st.session_state.quiz_scored_indices = set()
if "quiz_last_wrong_choice" not in st.session_state:
    st.session_state.quiz_last_wrong_choice = None
if "quiz_celebrated_round" not in st.session_state:
    st.session_state.quiz_celebrated_round = None
if "quiz_celebrated_questions" not in st.session_state:
    st.session_state.quiz_celebrated_questions = set()

# self-contained init
if "quiz_scores" not in st.session_state:
    st.session_state.quiz_scores = {}
if "quiz_answers" not in st.session_state:
    st.session_state.quiz_answers = {}
if "quiz_submitted" not in st.session_state:
    st.session_state.quiz_submitted = False


def reset_quiz() -> None:
    st.session_state.quiz_q_index = 0
    st.session_state.quiz_score = 0
    st.session_state.quiz_user_answers = {}
    st.session_state.quiz_revealed = False
    st.session_state.quiz_show_hint = False
    st.session_state.quiz_hint_count = 0
    st.session_state.quiz_records = {}
    st.session_state.quiz_done = False
    st.session_state.quiz_current_choice = None
    st.session_state.quiz_attempt_count = 0
    st.session_state.quiz_scored_indices = set()
    st.session_state.quiz_last_wrong_choice = None
    st.session_state.quiz_celebrated_questions = set()


def init_quiz_session(topic: str) -> None:
    raw = get_quiz_questions(topic)
    st.session_state.quiz_questions = prepare_shuffled_questions(raw, shuffle_q_order=True)
    st.session_state.quiz_active_topic = topic
    st.session_state.quiz_total_count = len(st.session_state.quiz_questions)
    st.session_state.quiz_round = st.session_state.get("quiz_round", 0) + 1
    reset_quiz()


def _finalize_quiz_session(topic: str, total_questions: int) -> None:
    """Persist completed quiz result in session state with latest-order semantics."""
    st.session_state.quiz_done = True
    st.session_state.quiz_scores.pop(topic, None)
    st.session_state.quiz_scores[topic] = {
        "score": st.session_state.quiz_score,
        "total": total_questions,
        "concepts": summarize_quiz_concepts(
            st.session_state.quiz_questions,
            st.session_state.quiz_user_answers,
            st.session_state.quiz_records,
        ),
    }
    st.session_state.quiz_answers[topic] = st.session_state.quiz_user_answers
    st.session_state.quiz_submitted = True


render_hero("แบบทดสอบความเข้าใจ", "ตอบคำถามเพื่อทดสอบและทบทวนความเข้าใจ พร้อมระบบคำแนะนำและสะสมคะแนน")

st.markdown("### เลือกชุดข้อสอบ")
selected_topic_name = st.radio(
    "คลิกเลือกชุดข้อสอบที่ต้องการทำ:",
    list(QUIZ_OPTIONS.keys()),
    index=0,
    horizontal=True,
    key="quiz_topic_selector_main",
)
QUIZ_TOPIC = QUIZ_OPTIONS[selected_topic_name]

col_topic_info, col_topic_btn = st.columns([3, 1])
with col_topic_info:
    st.caption("ระบบสุ่มลำดับตัวเลือก (A, B, C, D) และสุ่มลำดับโจทย์แบบไดนามิกทุกรอบ")
with col_topic_btn:
    if st.button("สุ่มรอบใหม่", icon=":material/casino:", key="btn_reshuffle_now", width="stretch"):
        init_quiz_session(QUIZ_TOPIC)
        st.rerun()

if (
    "quiz_questions" not in st.session_state
    or st.session_state.get("quiz_active_topic") != QUIZ_TOPIC
):
    init_quiz_session(QUIZ_TOPIC)

questions = st.session_state.quiz_questions


if st.session_state.quiz_done:
    final_score = st.session_state.quiz_score
    total_q = len(questions)
    percentage = (final_score / total_q * 100) if total_q > 0 else 0

    st.markdown("### สรุปผลการทดสอบ")

    col_sc1, col_sc2 = st.columns(2)
    with col_sc1:
        st.metric("คะแนนสะสมของคุณ", f"{final_score} / {total_q}")
    with col_sc2:
        st.metric("คิดเป็นร้อยละ", f"{percentage:.1f}%")

    st.progress(final_score / total_q if total_q > 0 else 0)

    if percentage >= 80:
        current_round = st.session_state.get("quiz_round", 0)
        if st.session_state.quiz_celebrated_round != current_round:
            st.balloons()
            st.session_state.quiz_celebrated_round = current_round
        st.markdown(
            f"""
            <div class="celebration-bounce-card" style="
                background: linear-gradient(135deg, #FEF08A 0%, #FBCFE8 50%, #BAE6FD 100%);
                border: 3px solid #18181B;
                border-radius: 16px;
                padding: 20px 24px;
                box-shadow: 4.5px 4.5px 0px #18181B;
                text-align: center;
                margin-top: 12px;
                margin-bottom: 20px;
            ">
                <h3 style="font-family: 'Fredoka', 'Mali', sans-serif; font-size: 1.45rem; font-weight: 700; color: #18181B; margin: 0 0 6px 0;">
                    สุดยอดมาก! ผ่านการทดสอบระดับยอดเยี่ยม
                </h3>
                <p style="font-family: 'Mali', sans-serif; font-size: 1.05rem; font-weight: 600; color: #18181B; margin: 0;">
                    มีความเข้าใจแนวคิดแคลคูลัสอย่างแม่นยำ พร้อมลุยบทเรียนต่อไปได้เลย!
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif percentage >= 50:
        st.info("ผลการประเมิน: ระดับผ่านเกณฑ์ มีความเข้าใจพื้นฐานที่ดี สามารถทบทวนเพิ่มเติมในหัวข้อที่ตอบผิดได้จากหน้าบทเรียน")
    else:
        st.warning(get_review_recommendation(QUIZ_TOPIC))

    st.divider()
    st.markdown("### สรุปตามแนวคิด")
    st.caption(
        "แยกผลเป็นตอบถูกครั้งแรก ตอบถูกหลังลองใหม่ ใช้คำใบ้ และขอดูเฉลย "
        "การใช้คำใบ้ไม่หักคะแนน"
    )
    saved_answers = st.session_state.quiz_user_answers
    concept_rows = summarize_quiz_concepts(
        questions,
        saved_answers,
        st.session_state.get("quiz_records", {}),
    )
    for row in concept_rows:
        st.markdown(
            f"**{row['concept']}** ({row['topic_label']}): "
            f"ถูกต้อง {row['correct']} / {row['total']} ข้อ "
            f"(ครั้งแรก {row['first_try']}, ลองใหม่ {row['retry']}, "
            f"ใช้คำใบ้ {row['used_hints']}, ขอดูเฉลย {row['revealed']})"
        )
        if row["needs_review"]:
            st.warning(row["recommendation"])
        else:
            st.caption(row["recommendation"])

    st.divider()
    st.markdown("### สรุปคำตอบและคำอธิบายรายข้อ")
    st.caption(
        "แยกตามสามหมวดหลัก และแยกข้อที่ตอบผิดออกจากข้อที่ยังไม่ได้ตอบ "
        "คำตอบที่ยังไม่ได้ตอบจะไม่ถูกนับเป็นข้อผิด"
    )

    status_labels = {
        "correct": "[ถูกต้อง]",
        "incorrect": "[ยังไม่ถูก]",
        "unanswered": "[ยังไม่ได้ตอบ]",
    }
    for group in group_quiz_results(questions, saved_answers):
        st.markdown(
            f"#### {group['label']} "
            f"(ตอบถูก {group['correct']} / {group['total']} ข้อ, "
            f"ตอบผิด {group['incorrect']} ข้อ, ยังไม่ได้ตอบ {group['unanswered']} ข้อ)"
        )
        for item in group["items"]:
            idx = item["index"]
            q = questions[idx]
            user_ans = saved_answers.get(idx, "ไม่ได้ตอบ")
            status_symbol = status_labels[item["status"]]

            with st.expander(f"ข้อ {idx + 1}: {status_symbol}", expanded=False):
                st.markdown(f"**คำถาม:**\n\n{format_math_spacing(q['question'])}")
                st.markdown(f"**คำตอบของคุณ:** {format_math_spacing(user_ans)}")
                st.markdown(f"**คำตอบที่ถูกต้อง:** {format_math_spacing(q['answer'])}")
                st.info(f"**คำอธิบาย:**\n\n{format_math_spacing(q['explanation'])}")

    st.write("")
    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        if st.button("ทำแบบทดสอบอีกครั้ง (สุ่มตัวเลือกใหม่)", key="btn_quiz_restart", width="stretch"):
            init_quiz_session(QUIZ_TOPIC)
            st.rerun()
    with col_btn2:
        if st.button("กลับสู่หน้าหลัก", key="btn_quiz_home", width="stretch"):
            st.switch_page("pages/home.py")
else:
    q_idx = st.session_state.quiz_q_index
    if q_idx >= len(questions):
        _finalize_quiz_session(QUIZ_TOPIC, len(questions))
        st.rerun()
    else:
        q = questions[q_idx]
        choice_prefixes = ["A", "B", "C", "D"]
        revealed = st.session_state.quiz_revealed
        show_hint = st.session_state.quiz_show_hint
        current_choice = st.session_state.quiz_current_choice
        topic_name = resolve_question_topic_label(QUIZ_TOPIC, q)

        # Top Bauhaus Status Header
        st.markdown(
            f"""
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; flex-wrap: wrap; gap: 8px;">
                <div style="display: inline-flex; align-items: center; gap: 8px;">
                    <span style="background-color: #FEF08A; border: 2px solid #18181B; border-radius: 999px; padding: 4px 14px; font-weight: 700; font-size: 14px; font-family: 'Mali', 'Outfit', sans-serif; box-shadow: 2px 2px 0px #18181B;">
                        ข้อที่ {q_idx + 1} / {len(questions)}
                    </span>
                    <span style="background-color: #E0E7FF; border: 2px solid #18181B; border-radius: 999px; padding: 4px 14px; font-weight: 600; font-size: 13px; font-family: 'Mali', 'Outfit', sans-serif; box-shadow: 2px 2px 0px #18181B;">
                        {topic_name}
                    </span>
                </div>
                <span style="background-color: #BAE6FD; border: 2px solid #18181B; border-radius: 999px; padding: 4px 14px; font-weight: 700; font-size: 14px; font-family: 'Mali', 'Outfit', sans-serif; box-shadow: 2px 2px 0px #18181B; display: inline-flex; align-items: center;">
                    คะแนนสะสม: {st.session_state.quiz_score} คะแนน
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.progress((q_idx + 1) / len(questions))

        # Question Bauhaus Card
        with st.container(border=True, key="quiz_question_box"):
            st.markdown(
                f"""
                <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; border-bottom: 2px dashed #E4E4E7; padding-bottom: 8px;">
                    <div style="display: inline-flex; align-items: center; gap: 8px;">
                        <span style="background-color: #F43F5E; color: #FFFFFF; border: 1.5px solid #18181B; border-radius: 6px; padding: 2px 8px; font-size: 12px; font-weight: 800; box-shadow: 1.5px 1.5px 0px #18181B;">คำถามทดสอบ</span>
                        <span style="font-size: 13px; font-weight: 700; color: #4B5563;">คำถามข้อที่ {q_idx + 1}</span>
                    </div>
                    <span style="font-size: 12px; font-weight: 700; color: #71717A; background-color: #F4F4F5; border: 1.5px solid #18181B; border-radius: 6px; padding: 2px 8px;">
                        1 คะแนน
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.markdown(f"**{format_math_spacing(q['question'])}**")

        correct_idx = q["choices"].index(q["answer"]) if q["answer"] in q["choices"] else 0
        correct_prefix = choice_prefixes[correct_idx]
        hints = get_question_hints(q)
        hint_count = min(int(st.session_state.quiz_hint_count), len(hints))

        if not revealed:
            last_wrong = st.session_state.get("quiz_last_wrong_choice")
            if last_wrong is not None:
                wrong_msg = (
                    "ยังไม่ถูกต้อง ลองเลือกคำตอบใหม่อีกครั้ง "
                    "หรือกด 'ขอคำใบ้' หรือ 'ขอดูเฉลยและวิธีทำ'"
                )
                feedback = get_question_feedback(q)
                if last_wrong in q["choices"]:
                    wrong_idx = q["choices"].index(last_wrong)
                    if wrong_idx < len(feedback) and feedback[wrong_idx].strip():
                        wrong_msg = (
                            f"ยังไม่ถูกต้อง {format_math_spacing(feedback[wrong_idx])} "
                            "ลองเลือกคำตอบใหม่อีกครั้ง"
                        )
                st.error(wrong_msg)

            if show_hint and hint_count > 0:
                hint_blocks = "\n\n".join(
                    f"**คำใบ้ที่ {i + 1}:** {format_math_spacing(hints[i])}"
                    for i in range(hint_count)
                )
                st.warning(
                    f"{hint_blocks}\n\n"
                    "*สามารถสลับไปทดลองในเครื่องคิดเลข SymPy หรือตัวจำลองกราฟในแอปเพื่อหาคำตอบได้*"
                )

            round_id = st.session_state.get("quiz_round", 0)
            selected_idx = st.radio(
                "เลือกคำตอบที่ถูกต้อง:",
                options=list(range(len(q["choices"]))),
                format_func=lambda i: f"**{choice_prefixes[i]}.** {format_math_spacing(q['choices'][i])}",
                index=None,
                key=f"radio_choice_{round_id}_{q_idx}_{st.session_state.quiz_attempt_count}",
            )

            st.write("")
            col_act1, col_act2, col_act3 = st.columns([1, 1, 1])
            with col_act1:
                can_submit = selected_idx is not None
                if st.button(
                    "ตรวจคำตอบ",
                    type="primary",
                    disabled=not can_submit,
                    width="stretch",
                    key=f"btn_submit_{q_idx}",
                ):
                    previous_attempts = st.session_state.quiz_attempt_count
                    chosen = q["choices"][selected_idx]
                    st.session_state.quiz_current_choice = chosen
                    outcome = apply_quiz_submission(
                        q_idx=q_idx,
                        chosen=chosen,
                        correct_answer=q["answer"],
                        score=st.session_state.quiz_score,
                        scored_indices=st.session_state.get("quiz_scored_indices", set()),
                        user_answers=st.session_state.quiz_user_answers,
                        attempt_count=previous_attempts,
                        already_revealed=st.session_state.quiz_revealed,
                    )
                    st.session_state.quiz_score = outcome["score"]
                    st.session_state.quiz_scored_indices = outcome["scored_indices"]
                    st.session_state.quiz_user_answers = outcome["user_answers"]
                    st.session_state.quiz_revealed = outcome["revealed"]
                    st.session_state.quiz_attempt_count = outcome["attempt_count"]
                    st.session_state.quiz_last_wrong_choice = outcome["last_wrong_choice"]

                    record = dict(st.session_state.quiz_records.get(q_idx, {}))
                    record["attempts"] = outcome["attempt_count"]
                    record["hints_used"] = max(
                        int(record.get("hints_used", 0)),
                        int(st.session_state.quiz_hint_count),
                    )
                    record["revealed"] = False
                    if outcome["is_correct"]:
                        record["outcome"] = "first" if previous_attempts == 0 else "retry"
                    else:
                        record["outcome"] = "incorrect"
                    st.session_state.quiz_records[q_idx] = record

                    if outcome["is_correct"]:
                        st.session_state.quiz_show_hint = False
                    st.rerun()

            with col_act2:
                all_hints_shown = (not hints) or hint_count >= len(hints)
                if st.button(
                    "ขอคำใบ้",
                    disabled=all_hints_shown,
                    width="stretch",
                    key=f"btn_show_hint_{q_idx}",
                ):
                    st.session_state.quiz_hint_count = hint_count + 1
                    st.session_state.quiz_show_hint = True
                    record = dict(st.session_state.quiz_records.get(q_idx, {}))
                    record["hints_used"] = max(
                        int(record.get("hints_used", 0)),
                        int(st.session_state.quiz_hint_count),
                    )
                    st.session_state.quiz_records[q_idx] = record
                    st.rerun()

            with col_act3:
                if st.button(
                    "ขอดูเฉลยและวิธีทำ",
                    width="stretch",
                    key=f"btn_force_reveal_{q_idx}",
                ):
                    st.session_state.quiz_current_choice = None
                    st.session_state.quiz_revealed = True
                    st.session_state.quiz_show_hint = False
                    st.session_state.quiz_last_wrong_choice = None
                    record = dict(st.session_state.quiz_records.get(q_idx, {}))
                    record["hints_used"] = max(
                        int(record.get("hints_used", 0)),
                        int(st.session_state.quiz_hint_count),
                    )
                    record["revealed"] = True
                    record["outcome"] = "revealed"
                    st.session_state.quiz_records[q_idx] = record
                    st.rerun()

        else:
            if current_choice == q["answer"]:
                celebration_sig = (st.session_state.get("quiz_round", 0), q_idx)
                if celebration_sig not in st.session_state.quiz_celebrated_questions:
                    st.balloons()
                    st.session_state.quiz_celebrated_questions.add(celebration_sig)
                st.markdown(
                    """
                    <div class="celebration-bounce-card" style="
                        background: linear-gradient(135deg, #DCFCE7 0%, #FEF08A 100%);
                        border: 2.5px solid #18181B;
                        border-radius: 14px;
                        padding: 14px 18px;
                        box-shadow: 3.5px 3.5px 0px #18181B;
                        margin-bottom: 16px;
                    ">
                        <div>
                            <div style="font-family: 'Fredoka', 'Mali', sans-serif; font-size: 1.12rem; font-weight: 700; color: #166534;">
                                ถูกต้องยอดเยี่ยม! +1 คะแนน
                            </div>
                            <div style="font-family: 'Mali', sans-serif; font-size: 0.9rem; color: #15803D; font-weight: 600;">
                                เข้าใจแนวคิดแม่นยำมาก เก่งมากครับ!
                            </div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            elif current_choice is None:
                st.info(f"**แสดงเฉลยและวิธีทำ** (คำตอบที่ถูกต้องคือ: ข้อ **{correct_prefix}**)")
            else:
                st.error(f"**ยังไม่ถูกต้อง** (คำตอบที่ถูกต้องคือ: ข้อ **{correct_prefix}**)")

            st.markdown("##### ตัวเลือกทั้งหมด:")
            for i, choice_text in enumerate(q["choices"]):
                prefix = choice_prefixes[i]
                formatted = format_math_spacing(choice_text)
                if choice_text == q["answer"]:
                    st.success(f"**[{prefix}]** {formatted} &nbsp; *(คำตอบที่ถูกต้อง)*")
                elif choice_text == current_choice:
                    st.error(f"**[{prefix}]** {formatted} &nbsp; *(คำตอบที่คุณเลือก)*")
                else:
                    st.markdown(f"- **[{prefix}]** {formatted}")

            st.info(f"**[คำอธิบายอย่างละเอียด]**\n\n{format_math_spacing(q['explanation'])}")

            st.write("")
            if st.button("ข้อถัดไป", icon=":material/arrow_forward:", type="primary", width="stretch", key=f"btn_next_q_{q_idx}"):
                if q_idx + 1 < len(questions):
                    st.session_state.quiz_q_index += 1
                    st.session_state.quiz_revealed = False
                    st.session_state.quiz_show_hint = False
                    st.session_state.quiz_hint_count = 0
                    st.session_state.quiz_current_choice = None
                    st.session_state.quiz_attempt_count = 0
                    st.session_state.quiz_last_wrong_choice = None
                else:
                    _finalize_quiz_session(QUIZ_TOPIC, len(questions))
                st.rerun()
