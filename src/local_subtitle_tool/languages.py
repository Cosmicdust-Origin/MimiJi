"""Language directions: which language is transcribed and which one the subtitles use.

Internally a decision keeps the corrected source text in ``ja_fixed`` and the
translation in ``ko`` (names from the original Japanese-to-Korean design). Every
direction uses these two slots; for example ``ja_fixed`` holds English and ``ko``
holds Japanese for English-to-Japanese.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

JAPANESE_RESIDUE = re.compile(
    r"[\u3040-\u30ff\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]"
)
HANGUL_RESIDUE = re.compile(r"[\u1100-\u11ff\u3131-\u318e\uac00-\ud7a3]")


@dataclass(frozen=True, slots=True)
class Language:
    code: str  # Whisper language code
    name: str
    # Placed between two source lines (or two translations) merged into one cue.
    joiner: str
    # Letters that identify this language when they are left in a translation. English
    # has none: names, brands and acronyms keep Latin letters in any language.
    script: re.Pattern[str] | None


LANGUAGES: dict[str, Language] = {
    "ja": Language(code="ja", name="일본어", joiner="", script=JAPANESE_RESIDUE),
    "ko": Language(code="ko", name="한국어", joiner=" ", script=HANGUL_RESIDUE),
    "en": Language(code="en", name="영어", joiner=" ", script=None),
}

# The two directions that existed before 0.11.0. Their prompts, fingerprints, job ids,
# state folders and file names must stay exactly as they were. Every other direction
# carries its key in those names, so several subtitle languages of one video never
# share saved work or overwrite each other's results.
LEGACY_PAIRS = frozenset({"ja-ko", "ko-ja"})


@dataclass(frozen=True, slots=True)
class Direction:
    key: str
    source: str  # Whisper language code
    target: str
    source_name: str
    target_name: str
    label: str
    # Text of the *source* language that must not remain in a translation, or None
    # when its script cannot prove that (English).
    residue: re.Pattern[str] | None

    @property
    def legacy(self) -> bool:
        return self.key in LEGACY_PAIRS

    @property
    def identity_suffix(self) -> str:
        return "" if self.legacy else self.key


def _direction(source: str, target: str) -> Direction:
    first, second = LANGUAGES[source], LANGUAGES[target]
    return Direction(
        key=f"{source}-{target}",
        source=source,
        target=target,
        source_name=first.name,
        target_name=second.name,
        label=f"{first.name} → {second.name}",
        residue=first.script,
    )


DIRECTIONS: dict[str, Direction] = {
    item.key: item
    for item in (
        _direction(source, target)
        for source, target in (
            ("ja", "ko"),
            ("ko", "ja"),
            ("ja", "en"),
            ("en", "ja"),
            ("ko", "en"),
            ("en", "ko"),
        )
    )
}
DEFAULT_DIRECTION = "ja-ko"


def direction(key: str | None) -> Direction:
    """The direction for ``key`` (empty means the default); unknown keys are an error."""

    try:
        return DIRECTIONS[str(key or DEFAULT_DIRECTION)]
    except KeyError:
        raise ValueError(f"지원하지 않는 언어 방향입니다: {key}") from None


# --------------------------------------------------------------------------------------
# English left untranslated
# --------------------------------------------------------------------------------------

# Review reason written by the app (not by the model) for a suspect line.
UNTRANSLATED_REASON = "번역되지 않은 영어가 남았을 수 있습니다. 확인한 뒤 채택하거나 고치십시오."
MIN_UNTRANSLATED_WORDS = 3
COPIED_ENGLISH_RUN = 6
_LATIN_WORD = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)*")


def _latin_words(text: str) -> list[str]:
    return [word.casefold().replace("’", "'") for word in _LATIN_WORD.findall(text)]


def untranslated_english(
    source_text: str, translation: str, target: str, terms: Iterable[str] = ()
) -> bool:
    """Whether an English-to-``target`` line may have stayed in English.

    This is only a suspicion, so callers send the line to review instead of rejecting
    it: a title or a quoted phrase can legitimately stay in English. Glossary terms
    never count.
    """

    script = LANGUAGES[target].script
    if script is None:
        return False
    cleaned = translation
    for term in sorted((item for item in terms if item), key=len, reverse=True):
        cleaned = re.sub(re.escape(term), " ", cleaned, flags=re.IGNORECASE)
    if not script.search(translation) and len(_latin_words(cleaned)) >= MIN_UNTRANSLATED_WORDS:
        return True
    source = f" {' '.join(_latin_words(source_text))} "
    for stretch in script.split(cleaned):
        words = _latin_words(stretch)
        for start in range(len(words) - COPIED_ENGLISH_RUN + 1):
            if f" {' '.join(words[start : start + COPIED_ENGLISH_RUN])} " in source:
                return True
    return False
