from pathlib import Path
from streamlit.testing.v1 import AppTest

PAGES_DIR = Path(__file__).resolve().parent.parent / "pages"
QUIZ_PAGE = str(PAGES_DIR / "quiz.py")


def test_quiz_page_initial_render():
    at = AppTest.from_file(QUIZ_PAGE)
    at.run(timeout=5)
    assert not at.exception
    assert at.session_state.quiz_q_index == 0
    assert at.session_state.quiz_score == 0


def test_quiz_reshuffle():
    at = AppTest.from_file(QUIZ_PAGE)
    at.run(timeout=5)
    assert not at.exception

    btn_reshuffle = at.button(key="btn_reshuffle_now")
    assert btn_reshuffle is not None
    btn_reshuffle.click().run(timeout=5)
    assert not at.exception
    assert at.session_state.quiz_round >= 1


def test_quiz_answer_and_hint_progression():
    at = AppTest.from_file(QUIZ_PAGE)
    at.run(timeout=5)
    assert not at.exception

    # Select topic radio
    topic_radio = at.radio(key="quiz_topic_selector_main")
    assert topic_radio is not None
    assert len(topic_radio.options) >= 1

    # Radio choice key for the question: radio_choice_{round}_{q_idx}_{attempt}
    r_key = f"radio_choice_{at.session_state.quiz_round}_{at.session_state.quiz_q_index}_{at.session_state.quiz_attempt_count}"
    choice_radio = at.radio(key=r_key)
    assert choice_radio is not None
    choice_radio.set_value(0).run(timeout=5)
    assert not at.exception

    # Submit button
    btn_submit = at.button(key=f"btn_submit_{at.session_state.quiz_q_index}")
    if btn_submit:
        btn_submit.click().run(timeout=5)
        assert not at.exception


def test_home_displays_latest_score_for_non_basic_rules_topic():
    home_page = str(PAGES_DIR / "home.py")
    at = AppTest.from_file(home_page)
    at.session_state["quiz_scores"] = {"limits": {"score": 8, "total": 10}}
    at.run(timeout=5)
    assert not at.exception
    assert len(at.metric) >= 2
    assert any("บทที่ 1: ลิมิตและความต่อเนื่อง" in m.label and m.value == "8/10" for m in at.metric)


def test_quiz_count_labels_consistent_across_pages():
    pages_to_check = ["home.py", "history.py", "creators.py", "help.py", "quiz.py"]
    for filename in pages_to_check:
        text = (PAGES_DIR / filename).read_text(encoding="utf-8")
        assert "80 ข้อ" not in text, f"{filename} still references stale 80-question count"
        assert "8 บทเรียน" not in text, f"{filename} still references stale 8-topic count"


def test_u2_quiz_wrong_hint_retry_no_auto_reveal_and_no_double_score():
    at = AppTest.from_file(QUIZ_PAGE, default_timeout=30)
    at.run()
    assert not at.exception

    q0 = at.session_state.quiz_questions[0]
    wrong_indices = [i for i, c in enumerate(q0["choices"]) if c != q0["answer"]]
    correct_idx = q0["choices"].index(q0["answer"])

    # 1. Submit first wrong answer -> must NOT auto-reveal
    r_key = f"radio_choice_{at.session_state.quiz_round}_0_{at.session_state.quiz_attempt_count}"
    at.radio(key=r_key).set_value(wrong_indices[0]).run()
    at.button(key="btn_submit_0").click().run()
    assert not at.exception
    assert at.session_state.quiz_revealed is False
    assert at.session_state.quiz_score == 0

    # 2. Request hint explicitly -> hint shown, still not revealed
    at.button(key="btn_show_hint_0").click().run()
    assert not at.exception
    assert at.session_state.quiz_show_hint is True
    assert at.session_state.quiz_revealed is False

    # 3. Submit second wrong answer -> STILL must NOT auto-reveal
    r_key2 = f"radio_choice_{at.session_state.quiz_round}_0_{at.session_state.quiz_attempt_count}"
    at.radio(key=r_key2).set_value(wrong_indices[1]).run()
    at.button(key="btn_submit_0").click().run()
    assert not at.exception
    assert at.session_state.quiz_revealed is False
    assert at.session_state.quiz_score == 0

    # 4. Retry with correct answer -> revealed and score becomes 1
    r_key3 = f"radio_choice_{at.session_state.quiz_round}_0_{at.session_state.quiz_attempt_count}"
    at.radio(key=r_key3).set_value(correct_idx).run()
    at.button(key="btn_submit_0").click().run()
    assert not at.exception
    assert at.session_state.quiz_revealed is True
    assert at.session_state.quiz_score == 1
    assert 0 in at.session_state.quiz_scored_indices


