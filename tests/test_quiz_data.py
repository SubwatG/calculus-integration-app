"""Tests for concept quiz data banks and the quiz engine."""

import glob
import json
import os
from pathlib import Path

import pytest

QUIZ_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "quizzes"))
CONCEPT_DIR = os.path.join(QUIZ_DIR, "concept")
ACTIVE_TOPICS = (
    "limits",
    "tangent",
    "substitution",
    "by_parts",
    "area_between",
    "improper_integrals",
)


def get_quiz_files():
    return glob.glob(os.path.join(QUIZ_DIR, "*.json"))


def _concept_path(topic):
    return Path(CONCEPT_DIR) / f"{topic}.json"


def _require_concept_file(topic):
    path = _concept_path(topic)
    assert path.is_file(), path
    return path


class TestQuizData:
    def test_quiz_files_exist(self):
        files = get_quiz_files()
        assert len(files) >= 3, f"Expected at least 3 legacy quiz files in {QUIZ_DIR}, found {len(files)}"

    @pytest.mark.parametrize("filepath", get_quiz_files())
    def test_legacy_quiz_file_valid_structure_and_length(self, filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert isinstance(data, list), f"{filepath} root must be a list of questions"
        assert len(data) >= 10, f"{filepath} must contain at least 10 questions, found {len(data)}"

        for i, q in enumerate(data):
            for field in ["topic", "question", "choices", "answer", "hint", "explanation"]:
                assert field in q, f"Question {i+1} in {filepath} missing '{field}'"
                assert q[field], f"Field '{field}' in question {i+1} in {filepath} must not be empty"

            assert isinstance(q["choices"], list)
            assert len(q["choices"]) == 4
            assert q["answer"] in q["choices"]

    @pytest.mark.parametrize("filepath", get_quiz_files())
    def test_answer_distribution_not_skewed(self, filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        positions = [q["choices"].index(q["answer"]) for q in data]
        index_0_count = positions.count(0)
        max_allowed_0 = max(1, int(len(data) * 0.4))

        assert index_0_count <= max_allowed_0
        assert len(set(positions)) >= 3

    @pytest.mark.parametrize("filepath", get_quiz_files())
    def test_quiz_files_avoid_deprecated_or_colloquial_terms(self, filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            raw_text = f.read()

        forbidden_terms = ("เอกฐาน", "Singularity", "มโนทัศน์", "ดิฟ", "อินทิกรัล", "\u2014", "\u2192")
        for term in forbidden_terms:
            assert term not in raw_text, f"{filepath} contains forbidden term {term!r}"


class TestConceptQuizData:
    @pytest.mark.parametrize("topic", ACTIVE_TOPICS)
    def test_concept_bank_schema(self, topic):
        path = _require_concept_file(topic)
        data = json.loads(path.read_text(encoding="utf-8"))

        assert isinstance(data, list) and len(data) == 10
        kinds = []
        for i, q in enumerate(data):
            for field in [
                "id", "topic", "concept", "kind", "question", "choices",
                "answer", "hints", "feedback", "explanation",
            ]:
                assert field in q, f"{topic} question {i+1} missing '{field}'"
                assert q[field], f"{topic} question {i+1} empty '{field}'"

            assert q["id"] == f"{topic}-{i + 1:02d}"
            assert q["topic"] == topic
            assert len(q["choices"]) == 4 and len(set(q["choices"])) == 4
            assert q["answer"] in q["choices"]
            assert len(q["hints"]) == 3 and len(set(q["hints"])) == 3
            assert len(q["feedback"]) == 4
            assert "**1." in q["explanation"]
            kinds.append(q["kind"])

        assert kinds.count("concept") == 2
        assert kinds.count("interpret") == 2
        assert kinds.count("method") == 2
        assert kinds.count("error") == 2
        assert kinds.count("calculate") == 1
        assert kinds.count("transfer") == 1

    @pytest.mark.parametrize("topic", ACTIVE_TOPICS)
    def test_concept_bank_forbidden_terms(self, topic):
        path = _require_concept_file(topic)
        raw_text = path.read_text(encoding="utf-8")
        for term in ("\u2014", "มโนทัศน์", "จุดเอกฐาน", "Riemann sums", "volumes", "surface areas"):
            assert term not in raw_text, f"{topic} contains forbidden term {term!r}"


class TestQuizEngine:
    def test_prepare_shuffled_questions_keeps_feedback_aligned(self, monkeypatch):
        from utils import quiz_engine

        raw = [{
            "question": "q",
            "choices": ["a", "b", "c", "d"],
            "answer": "b",
            "feedback": ["fa", "fb", "fc", "fd"],
            "hints": ["h1", "h2", "h3"],
        }]

        def reverse(seq):
            seq.reverse()

        monkeypatch.setattr(quiz_engine.random, "shuffle", reverse)
        prepared = quiz_engine.prepare_shuffled_questions(raw, shuffle_q_order=False)
        assert prepared[0]["choices"] == ["d", "c", "b", "a"]
        assert prepared[0]["feedback"] == ["fd", "fc", "fb", "fa"]
        assert prepared[0]["answer"] == "b"

    def test_get_question_hints_supports_legacy_single_hint(self):
        from utils.quiz_engine import get_question_hints

        assert get_question_hints({"hints": ["a", "b", "c"]}) == ["a", "b", "c"]
        assert get_question_hints({"hint": "legacy"}) == ["legacy"]
        assert get_question_hints({}) == []

    def test_summarize_quiz_concepts_distinguishes_outcomes(self):
        from utils.quiz_engine import summarize_quiz_concepts

        questions = [
            {"topic": "limits", "concept": "แนวคิดลิมิต", "choices": ["a", "b"], "answer": "a"},
            {"topic": "limits", "concept": "แนวคิดลิมิต", "choices": ["a", "b"], "answer": "b"},
            {"topic": "limits", "concept": "การแทนค่า", "choices": ["a", "b"], "answer": "a"},
            {"topic": "limits", "concept": "การแทนค่า", "choices": ["a", "b"], "answer": "a"},
        ]
        answers = {0: "a", 1: "b", 2: "a", 3: None}
        records = {
            0: {"outcome": "first", "hints_used": 0, "revealed": False},
            1: {"outcome": "retry", "hints_used": 2, "revealed": False},
            2: {"outcome": "revealed", "hints_used": 1, "revealed": True},
            3: {},
        }
        rows = summarize_quiz_concepts(questions, answers, records)
        first = rows[0]
        assert first["concept"] == "แนวคิดลิมิต"
        assert first["first_try"] == 1
        assert first["retry"] == 1
        assert first["used_hints"] == 1
        assert first["needs_review"] is True
        assert first["recommendation"]

        second = rows[1]
        assert second["concept"] == "การแทนค่า"
        assert second["revealed"] == 1
        assert second["unanswered"] == 1
        assert second["used_hints"] == 1
        assert second["needs_review"] is True

    def test_summarize_quiz_concepts_marks_clean_first_try(self):
        from utils.quiz_engine import summarize_quiz_concepts

        questions = [{"topic": "limits", "concept": "แนวคิดลิมิต", "choices": ["a", "b"], "answer": "a"}]
        rows = summarize_quiz_concepts(
            questions,
            {0: "a"},
            {0: {"outcome": "first", "hints_used": 0, "revealed": False}},
        )
        assert rows[0]["first_try"] == 1
        assert rows[0]["needs_review"] is False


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

        assert ACTIVE_QUIZ_TOPIC_KEYS == ACTIVE_TOPICS
        assert ACTIVE_QUIZ_QUESTION_COUNT == 60
        assert "60 ข้อ" in get_quiz_topic_label("all")
        assert get_quiz_topic_label("limits") == "บทที่ 1: ลิมิตและความต่อเนื่อง"
        assert get_quiz_topic_label("tangent") == "บทที่ 2: เส้นสัมผัสและอนุพันธ์"
        assert get_quiz_topic_label("substitution") == "บทที่ 3: การหาปริพันธ์โดยการแทนตัวแปร"
        assert get_quiz_topic_label("by_parts") == "บทที่ 4: การหาปริพันธ์ทีละส่วน"
        assert get_quiz_topic_label("area_between") == "บทที่ 5: พื้นที่ระหว่างเส้นโค้ง"
        assert get_quiz_topic_label("improper_integrals") == "บทที่ 6: ปริพันธ์ไม่ตรงแบบ"
        assert get_quiz_topic_label("techniques") == "บทที่ 3-4: การแทนตัวแปรและปริพันธ์ทีละส่วน"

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
        assert summary["latest"]["topic_key"] == "limits"
        assert summary["latest"]["score"] == 9
        assert summary["latest"]["total"] == 10

    def test_u2_apply_quiz_submission_prevents_double_scoring_and_auto_reveal(self):
        from utils.quiz_engine import apply_quiz_submission

        r1 = apply_quiz_submission(0, "wrong1", "right", 0, set(), {}, 0)
        assert r1["is_correct"] is False
        assert r1["revealed"] is False
        assert r1["score"] == 0
        assert r1["attempt_count"] == 1

        r2 = apply_quiz_submission(0, "wrong2", "right", r1["score"], r1["scored_indices"], r1["user_answers"], r1["attempt_count"])
        assert r2["revealed"] is False
        assert r2["score"] == 0
        assert r2["attempt_count"] == 2

        r3 = apply_quiz_submission(0, "right", "right", r2["score"], r2["scored_indices"], r2["user_answers"], r2["attempt_count"])
        assert r3["is_correct"] is True
        assert r3["revealed"] is True
        assert r3["awarded"] is True
        assert r3["score"] == 1

        r4 = apply_quiz_submission(0, "right", "right", r3["score"], r3["scored_indices"], r3["user_answers"], r3["attempt_count"])
        assert r4["awarded"] is False
        assert r4["score"] == 1

        r5 = apply_quiz_submission(1, "right", "right", r4["score"], r4["scored_indices"], r4["user_answers"], 0, already_revealed=True)
        assert r5["awarded"] is False
        assert r5["score"] == 1

    def test_t4_active_quiz_hints_do_not_point_to_hidden_pages(self):
        from utils.quiz_engine import get_question_hints, get_quiz_questions

        for key in ACTIVE_TOPICS:
            if not _concept_path(key).exists():
                continue
            for q in get_quiz_questions(key):
                for hint in get_question_hints(q):
                    assert "หน้า 'ผลบวกรีมันน์'" not in hint
                    assert "หน้ารีมันน์" not in hint
                    assert "หน้า 'ปริมาตร" not in hint
                    assert "หน้า 'การแทนค่าตัวแปร'" not in hint
                    assert "หน้า 'เครื่องคำนวณ'" not in hint
                    assert "เส้นตัดโค้ง (สีส้ม)" not in hint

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
        from utils.quiz_engine import get_quiz_questions

        seen_questions: set[str] = set()
        for key in ACTIVE_TOPICS:
            if not _concept_path(key).exists():
                continue
            data = get_quiz_questions(key)
            assert len(data) == 10
            for q in data:
                stem = q["question"].strip()
                assert stem not in seen_questions, f"Duplicate question stem found in {key}.json"
                seen_questions.add(stem)

    def test_get_review_recommendation_matches_topic(self):
        from utils.quiz_engine import ACTIVE_QUIZ_TOPIC_KEYS, get_review_recommendation

        for key in ACTIVE_QUIZ_TOPIC_KEYS:
            msg = get_review_recommendation(key)
            assert "ควรทบทวนเพิ่มเติม" in msg
        assert "1. ลิมิต" in get_review_recommendation("limits")
        assert "6. ปริพันธ์ไม่ตรงแบบ" in get_review_recommendation("improper_integrals")
        assert "เครื่องคิดเลขสัญลักษณ์ SymPy" in get_review_recommendation("all")
