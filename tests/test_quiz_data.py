"""Tests for conceptual quiz data banks in data/quizzes/*.json."""

import glob
import json
import os
import pytest

QUIZ_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "quizzes"))


def get_quiz_files():
    files = glob.glob(os.path.join(QUIZ_DIR, "*.json"))
    return files


class TestQuizData:
    def test_quiz_files_exist(self):
        files = get_quiz_files()
        assert len(files) >= 3, f"Expected at least 3 quiz files in {QUIZ_DIR}, found {len(files)}"

    @pytest.mark.parametrize("filepath", get_quiz_files())
    def test_quiz_file_valid_structure_and_length(self, filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert isinstance(data, list), f"{filepath} root must be a list of questions"
        assert len(data) >= 10, f"{filepath} must contain at least 10 questions, found {len(data)}"

        for i, q in enumerate(data):
            for field in ["topic", "question", "choices", "answer", "hint", "explanation"]:
                assert field in q, f"Question {i+1} in {filepath} missing '{field}'"
                assert q[field], f"Field '{field}' in question {i+1} in {filepath} must not be empty"

            assert isinstance(q["choices"], list), f"'choices' in question {i+1} must be a list"
            assert len(q["choices"]) == 4, f"Question {i+1} in {filepath} must have exactly 4 choices (A, B, C, D)"
            assert q["answer"] in q["choices"], (
                f"Question {i+1} in {filepath}: answer '{q['answer']}' not found in choices {q['choices']}"
            )

    @pytest.mark.parametrize("filepath", get_quiz_files())
    def test_answer_distribution_not_skewed(self, filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        positions = [q["choices"].index(q["answer"]) for q in data]
        index_0_count = positions.count(0)
        max_allowed_0 = max(1, int(len(data) * 0.4))

        assert index_0_count <= max_allowed_0, (
            f"{filepath} has {index_0_count}/{len(data)} answers at choice A. "
            f"Answers must be balanced across choices A, B, C, D."
        )
        assert len(set(positions)) >= 3, (
            f"{filepath} answers should be spread across at least 3 choice positions (found {set(positions)})"
        )

    @pytest.mark.parametrize("filepath", get_quiz_files())
    def test_quiz_files_avoid_deprecated_or_colloquial_terms(self, filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            raw_text = f.read()

        forbidden_terms = ("เอกฐาน", "Singularity", "มโนทัศน์", "ดิฟ", "อินทิกรัล", "\u2014", "\u2192")
        for term in forbidden_terms:
            assert term not in raw_text, f"{filepath} contains forbidden term {term!r}"


class TestQuizEngineSummary:
    def test_summarize_quiz_scores_empty(self):
        from utils.quiz_engine import summarize_quiz_scores

        summary = summarize_quiz_scores({})
        assert summary["rows"] == []
        assert summary["latest"] is None
        assert summary["total_correct"] == 0
        assert summary["total_questions"] == 0
        assert summary["overall_pct"] == 0.0
        assert summary["topics_completed"] == 0

    def test_summarize_quiz_scores_multiple_topics_tracks_latest(self):
        from utils.quiz_engine import (
            ACTIVE_QUIZ_QUESTION_COUNT,
            ACTIVE_QUIZ_TOPIC_KEYS,
            get_quiz_topic_label,
            summarize_quiz_scores,
        )

        assert len(ACTIVE_QUIZ_TOPIC_KEYS) == 6
        assert ACTIVE_QUIZ_QUESTION_COUNT == 60
        assert "60 ข้อ" in get_quiz_topic_label("all")
        assert get_quiz_topic_label("limits") == "บทที่ 1: ลิมิตและความต่อเนื่อง"
        assert get_quiz_topic_label("tangent") == "บทที่ 2: เส้นสัมผัสและอนุพันธ์"
        assert get_quiz_topic_label("techniques") == "บทที่ 3-4: การแทนตัวแปรและปริพันธ์ทีละส่วน"
        assert get_quiz_topic_label("area_between") == "บทที่ 5: พื้นที่ระหว่างเส้นโค้ง"
        assert get_quiz_topic_label("improper_integrals") == "บทที่ 6: ปริพันธ์ไม่ตรงแบบ"

        scores = {
            "tangent": {"score": 7, "total": 10},
            "limits": {"score": 9, "total": 10},
            "invalid": "not-a-dict",
            "zero_total": {"score": 0, "total": 0},
        }
        summary = summarize_quiz_scores(scores)
        assert summary["topics_completed"] == 2
        assert summary["total_correct"] == 16
        assert summary["total_questions"] == 20
        assert summary["overall_pct"] == pytest.approx(80.0)
        assert summary["latest"] is not None
        assert summary["latest"]["topic_key"] == "limits"
        assert summary["latest"]["score"] == 9
        assert summary["latest"]["total"] == 10

    def test_u2_apply_quiz_submission_prevents_double_scoring_and_auto_reveal(self):
        from utils.quiz_engine import apply_quiz_submission

        # First wrong attempt -> not revealed, no score
        r1 = apply_quiz_submission(0, "wrong1", "right", 0, set(), {}, 0)
        assert r1["is_correct"] is False
        assert r1["revealed"] is False
        assert r1["score"] == 0
        assert r1["attempt_count"] == 1

        # Second wrong attempt -> still not revealed, no score
        r2 = apply_quiz_submission(0, "wrong2", "right", r1["score"], r1["scored_indices"], r1["user_answers"], r1["attempt_count"])
        assert r2["revealed"] is False
        assert r2["score"] == 0
        assert r2["attempt_count"] == 2

        # Correct retry -> revealed, +1 point
        r3 = apply_quiz_submission(0, "right", "right", r2["score"], r2["scored_indices"], r2["user_answers"], r2["attempt_count"])
        assert r3["is_correct"] is True
        assert r3["revealed"] is True
        assert r3["awarded"] is True
        assert r3["score"] == 1

        # Re-submitting same question cannot increment score again
        r4 = apply_quiz_submission(0, "right", "right", r3["score"], r3["scored_indices"], r3["user_answers"], r3["attempt_count"])
        assert r4["awarded"] is False
        assert r4["score"] == 1

        # Submitting after manual reveal cannot award points
        r5 = apply_quiz_submission(1, "right", "right", r4["score"], r4["scored_indices"], r4["user_answers"], 0, already_revealed=True)
        assert r5["awarded"] is False
        assert r5["score"] == 1

    def test_t4_active_quiz_hints_do_not_point_to_hidden_pages(self):
        from pathlib import Path
        from utils.quiz_engine import ACTIVE_QUIZ_TOPIC_KEYS

        for key in ACTIVE_QUIZ_TOPIC_KEYS:
            path = Path(QUIZ_DIR) / f"{key}.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            for q in data:
                hint = q.get("hint", "")
                assert "หน้า 'ผลบวกรีมันน์'" not in hint, (key, hint)
                assert "หน้ารีมันน์" not in hint, (key, hint)
                assert "หน้า 'ปริมาตร" not in hint, (key, hint)
                assert "หน้า 'การแทนค่าตัวแปร'" not in hint, (key, hint)
                assert "หน้า 'เครื่องคำนวณ'" not in hint, (key, hint)
                assert "เส้นตัดโค้ง (สีส้ม)" not in hint, (key, hint)

    def test_quiz_engine_question_loader_shuffler_and_topic_badge(self):
        from utils.quiz_engine import (
            ACTIVE_QUIZ_QUESTION_COUNT,
            get_quiz_questions,
            prepare_shuffled_questions,
            resolve_question_topic_label,
        )

        all_qs = get_quiz_questions("all")
        assert len(all_qs) == ACTIVE_QUIZ_QUESTION_COUNT

        raw_copy = [dict(q, choices=list(q["choices"])) for q in all_qs[:5]]
        shuffled = prepare_shuffled_questions(raw_copy, shuffle_q_order=False)
        assert len(shuffled) == 5
        for orig, shuf in zip(raw_copy, shuffled):
            assert set(orig["choices"]) == set(shuf["choices"])
            assert shuf["answer"] in shuf["choices"]

        assert resolve_question_topic_label("all", {"topic": "limits"}) == "บทที่ 1: ลิมิตและความต่อเนื่อง"
        assert resolve_question_topic_label("tangent", {"topic": "tangent"}) == "บทที่ 2: เส้นสัมผัสและอนุพันธ์"

    def test_active_quiz_banks_have_no_duplicates_and_use_consistent_terms(self):
        from pathlib import Path
        from utils.quiz_engine import ACTIVE_QUIZ_TOPIC_KEYS

        for filepath in get_quiz_files():
            raw_all = Path(filepath).read_text(encoding="utf-8")
            assert "ผลบวกรีมันน์" not in raw_all, f"{filepath} should use 'ผลรวมรีมันน์' consistently"

        seen_questions: set[str] = set()
        for key in ACTIVE_QUIZ_TOPIC_KEYS:
            path = Path(QUIZ_DIR) / f"{key}.json"
            raw_text = path.read_text(encoding="utf-8")
            assert "ผลบวกรีมันน์" not in raw_text, f"{key}.json should use 'ผลรวมรีมันน์' consistently"
            assert "หน้า 'ลิมิตเข้าใกล้จุด'" not in raw_text
            assert "หน้า 'พื้นที่ระหว่างเส้นโค้ง'" not in raw_text
            assert "หน้า 'ปริพันธ์ไม่ตรงแบบ'" not in raw_text

            data = json.loads(raw_text)
            for q in data:
                stem = q["question"].strip()
                assert stem not in seen_questions, f"Duplicate question stem found in {key}.json"
                seen_questions.add(stem)

        basic_text = (Path(QUIZ_DIR) / "basic_rules.json").read_text(encoding="utf-8")
        assert "ต่อเนื่องบนช่วงปิด $[-a, a]$" in basic_text
        assert "[-1/x]_{-1}^1" not in basic_text, "basic_rules.json should not duplicate improper_integrals 1/x^2 question"

    def test_get_review_recommendation_matches_topic(self):
        from utils.quiz_engine import ACTIVE_QUIZ_TOPIC_KEYS, get_review_recommendation

        for key in ACTIVE_QUIZ_TOPIC_KEYS:
            msg = get_review_recommendation(key)
            assert "ควรทบทวนเพิ่มเติม" in msg
        assert "1. ลิมิต" in get_review_recommendation("limits")
        assert "6. ปริพันธ์ไม่ตรงแบบ" in get_review_recommendation("improper_integrals")
        assert "เครื่องคิดเลขสัญลักษณ์ SymPy" in get_review_recommendation("all")

