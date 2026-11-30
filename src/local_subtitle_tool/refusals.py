"""Recognise a line the model refused to translate.

A structured response can refuse single lines: the translation field holds a sentence
such as "번역을 제공할 수 없습니다." and the note says why. That refusal is final. The
line is left out of the subtitles, never asked again and never put on the review screen.

The patterns are deliberately narrow. "I cannot work out what this line means" is
ordinary uncertainty and stays in review.
"""

from __future__ import annotations

import re
from typing import Any

REFUSAL_OMIT_CODE = "model_refusal"
REFUSAL_REASON = "모델이 번역 제공을 거절한 대사(자막에서 제외, 다시 요청하지 않음)"

# The whole translation field is a refusal.
_REFUSAL_SENTENCE = re.compile(
    r"(?:죄송(?:합니다|하지만)[,.\s]*)?"
    r"(?:(?:이|해당)\s*(?:대사|내용|장면|부분)(?:의|은|는|에\s*대한)?\s*)?"
    r"번역(?:을|은)?\s*(?:제공(?:해\s?드릴|해\s?줄|할)|해\s?드릴)\s*수(?:는)?\s*"
    r"없(?:습니다|어요|음)[.。!]?"
    r"|(?:申し訳(?:ありません|ございません)(?:が)?[、。\s]*)?"
    r"(?:(?:この|該当の?)(?:台詞|セリフ|内容|場面|部分)の)?"
    r"(?:翻訳|訳)(?:を|は)?(?:ご)?提供(?:することは|は)?(?:できません|いたしかねます)[。.!！]?"
    r"|(?:(?:i(?:'|’)?m\s+)?sorry,?(?:\s+but)?\s+)?"
    r"(?:i\s+(?:can(?:\s?not|'t|’t)|am\s+unable\s+to)\s+provide\s+(?:a\s+|the\s+)?"
    r"translation(?:\s+(?:for|of)\s+(?:this|that|the)\s+(?:line|content|dialogue|scene))?"
    r"|(?:a\s+)?translation\s+(?:cannot|can(?:'|’)t)\s+be\s+provided)[.!]?",
    re.IGNORECASE,
)

# The model's note says it will not provide the translation.
_REFUSAL_NOTE = re.compile(
    r"번역(?:을|은)?\s*제공(?:해\s?드릴|할)\s*수(?:는)?\s*없"
    r"|翻訳(?:を|は)?(?:ご)?提供(?:することは|は)?でき(?:ない|ません)"
    r"|(?:cannot|can(?:'|’)t|unable\s+to)\s+provide\s+(?:a\s+|the\s+)?translation"
    r"|translation\s+(?:cannot|can(?:'|’)t)\s+be\s+provided",
    re.IGNORECASE,
)

# Dialogue that is itself about translating may legitimately contain those sentences.
_ABOUT_TRANSLATING = re.compile(r"翻訳|通訳|번역|통역|translat|interpret", re.IGNORECASE)


def is_model_refusal(translation: object, note: object, source_text: object) -> bool:
    """Whether an item that is not omitted is really a refusal to translate it."""

    if _ABOUT_TRANSLATING.search(str(source_text or "")):
        return False
    return bool(
        _REFUSAL_SENTENCE.fullmatch(str(translation or "").strip())
        or _REFUSAL_NOTE.search(str(note or ""))
    )


def refused_item(item: dict[str, Any], source_text: object = None) -> dict[str, Any]:
    """``item`` turned into the final, untranslated form of a refused line."""

    return {
        **item,
        "ja_fixed": str(source_text or item.get("ja_fixed") or "").strip(),
        "ko": "",
        "action": "omitted",
        "merge_with_previous": False,
        "reason": REFUSAL_REASON,
        "omit_code": REFUSAL_OMIT_CODE,
    }
