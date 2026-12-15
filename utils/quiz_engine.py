import json
import random
from pathlib import Path
from typing import Any

import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[1]
QUIZ_DIR = PROJECT_ROOT / "data" / "quizzes"
CONCEPT_QUIZ_DIR = QUIZ_DIR / "concept"

ACTIVE_QUIZ_TOPIC_KEYS: tuple[str, ...] = (
    "limits",
    "tangent",
    "substitution",
    "by_parts",
    "area_between",
    "improper_integrals",
)

ACTIVE_QUIZ_TOPIC_COUNT = len(ACTIVE_QUIZ_TOPIC_KEYS)
ACTIVE_QUIZ_QUESTION_COUNT = ACTIVE_QUIZ_TOPIC_COUNT * 10

QUIZ_TOPIC_LABELS: dict[str, str] = {
    "all": f"แบบทดสอบรวมทุกบท ({ACTIVE_QUIZ_QUESTION_COUNT} ข้อ)",
    "limits": "บทที่ 1: ลิมิตและความต่อเนื่อง",
    "tangent": "บทที่ 2: เส้นสัมผัสและอนุพันธ์",
    "substitution": "บทที่ 3: การหาปริพันธ์โดยการแทนตัวแปร",
    "by_parts": "บทที่ 4: การหาปริพันธ์ทีละส่วน",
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
    "substitution": "integrals",
    "by_parts": "integrals",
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
    "substitution": "หน้า '3. การหาปริพันธ์โดยการแทนตัวแปร'",
    "by_parts": "หน้า '4. การหาปริพันธ์ทีละส่วน'",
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


def get_question_hints(question: dict[str, Any]) -> list[str]:
    """Return the progressive hints for a question (new schema or legacy)."""
    hints = question.get("hints")
    if isinstance(hints, list):
        cleaned = [str(item).strip() for item in hints if str(item).strip()]
        if cleaned:
            return cleaned
    legacy_hint = str(question.get("hint", "")).strip()
    return [legacy_hint] if legacy_hint else []


def get_question_feedback(question: dict[str, Any]) -> list[str]:
    """Return choice-aligned feedback, or an empty list when unavailable.

    The returned list is in the same order as ``question['choices']``. The
    shuffler keeps this alignment intact, so callers may index it with the
    displayed choice index.
    """
    feedback = question.get("feedback")
    choices = question.get("choices", [])
    if isinstance(feedback, list) and len(feedback) == len(choices):
        return [str(item) for item in feedback]
    return []


def get_question_concept(question: dict[str, Any]) -> str:
    """Return the short concept label used by the result summary."""
    concept = str(question.get("concept", "")).strip()
    if concept:
        return concept
    return get_quiz_topic_label(str(question.get("topic", "")).strip())


def summarize_quiz_concepts(
    questions: list[dict[str, Any]],
    answers: dict[int, str | None],
    records: dict[int, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Bucket outcomes per concept for the end-of-quiz summary.

    Each concept distinguishes a first-try success, a success after retrying,
    hint use, and a voluntary reveal. Hint use never changes the score; it is
    reported so the learner can see where support was needed.
    """
    records = records or {}
    buckets: dict[tuple[str, str], dict[str, Any]] = {}

    for idx, question in enumerate(questions):
        topic = str(question.get("topic", "")).strip()
        concept = get_question_concept(question)
        key = (topic, concept)
        bucket = buckets.setdefault(
            key,
            {
                "topic": topic,
                "topic_label": get_quiz_topic_label(topic),
                "concept": concept,
                "total": 0,
                "correct": 0,
                "incorrect": 0,
                "unanswered": 0,
                "first_try": 0,
                "retry": 0,
                "used_hints": 0,
                "hints_total": 0,
                "revealed": 0,
                "_first_index": idx,
            },
        )

        user_answer = answers.get(idx)
        is_correct = bool(user_answer) and user_answer == question["answer"]
        record = records.get(idx, {})
        hints_used = int(record.get("hints_used", 0) or 0)
        was_revealed = bool(record.get("revealed", False))

        bucket["total"] += 1
        if is_correct:
            bucket["correct"] += 1
            if record.get("outcome") == "retry":
                bucket["retry"] += 1
            else:
                bucket["first_try"] += 1
        elif user_answer:
            bucket["incorrect"] += 1
        else:
            bucket["unanswered"] += 1

        if hints_used > 0:
            bucket["used_hints"] += 1
            bucket["hints_total"] += hints_used
        if was_revealed:
            bucket["revealed"] += 1

    rows: list[dict[str, Any]] = []
    for bucket in sorted(buckets.values(), key=lambda item: item["_first_index"]):
        needs_review = any(
            bucket[field] > 0
            for field in ("incorrect", "unanswered", "retry", "used_hints", "revealed")
        )
        bucket["needs_review"] = needs_review
        if needs_review:
            page = QUIZ_REVIEW_PAGES.get(bucket["topic"], "หน้าบทเรียน")
            bucket["recommendation"] = (
                f"แนะนำให้ทบทวนแนวคิด \"{bucket['concept']}\" ใน{page} แล้วลองทำโจทย์ข้อนี้ใหม่"
            )
        else:
            bucket["recommendation"] = "ทำได้ดีแล้ว ผ่านเกณฑ์ในแนวคิดนี้"
        bucket.pop("_first_index", None)
        rows.append(bucket)

    return rows


def prepare_shuffled_questions(
    raw_questions: list[dict[str, Any]],
    shuffle_q_order: bool = True,
) -> list[dict[str, Any]]:
    """Return copies with shuffled choices and choice-aligned feedback.

    Feedback is stored per choice in the source data, so choices and feedback
    must be shuffled as pairs. Shuffling only ``choices`` would attach the
    diagnostic cue of one choice to another choice's text.
    """
    prepared: list[dict[str, Any]] = []
    for q in raw_questions:
        q_copy = dict(q)
        choices = list(q["choices"])
        feedback = get_question_feedback(q)

        if feedback:
            pairs = list(zip(choices, feedback))
            random.shuffle(pairs)
            q_copy["choices"] = [pair[0] for pair in pairs]
            q_copy["feedback"] = [pair[1] for pair in pairs]
        else:
            random.shuffle(choices)
            q_copy["choices"] = choices
            if isinstance(q.get("feedback"), list):
                q_copy["feedback"] = list(q["feedback"])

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
    directory = CONCEPT_QUIZ_DIR if topic in ACTIVE_QUIZ_TOPIC_KEYS else QUIZ_DIR
    path = directory / f"{topic}.json"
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
