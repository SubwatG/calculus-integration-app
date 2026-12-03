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

        forbidden_terms = ("เอกฐาน", "มโนทัศน์", "ดิฟ", "\u2014", "\u2192")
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
        assert get_quiz_topic_label("limits") == "2. ลิมิตและความต่อเนื่อง"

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
