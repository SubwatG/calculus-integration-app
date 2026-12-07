import json
from pathlib import Path
from typing import Any

import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[1]
QUIZ_DIR = PROJECT_ROOT / "data" / "quizzes"

ACTIVE_QUIZ_TOPIC_KEYS: tuple[str, ...] = (
    "limits",
    "tangent",
    "techniques",
    "area_between",
    "improper_integrals",
    "basic_rules",
)

ACTIVE_QUIZ_TOPIC_COUNT = len(ACTIVE_QUIZ_TOPIC_KEYS)
ACTIVE_QUIZ_QUESTION_COUNT = ACTIVE_QUIZ_TOPIC_COUNT * 10

QUIZ_TOPIC_LABELS: dict[str, str] = {
    "all": f"แบบทดสอบรวมทุกบท ({ACTIVE_QUIZ_QUESTION_COUNT} ข้อ)",
    "limits": "บทที่ 1: ลิมิตและความต่อเนื่อง",
    "tangent": "บทที่ 2: เส้นสัมผัสและอนุพันธ์",
    "techniques": "บทที่ 3-4: การแทนตัวแปรและปริพันธ์ทีละส่วน",
    "area_between": "บทที่ 5: พื้นที่ระหว่างเส้นโค้ง",
    "improper_integrals": "บทที่ 6: ปริพันธ์ไม่ตรงแบบ",
    "basic_rules": "พื้นฐานปริพันธ์: กฎพื้นฐานและทฤษฎีบท",
}

LEGACY_QUIZ_TOPIC_LABELS: dict[str, str] = {
    "riemann": "ผลรวมรีมันน์และการประมาณค่า",
    "volume_revolution": "ปริมาตรของรูปทรงตันจากการหมุน",
}


def get_quiz_topic_label(topic_key: str) -> str:
    """Return display label for an active or legacy quiz topic key."""
    if topic_key in QUIZ_TOPIC_LABELS:
        return QUIZ_TOPIC_LABELS[topic_key]
    return LEGACY_QUIZ_TOPIC_LABELS.get(topic_key, topic_key)


def summarize_quiz_scores(quiz_scores: dict[str, Any] | None) -> dict[str, Any]:
    """Summarize session quiz scores across all completed topics."""
    if not isinstance(quiz_scores, dict):
        return {
            "rows": [],
            "latest": None,
            "total_correct": 0,
            "total_questions": 0,
            "overall_pct": 0.0,
            "topics_completed": 0,
        }

    rows: list[dict[str, Any]] = []
    total_correct = 0
    total_questions = 0

    for topic_key, result in quiz_scores.items():
        if not isinstance(result, dict):
            continue
        score = int(result.get("score", 0))
        total = int(result.get("total", 0))
        if total <= 0:
            continue
        pct = (score / total) * 100.0
        total_correct += score
        total_questions += total
        rows.append(
            {
                "topic_key": topic_key,
                "label": get_quiz_topic_label(topic_key),
                "score": score,
                "total": total,
                "pct": pct,
            }
        )

    overall_pct = (total_correct / total_questions * 100.0) if total_questions > 0 else 0.0
    return {
        "rows": rows,
        "latest": rows[-1] if rows else None,
        "total_correct": total_correct,
        "total_questions": total_questions,
        "overall_pct": overall_pct,
        "topics_completed": len(rows),
    }


@st.cache_data
def load_quiz(topic: str) -> list[dict[str, Any]]:
    path = QUIZ_DIR / f"{topic}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def grade_quiz(
    questions: list[dict[str, Any]],
    answers: dict[int, str | None],
) -> dict[str, int]:
    score = 0

    for index, question in enumerate(questions):
        if answers.get(index) == question["answer"]:
            score += 1

    return {"score": score, "total": len(questions)}


def apply_quiz_submission(
    q_idx: int,
    chosen: str,
    correct_answer: str,
    score: int,
    scored_indices: set[int],
    user_answers: dict[int, str],
    attempt_count: int,
    already_revealed: bool = False,
) -> dict[str, Any]:
    """Evaluate one quiz answer submission without auto-revealing on wrong attempts.

    Correct submissions award +1 at most once per question index (and never if
    the answer was already revealed). Wrong submissions leave revealed=False so
    the learner can request a hint, try again, or explicitly reveal the solution.
    """
    updated_scored = set(scored_indices)
    updated_answers = dict(user_answers)
    updated_answers[q_idx] = chosen

    if chosen == correct_answer:
        awarded = (not already_revealed) and (q_idx not in updated_scored)
        if awarded:
            score += 1
            updated_scored.add(q_idx)
        return {
            "is_correct": True,
            "awarded": awarded,
            "score": score,
            "scored_indices": updated_scored,
            "user_answers": updated_answers,
            "revealed": True,
            "show_hint": False,
            "attempt_count": attempt_count,
            "last_wrong_choice": None,
        }

    return {
        "is_correct": False,
        "awarded": False,
        "score": score,
        "scored_indices": updated_scored,
        "user_answers": updated_answers,
        "revealed": False,
        "attempt_count": attempt_count + 1,
        "last_wrong_choice": chosen,
    }
