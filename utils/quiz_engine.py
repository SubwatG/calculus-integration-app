import json
import random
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
    "basic_rules": "ปริพันธ์พื้นฐาน: กฎพื้นฐานและทฤษฎีบท",
}

LEGACY_QUIZ_TOPIC_LABELS: dict[str, str] = {
    "riemann": "ผลรวมรีมันน์และการประมาณค่า",
    "volume_revolution": "ปริมาตรของรูปทรงตันจากการหมุน",
}

# ---------------------------------------------------------------------------
# Three main areas: the primary grouping used by navigation, the home page and
# quiz result summaries. Sub-lesson labels stay unchanged.
# ---------------------------------------------------------------------------
TOPIC_GROUP_LABELS: dict[str, str] = {
    "limits": "ลิมิต",
    "derivatives": "อนุพันธ์",
    "integrals": "ปริพันธ์",
}
TOPIC_GROUP_ORDER: tuple[str, ...] = ("limits", "derivatives", "integrals")

QUIZ_TOPIC_GROUP: dict[str, str] = {
    "limits": "limits",
    "tangent": "derivatives",
    "techniques": "integrals",
    "area_between": "integrals",
    "improper_integrals": "integrals",
    "basic_rules": "integrals",
    "riemann": "integrals",
    "volume_revolution": "integrals",
}

QUIZ_REVIEW_PAGES: dict[str, str] = {
    "limits": "หน้า '1. ลิมิต'",
    "tangent": "หน้า '2. เส้นสัมผัสและอนุพันธ์'",
    "techniques": "หน้า '3. การหาปริพันธ์โดยการแทนตัวแปร' และ '4. การหาปริพันธ์ทีละส่วน'",
    "area_between": "หน้า '5. พื้นที่ระหว่างเส้นโค้ง'",
    "improper_integrals": "หน้า '6. ปริพันธ์ไม่ตรงแบบ'",
    "basic_rules": "หน้า 'ภาพรวมบทเรียนและทฤษฎี' และ 'เครื่องคิดเลขสัญลักษณ์ SymPy'",
}


def get_review_recommendation(topic_key: str) -> str:
    """Return a topic-specific review recommendation when quiz score is below 50%."""
    target = QUIZ_REVIEW_PAGES.get(topic_key)
    if target:
        return f"ผลการประเมิน: ควรทบทวนเพิ่มเติม แนะนำให้ลองทบทวนและทดลองจำลองแนวคิดใน{target}"
    return "ผลการประเมิน: ควรทบทวนเพิ่มเติม แนะนำให้กลับไปทบทวนในหน้าบทเรียนและทดลองด้วยเครื่องคิดเลขสัญลักษณ์ SymPy ในหัวข้อที่ตอบผิด"


def get_quiz_topic_label(topic_key: str) -> str:
    """Return display label for an active or legacy quiz topic key."""
    if topic_key in QUIZ_TOPIC_LABELS:
        return QUIZ_TOPIC_LABELS[topic_key]
    return LEGACY_QUIZ_TOPIC_LABELS.get(topic_key, topic_key)


def resolve_question_topic_label(active_topic: str, question: dict[str, Any]) -> str:
    """Return the chapter badge label for the current quiz question.

    In combined 'all' mode, show the individual question's chapter label so
    learners immediately know which topic is being tested.
    """
    if active_topic == "all":
        q_topic = str(question.get("topic", "")).strip()
        if q_topic:
            return get_quiz_topic_label(q_topic)
        return "รวมโจทย์ทุกบท"
    return get_quiz_topic_label(active_topic)


def get_topic_group(topic_key: str) -> str:
    """Return the main area key ('limits', 'derivatives', 'integrals') for a topic."""
    return QUIZ_TOPIC_GROUP.get(topic_key, "integrals")


def group_quiz_results(
    questions: list[dict[str, Any]],
    answers: dict[int, str | None],
) -> list[dict[str, Any]]:
    """Bucket per-question results under the three main areas.

    Each question is classified as correct, incorrect or unanswered, so a
    learner never sees an unanswered item reported as a wrong answer. Areas
    with no questions are omitted.
    """
    buckets: dict[str, dict[str, Any]] = {
        key: {
            "group_key": key,
            "label": TOPIC_GROUP_LABELS[key],
            "total": 0,
            "correct": 0,
            "incorrect": 0,
            "unanswered": 0,
            "items": [],
        }
        for key in TOPIC_GROUP_ORDER
    }

    for idx, q in enumerate(questions):
        group_key = get_topic_group(str(q.get("topic", "")).strip())
        bucket = buckets[group_key]
        user_answer = answers.get(idx)
        if not user_answer:
            status = "unanswered"
        elif user_answer == q["answer"]:
            status = "correct"
        else:
            status = "incorrect"
        bucket[status] += 1
        bucket["total"] += 1
        bucket["items"].append({"index": idx, "status": status})

    return [buckets[key] for key in TOPIC_GROUP_ORDER if buckets[key]["total"]]


def get_quiz_questions(topic: str) -> list[dict[str, Any]]:
    """Load questions for a single topic or concatenate all active topics."""
    if topic == "all":
        all_questions: list[dict[str, Any]] = []
        for key in ACTIVE_QUIZ_TOPIC_KEYS:
            all_questions.extend(load_quiz(key))
        return all_questions
    return load_quiz(topic)


def prepare_shuffled_questions(
    raw_questions: list[dict[str, Any]],
    shuffle_q_order: bool = True,
) -> list[dict[str, Any]]:
    """Return copies of questions with shuffled choices (and optionally shuffled order)."""
    prepared: list[dict[str, Any]] = []
    for q in raw_questions:
        q_copy = dict(q)
        choices = list(q["choices"])
        random.shuffle(choices)
        q_copy["choices"] = choices
        prepared.append(q_copy)
    if shuffle_q_order:
        random.shuffle(prepared)
    return prepared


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
