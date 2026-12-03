import json
from pathlib import Path
from typing import Any

import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[1]
QUIZ_DIR = PROJECT_ROOT / "data" / "quizzes"

ACTIVE_QUIZ_TOPIC_KEYS: tuple[str, ...] = (
    "tangent",
    "limits",
    "basic_rules",
    "techniques",
    "area_between",
    "improper_integrals",
)

ACTIVE_QUIZ_TOPIC_COUNT = len(ACTIVE_QUIZ_TOPIC_KEYS)
ACTIVE_QUIZ_QUESTION_COUNT = ACTIVE_QUIZ_TOPIC_COUNT * 10

QUIZ_TOPIC_LABELS: dict[str, str] = {
    "all": f"แบบทดสอบรวมทุกบท ({ACTIVE_QUIZ_QUESTION_COUNT} ข้อ)",
    "tangent": "1. เส้นสัมผัสและอนุพันธ์",
    "limits": "2. ลิมิตและความต่อเนื่อง",
    "basic_rules": "3. กฎพื้นฐานและทฤษฎีบท",
    "techniques": "4. เทคนิคการเปลี่ยนตัวแปร & By Parts",
    "area_between": "5. พื้นที่ระหว่างเส้นโค้ง",
    "improper_integrals": "6. ปริพันธ์ไม่ตรงแบบ",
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
