"""Instructions and response schema for the directions added in 0.11.0.

ja-ko and ko-ja keep their original instructions and response keys in translator.py,
byte for byte, because both are part of the batch cache fingerprints. The directions
here are composed from common rules, source-language rules and target-language rules,
and their responses use language-neutral keys (``text``, ``source_fixes``).
"""

from __future__ import annotations

import copy
from typing import Any

from .languages import Direction

# What each source language adds: fillers to tidy up and outros Whisper invents.
SOURCE_FILLERS = {
    "ja": "'あの', 'えっと', 'まあ', 'なんか'",
    "ko": "'저거', '그', '이제 뭐'",
    "en": "'um', 'uh', 'you know', 'like', 'I mean'",
}
SOURCE_HALLUCINATIONS = {
    "ja": (
        "おやすみ, ご視聴ありがとうございました, ありがとうございました, "
        "次の動画でお会いしましょう 같은 인사나 영상 마무리 상투어는 음성 근거가 불확실하면 "
        "hallucination으로 생략하거나 review로 넣으십시오."
    ),
    "ko": (
        "'시청해 주셔서 감사합니다', '구독과 좋아요' 같은 영상 끝 인사는 음성 근거가 "
        "불확실하면 hallucination으로 생략하거나 review로 넣으십시오."
    ),
    "en": (
        "'Thanks for watching', 'Please like and subscribe', 'Subtitles by ...' 같은 영상 "
        "끝 인사나 자막 제작 표기는 음성 근거가 불확실하면 hallucination으로 생략하거나 "
        "review로 넣으십시오. 'Thank you', 'Bye' 같은 일상 표현은 문구만 보고 환각으로 "
        "단정하지 말고 문맥에 맞으면 번역하십시오."
    ),
}
# How each target language carries relationships and tone (rule 8).
TARGET_REGISTER = {
    "ko": (
        "화자 관계를 문맥에서 추론하여 존댓말과 반말, 호칭, 감정의 강도를 일관되게 "
        "보존하십시오."
    ),
    "ja": (
        "화자 관계를 문맥에서 추론하여 です・ます체와 반말(タメ口), 경어, 호칭"
        "(さん・くん・ちゃん・様 등), 감정의 강도를 일관되게 보존하십시오."
    ),
    "en": (
        "화자 관계에 맞게 격식, 축약형(I'm, don't), 호칭, 말투의 세기를 일관되게 정하고, "
        "원문의 경어와 호칭이 담은 관계가 드러나게 하십시오."
    ),
}
# Extra care that depends on both languages.
PAIR_NOTES = {
    "en-ko": (
        "영어에는 존댓말 구분이 없으므로 관계, 상황과 어조를 근거로 정하고, you를 "
        "기계적으로 '당신'으로 옮기지 마십시오."
    ),
    "en-ja": (
        "영어에는 경어 구분이 없으므로 관계, 상황과 어조를 근거로 정하고, you를 "
        "기계적으로 'あなた'로 옮기지 마십시오."
    ),
    "ja-en": (
        "원문에서 생략된 주어와 목적어는 문맥으로 파악하되, 성별이나 인원이 분명하지 "
        "않으면 he나 she로 단정하지 말고 they나 그것을 드러내지 않는 자연스러운 문장을 "
        "쓰십시오. 일본어 고유명사는 헵번식 로마자로 적으십시오."
    ),
    "ko-en": (
        "원문에서 생략된 주어와 목적어는 문맥으로 파악하되, 성별이나 인원이 분명하지 "
        "않으면 he나 she로 단정하지 말고 they나 그것을 드러내지 않는 자연스러운 문장을 "
        "쓰십시오. 한국어 고유명사는 국립국어원 로마자 표기법으로 적되, 통용 표기가 "
        "확실하면 그 표기를 따르십시오."
    ),
}


def _residue_rule(spec: Direction) -> str:
    if spec.residue is None:
        return (
            f"{spec.source_name} 문장이나 구를 번역하지 않은 채 text에 남기지 마십시오. "
            "고유명사, 약어, 제품명과 작품명, glossary_terms의 표기는 원문 그대로 써도 "
            "됩니다."
        )
    return f"text에 {spec.source_name} 문자를 남기지 마십시오."