def test_u2_quiz_manual_reveal_awards_zero_points():
    at = AppTest.from_file(QUIZ_PAGE, default_timeout=30)
    at.run()
    assert not at.exception
    at.button(key="btn_force_reveal_0").click().run()
    assert not at.exception
    assert at.session_state.quiz_revealed is True
    assert at.session_state.quiz_score == 0
    assert not at.error
    info_text = " ".join(i.value for i in at.info)
    assert "แสดงเฉลยและวิธีทำ" in info_text


def test_manual_reveal_after_wrong_answer_uses_reveal_message():
    at = AppTest.from_file(QUIZ_PAGE, default_timeout=30).run()
    question = at.session_state.quiz_questions[0]
    wrong_index = next(i for i, choice in enumerate(question["choices"]) if choice != question["answer"])
    at.radio[-1].set_value(wrong_index).run()
    at.button(key="btn_submit_0").click().run()
    assert any("ยังไม่ถูกต้อง" in alert.value for alert in at.error)

    at.button(key="btn_force_reveal_0").click().run()
    assert not at.exception and not at.error
    assert any("แสดงเฉลยและวิธีทำ" in alert.value for alert in at.info)
    assert at.session_state.quiz_score == 0
    assert at.session_state.quiz_user_answers[0] == question["choices"][wrong_index]


def test_quiz_all_mode_shows_current_question_chapter_badge():
    from utils.quiz_engine import get_quiz_topic_label

    at = AppTest.from_file(QUIZ_PAGE, default_timeout=30)
    at.run()
    assert not at.exception
    q0_topic = at.session_state.quiz_questions[0]["topic"]
    expected_label = get_quiz_topic_label(q0_topic)
    md_text = "\n".join(m.value for m in at.markdown)
    assert expected_label in md_text


def test_quiz_balloons_trigger_once_per_correct_question_and_once_on_completion(monkeypatch):
    import streamlit as st

    balloon_calls: list[int] = []
    monkeypatch.setattr(st, "balloons", lambda: balloon_calls.append(1))

    at = AppTest.from_file(QUIZ_PAGE, default_timeout=30)
    at.run()
    assert not at.exception

    # Answering a question correctly triggers balloons once, and does not repeat on rerun
    q0 = at.session_state.quiz_questions[0]
    correct_idx = q0["choices"].index(q0["answer"])
    r_key = f"radio_choice_{at.session_state.quiz_round}_0_{at.session_state.quiz_attempt_count}"
    at.radio(key=r_key).set_value(correct_idx).run()
    at.button(key="btn_submit_0").click().run()
    assert not at.exception
    assert at.session_state.quiz_revealed is True
    assert len(balloon_calls) == 1

    at.run()
    assert not at.exception
    assert len(balloon_calls) == 1

    # Completing the quiz with >= 80% triggers balloons once, not on subsequent reruns
    total_q = len(at.session_state.quiz_questions)
    at.session_state["quiz_score"] = total_q
    at.session_state["quiz_done"] = True
    at.run()
    assert not at.exception
    assert len(balloon_calls) == 2

    at.run()
    assert not at.exception
    assert len(balloon_calls) == 2


def test_quiz_low_score_shows_topic_specific_review_recommendation():
    at = AppTest.from_file(QUIZ_PAGE, default_timeout=30)
    at.run()
    assert not at.exception

    # Switch to Chapter 1 (limits) quiz
    at.radio(key="quiz_topic_selector_main").set_value("[บทที่ 1] ลิมิตและความต่อเนื่อง (10 ข้อ)").run()
    assert not at.exception
    assert at.session_state.quiz_active_topic == "limits"

    at.session_state["quiz_score"] = 2
    at.session_state["quiz_done"] = True
    at.run()
    assert not at.exception

    warnings = " ".join(w.value for w in at.warning)
    assert "1. ลิมิต" in warnings
    assert "พื้นที่ระหว่างเส้นโค้ง" not in warnings


