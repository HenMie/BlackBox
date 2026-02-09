"""Tests for app.services.rag.scorer – importance scoring of text chunks."""

import pytest

from app.services.rag.scorer import score_importance


class TestScoreImportance:
    def test_empty_text_returns_zero(self):
        assert score_importance("") == 0.0

    def test_emotional_text_high_score(self):
        """Text with multiple emotion markers should score significantly higher than neutral."""
        text = "I love you so much, I'm so happy and excited! ❤ 🥰"
        score = score_importance(text)
        # Multiple emotion markers (love, happy, excited, ❤, 🥰) + engagement (!)
        assert score >= 0.4

    def test_neutral_text_low_score(self):
        """Plain, neutral text gets the minimum base score."""
        text = "ok"
        score = score_importance(text)
        assert score == pytest.approx(0.1, abs=0.05)

    def test_novel_content_boosts_score(self):
        """Novelty markers like '第一次' and 'suddenly' contribute to the score."""
        text = "This is my first time here, I suddenly discovered something new"
        score = score_importance(text)
        # "first time", "suddenly", "discover", "new" -> multiple novelty hits
        assert score >= 0.3

    def test_engaging_content_with_questions(self):
        """Text with question marks and engagement markers scores higher."""
        text = "What do you think? Can you help me? Tell me your suggestion!"
        score = score_importance(text)
        # Multiple engagement markers + punctuation
        assert score >= 0.3

    def test_minimum_threshold(self):
        """Even very short mundane text should get at least 0.1 (the floor)."""
        text = "yes"
        score = score_importance(text)
        assert score >= 0.1

    def test_score_capped_at_one(self):
        """Even maximally emotional/novel/engaging text should not exceed 1.0."""
        # Pack in as many markers as possible
        text = (
            "I love you! I hate this! 😭😡🥰❤💔 "
            "第一次 first time new suddenly discover surprise unexpected "
            "? ? ? ! ! ! 告诉 help me suggest discuss 你觉得 "
        ) * 5  # repeat for length bonus
        score = score_importance(text)
        assert score <= 1.0

    def test_chinese_emotion_markers(self):
        """Chinese emotion keywords contribute to emotional score."""
        text = "我好开心也好难过，真的很感动"
        score = score_importance(text)
        # 开心, 难过, 感动 -> emotion hits
        assert score >= 0.2