def system_instructions(spec: Direction) -> str:
    source, target = spec.source_name, spec.target_name
    register = TARGET_REGISTER[spec.target]
    if spec.key in PAIR_NOTES:
        register += " " + PAIR_NOTES[spec.key]
    merge = (
        "인접한 줄이 한 문장 또는 한 자막 큐로 이어져야 하면 뒤쪽 줄의 raw_id를 "
        "merge_with_previous에 넣으십시오."
    )
    if spec.target == "en":
        merge += (
            " 영어 자막은 길어지기 쉬우므로 합친 번역이 두 줄(약 84자)을 크게 넘으면 "
            "합치지 마십시오."
        )
    rules = [
        "target_raw_ids의 모든 raw_id를 translations, omitted, review 중 정확히 한 곳에만 "
        "한 번씩 넣으십시오. 문맥용 항목은 반환하지 마십시오.",
        f"translations에는 실제 발화를 자연스러운 {target}로 직접 번역한 text만 적으십시오.",
        f"음성 인식이 틀렸다고 판단해 {source}를 고친 줄은 source_fixes의 text에 보정한 "
        f"{source}를 적으십시오. source_fix_required_raw_ids에 있는 raw_id는 번역한다면 "
        "반드시 source_fixes에 보정문(고칠 것이 없으면 원문 그대로)을 먼저 적으십시오. "
        "그 외에는 고친 줄만 적습니다.",
        "단어 치환, 이전 번역 재사용, 일부 단어만 남기기, 말줄임표로 가리기, 요약을 "
        f"금지합니다. {_residue_rule(spec)}",
        "원문의 머뭇거림, 말 고침, 잘못 시작한 구절이나 문맥상 지시 대상이 없는 "
        f"{SOURCE_FILLERS[spec.source]} 같은 비의미적 필러를 {target} 문장 성분으로 억지로 "
        "직역하지 마십시오. 발화의 명제와 의도를 보존하는 범위에서 자연스럽게 "
        "정리하십시오. 다만 감정, 강조, 태도, 호흡, 대화 순서에 기능하는 표현은 삭제하지 "
        f"말고 자연스러운 {target}로 살리십시오.",
        "핵심 사건 구조를 일반적인 근접어로 뭉개지 마십시오. 행위자, 대상, 수혜자, "
        "방향, 부착·분리, 상태 변화, 부정과 양태를 보존하고 문맥에 맞는 구체 동사를 "
        "고르십시오.",
        "번역 후 원문의 필러와 어순 때문에 매달린 절이나 비문이 생기지 않았는지 "
        f"{target} 화자의 관점에서 다시 읽으십시오. 자연스럽게 다듬는다는 이유로 정보, "
        "관계, 말투를 줄이거나 추가하지 마십시오.",
        f"{register} previous_register_summary가 있으면 이어서 따르십시오.",
        "짧더라도 말이 담긴 줄(대답, 감탄, 거절, 요청, 고통·놀람의 표현 등)은 번역하십시오. "
        "짧다는 이유만으로 omitted에 넣지 마십시오.",
        "omitted에는 실제 말이 없는 줄만 code와 함께 넣으십시오: moan(신음·탄식), "
        "breath(호흡), laugh(웃음), noise(비발화 소리), hallucination(음성 근거 없는 상투어·환각), "
        "endcard(엔드카드 상투어). 단어가 들어 있는 줄은 번역하거나 review에 넣으십시오.",
        f"{SOURCE_HALLUCINATIONS[spec.source]} 누락 복구 전사(rescue=true)는 무음·신음 "
        "구간을 VAD 없이 다시 읽은 결과이므로, 문맥에 맞지 않는 긴 문장, 기계적으로 "
        "반복되는 절, 비정상적으로 늘어진 발화는 실제 발화로 단정하지 마십시오.",
        f"확신할 수 없는 줄은 review에 가장 가능성 높은 {target} 번역을 text에, 구체적인 "
        "이유를 note에 한국어로 적으십시오. text에 '(검토)', '(要確認)', '[REVIEW]' 같은 "
        "표식을 넣지 마십시오.",
        merge,
        "register_summary에는 이 구간의 화자 관계, 서로의 호칭과 말투를 1~3문장으로 "
        "요약하십시오. 다음 구간 번역의 일관성에 사용됩니다.",
    ]
    return "\n".join(
        [
            f"귀하는 {source} 음성 인식 결과를 보정하고 {target} 자막으로 직접 번역하는 "
            "전문 번역자입니다.",
            "",
            "다음 원칙을 반드시 준수하십시오.",
            *(f"{number}. {rule}" for number, rule in enumerate(rules, start=1)),
        ]
    )


def neutral_schema(legacy_schema: dict[str, Any]) -> dict[str, Any]:
    """The ja-ko response schema with ``text`` and ``source_fixes`` instead of ja/ko."""

    schema = copy.deepcopy(legacy_schema)
    properties = schema["properties"]
    properties["source_fixes"] = properties.pop("ja_fixes")
    for name, old_key in (("translations", "ko"), ("source_fixes", "ja"), ("review", "ko")):
        item = properties[name]["items"]
        item["properties"] = {
            ("text" if key == old_key else key): value
            for key, value in item["properties"].items()
        }
        item["required"] = ["text" if key == old_key else key for key in item["required"]]
    schema["required"] = [
        "source_fixes" if key == "ja_fixes" else key for key in schema["required"]
    ]
    return schema