def _concept_question():
    return {
        "id": "limits-01",
        "topic": "limits",
        "concept": "แนวคิดของลิมิต",
        "kind": "concept",
        "question": "ข้อใดอธิบายความหมายของลิมิตได้ถูกต้อง?",
        "choices": ["ตัวเลือก ก", "ตัวเลือก ข", "ตัวเลือก ค", "ตัวเลือก ง"],
        "answer": "ตัวเลือก ข",
        "hints": ["สังเกตพฤติกรรมรอบจุด", "พิจารณาค่าที่เข้าใกล้", "ตัดตัวเลือกที่กล่าวถึงค่าที่จุด"],
        "feedback": [
            "ตัวเลือกนี้สับสนกับค่าของฟังก์ชันที่จุดนั้น",
            "ถูกต้อง เพราะลิมิตสนใจพฤติกรรมรอบข้าง",
            "ตัวเลือกนี้กล่าวถึงกราฟตัดจุดซึ่งไม่จำเป็น",
            "ตัวเลือกนี้ไม่เกี่ยวกับนิยามของลิมิต",
        ],
        "explanation": "**1. เริ่มจากนิยาม**\n\nพิจารณาค่าของ $f(x)$ เมื่อ $x$ เข้าใกล้ $a$\n\n**2. สรุปผล**\n\nลิมิตไม่จำเป็นต้องเท่ากับ $f(a)$\n\nตรวจสอบตัวเอง: ลองแทนค่า $x$ สองค่าที่ใกล้ $a$ แล้วเทียบค่าที่ได้",
    }


def _start_with_question(at, question):
    at.session_state["quiz_questions"] = [question]
    at.session_state["quiz_active_topic"] = "all"
    return at


def test_quiz_progressive_hints_shuffled_feedback_retry_and_summary():
    at = _start_with_question(
        AppTest.from_file(QUIZ_PAGE, default_timeout=30),
        _concept_question(),
    )
    at.run()
    assert not at.exception

    # Three progressive hints, one at a time.
    for count in range(1, 4):
        at.button(key="btn_show_hint_0").click().run()
        assert not at.exception
        assert at.session_state.quiz_hint_count == count
        assert at.session_state.quiz_show_hint is True
        warning_text = " ".join(w.value for w in at.warning)
        assert f"คำใบ้ที่ {count}" in warning_text
        if count < 3:
            assert f"คำใบ้ที่ {count + 1}" not in warning_text
    assert at.button(key="btn_show_hint_0").disabled is True

    # Wrong choice shows the aligned diagnostic feedback, not an answer reveal.
    at.radio(key="radio_choice_0_0_0").set_value(0).run()
    at.button(key="btn_submit_0").click().run()
    assert not at.exception
    assert at.session_state.quiz_revealed is False
    assert at.session_state.quiz_score == 0
    errors = " ".join(e.value for e in at.error)
    assert "ตัวเลือกนี้สับสนกับค่าของฟังก์ชันที่จุดนั้น" in errors
    assert at.session_state.quiz_records[0]["hints_used"] == 3

    # Correct retry scores 1 point (hints are not penalized).
    at.radio(key="radio_choice_0_0_1").set_value(1).run()
    at.button(key="btn_submit_0").click().run()
    assert not at.exception
    assert at.session_state.quiz_revealed is True
    assert at.session_state.quiz_score == 1
    assert at.session_state.quiz_records[0]["outcome"] == "retry"

    reveal_info = " ".join(i.value for i in at.info)
    assert "**1. เริ่มจากนิยาม**" in reveal_info

    # Finish the quiz and check per-concept summary and review suggestion.
    at.button(key="btn_next_q_0").click().run()
    assert not at.exception
    assert at.session_state.quiz_done is True
    markdown_text = "\n".join(m.value for m in at.markdown)
    assert "สรุปตามแนวคิด" in markdown_text
    assert "แนวคิดของลิมิต" in markdown_text
    assert "ครั้งแรก 0" in markdown_text
    assert "ลองใหม่ 1" in markdown_text
    assert "ใช้คำใบ้ 1" in markdown_text
    warnings = " ".join(w.value for w in at.warning)
    assert "ทบทวน" in warnings

    review_info = " ".join(i.value for i in at.info)
    assert "**1. เริ่มจากนิยาม**" in review_info
