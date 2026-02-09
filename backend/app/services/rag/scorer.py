from __future__ import annotations

import re

# Emotional keywords and their weight contributions
_EMOTION_MARKERS = {
    # High emotion (Chinese + English)
    "爱", "love", "恨", "hate", "哭", "cry", "泪", "tear", "怒", "angry",
    "开心", "happy", "难过", "sad", "害怕", "scared", "担心", "worried",
    "兴奋", "excited", "感动", "touched", "崩溃", "breakdown", "绝望", "despair",
    "❤", "💔", "😭", "😡", "🥰", "😱",
}

# Novelty markers: topics or events that indicate new information
_NOVELTY_MARKERS = {
    "第一次", "first time", "新", "new", "刚刚", "just", "突然", "suddenly",
    "发现", "discover", "意外", "unexpected", "惊喜", "surprise", "变化", "change",
    "搬", "move", "换", "switch", "开始", "start", "结束", "end",
}

# Engagement markers: signs of active participation
_ENGAGEMENT_MARKERS = {
    "?", "？", "!", "！", "告诉", "tell", "分享", "share", "想问", "want to ask",
    "你觉得", "what do you think", "帮我", "help me", "建议", "suggest",
    "讨论", "discuss", "聊聊", "let's talk",
}


def score_importance(text: str) -> float:
    """Score the importance of a text chunk on a 0.0-1.0 scale.

    Combines three signals:
    - Emotional intensity: presence of emotion-related words/emojis
    - Novelty: indicators of new information or events
    - User engagement: question marks, exclamations, interaction patterns
    """
    if not text:
        return 0.0

    text_lower = text.lower()

    # Emotional intensity (0-0.4)
    emotion_hits = sum(1 for m in _EMOTION_MARKERS if m in text_lower)
    emotion_score = min(emotion_hits * 0.1, 0.4)

    # Novelty (0-0.3)
    novelty_hits = sum(1 for m in _NOVELTY_MARKERS if m in text_lower)
    novelty_score = min(novelty_hits * 0.1, 0.3)

    # Engagement (0-0.3)
    engagement_hits = sum(1 for m in _ENGAGEMENT_MARKERS if m in text_lower)
    # Also count question marks and exclamation marks
    punct_count = text.count("?") + text.count("？") + text.count("!") + text.count("！")
    engagement_score = min((engagement_hits * 0.08 + punct_count * 0.05), 0.3)

    # Text length bonus: longer messages tend to carry more information
    length_bonus = min(len(text) / 2000, 0.1)

    total = emotion_score + novelty_score + engagement_score + length_bonus

    # Clamp to [0.1, 1.0] — even mundane text gets a small base score
    return max(0.1, min(total, 1.0))
