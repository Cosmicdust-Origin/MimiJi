"""Transcription quality policy.

The policy is packaged with the app on purpose. Earlier versions optionally imported
``subtitle_pipeline_defaults`` from the surrounding workspace, which made the
checkpoint fingerprint depend on how the app was launched (source tree vs installed vs
packaged). The values below are the same as that workspace module.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

POLICY_VERSION = "policy-v3-rescue-hallucination-guard"
POLICY_SOURCE = f"packaged {POLICY_VERSION}"

DEFAULT_VAD_PARAMETERS: dict[str, int] = {
    "min_silence_duration_ms": 700,
    "speech_pad_ms": 150,
}

_GENERIC_PHRASES = {
    "おやすみ",
    "おやすみなさい",
    "お疲れ様でした",
    "お疲れさまでした",
    "ご視聴ありがとうございました",
    "ご覧いただきありがとうございます",
    "ありがとうございました",
    "次の動画でお会いしましょう",
    "次の動画で会いましょう",
    "また次の動画でお会いしましょう",
    "次の動画でまたお会いしましょう",
    "最後までご視聴いただきありがとうございます",
    "最後までご覧いただきありがとうございます",
    "チャンネル登録と高評価をお願いします",
    "早送り",
    "次回予告",
    "エンディング",
    # Korean phrases Whisper invents over silence or music.
    "시청해 주셔서 감사합니다",
    "시청해주셔서 감사합니다",
    "구독과 좋아요 부탁드립니다",
    "구독과 좋아요",
    "구독 좋아요 알림설정",
    "다음 영상에서 만나요",
    "MBC 뉴스 이덕영입니다",
    "끝까지 시청해주셔서 감사합니다",
}


def _normalize(text: str) -> str:
    return re.sub(r"[\s「」『』,.。!！?？…]+", "", text.strip())


_NORMALIZED_GENERIC_PHRASES = {_normalize(item) for item in _GENERIC_PHRASES}

_CLAUSE_SEPARATOR = re.compile(r"[、,，。．.!！?？…~〜]+")
_RESCUE_REPEAT_MIN_CHARS = 10
_RESCUE_REPEAT_COUNT = 3
_RESCUE_DEGENERATE_SEGMENT_SECONDS = 10.0
_RESCUE_DEGENERATE_WORD_SECONDS = 8.0
_RESCUE_MAX_CHARACTERS_PER_SECOND = 30.0


def is_generic_phrase(text: str) -> bool:
    """Return whether text consists only of known Whisper outro filler.

    The replacement pass also catches combinations such as a viewing-thanks line
    followed by ``次の動画でお会いしましょう`` without having to enumerate every
    punctuation variant.
    """

    candidate = _normalize(text)
    if not candidate:
        return False
    if candidate in _NORMALIZED_GENERIC_PHRASES:
        return True
    remainder = candidate
    for phrase in sorted(_NORMALIZED_GENERIC_PHRASES, key=len, reverse=True):
        remainder = remainder.replace(phrase, "")
    return not remainder


def _has_long_phrase_loop(text: str) -> bool:
    clauses = [
        _normalize(item)
        for item in _CLAUSE_SEPARATOR.split(text)
        if _normalize(item)
    ]
    run = 1
    for index in range(1, len(clauses)):
        if clauses[index] == clauses[index - 1]:
            run += 1
            if run >= _RESCUE_REPEAT_COUNT and len(clauses[index]) >= _RESCUE_REPEAT_MIN_CHARS:
                return True
        else:
            run = 1
    return False


def _has_degenerate_word_timing(segment: Mapping[str, Any], text: str) -> bool:
    try:
        start = float(segment.get("start", 0.0))
        end = float(segment.get("end", 0.0))
    except (TypeError, ValueError):
        return False
    duration = max(0.0, end - start)
    normalized_length = len(_normalize(text))
    if (
        0.0 < duration <= 0.1
        and normalized_length >= 6
        and normalized_length / duration > _RESCUE_MAX_CHARACTERS_PER_SECOND
    ):
        return True
    words = segment.get("words")
    if duration < _RESCUE_DEGENERATE_SEGMENT_SECONDS or not isinstance(words, list):
        return False
    for word in words:
        if not isinstance(word, Mapping):
            continue
        try:
            word_duration = float(word.get("end", 0.0)) - float(word.get("start", 0.0))
        except (TypeError, ValueError):
            continue
        if word_duration >= _RESCUE_DEGENERATE_WORD_SECONDS:
            return True
    return False


def rescue_hallucination_reason(segment: Mapping[str, Any]) -> str | None:
    """Return a deterministic rejection reason for an impossible rescue result.

    These guards apply only to the no-VAD rescue pass. Ordinary VAD transcription is
    deliberately left alone so a real outro or emphatic repeated line is preserved.
    """

    if not segment.get("rescue"):
        return None
    text = str(segment.get("text", "")).strip()
    if not text:
        return "empty"
    if is_generic_phrase(text):
        return "generic_phrase"
    if _has_long_phrase_loop(text):
        return "repetition"
    if _has_degenerate_word_timing(segment, text):
        return "word_timing"
    return None


def should_drop_segment(segment: Mapping[str, Any], text: str | None = None) -> bool:
    """Return whether a raw segment is a high-confidence generic hallucination.

    Requires a known generic phrase and either a high no-speech probability, or a
    moderately high one together with a 30-second clip-boundary timestamp. Ordinary
    quiet dialogue, including short real utterances, is kept.
    """

    raw_text = str(text if text is not None else segment.get("text", ""))
    if rescue_hallucination_reason({**segment, "text": raw_text}) is not None:
        return True
    if not is_generic_phrase(raw_text):
        return False
    try:
        no_speech = float(segment.get("no_speech_prob", -1.0))
        end = float(segment.get("end", 0.0))
    except (TypeError, ValueError):
        return False
    if no_speech < 0:
        return False
    if no_speech >= 0.50:
        return True
    end_mod = end % 30.0
    return no_speech >= 0.25 and (end_mod >= 29.85 or end_mod <= 0.15)


def decode_options() -> dict[str, Any]:
    """faster-whisper decode options for one 30-second window of speech-only audio.

    Silero VAD is applied by the transcriber itself (faster-whisper ignores
    ``vad_filter`` whenever ``clip_timestamps`` is used), so it is disabled here.
    """

    return {
        "beam_size": 5,
        "temperature": 0.0,
        "condition_on_previous_text": False,
        "vad_filter": False,
        "chunk_length": 30,
        "word_timestamps": True,
    }


__all__ = [
    "DEFAULT_VAD_PARAMETERS",
    "POLICY_SOURCE",
    "POLICY_VERSION",
    "decode_options",
    "is_generic_phrase",
    "rescue_hallucination_reason",
    "should_drop_segment",
]
