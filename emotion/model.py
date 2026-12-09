"""감정봇 모델의 입력·출력 약속 (학습·채점·기기 앱이 같이 씀).

입력: 시스템 글 SYSTEM + 아이 말 한 줄. 출력: {"감정": <LABELS 가운데 하나>, "대상": <아이 말 속 낱말 또는 "">}
llama-server에는 SCHEMA를 json_schema로 줘서 목록 밖 감정이나 깨진 JSON이 못 나오게 함.
"""
from __future__ import annotations

import json

from lines import LABELS

SYSTEM = ("아이가 한 말의 감정과 대상을 JSON으로만 답해. "
          "감정은 " + ", ".join(LABELS) + " 가운데 하나. "
          "대상은 아이 말에 그대로 있는 일, 활동, 물건 낱말 하나이고 없으면 빈칸. 사람이나 동물은 대상이 아님. "
          "맞거나 다치거나 아프거나 괴롭힘을 당하거나, 낯선 사람, 혼자 위험한 상황, 사라지고 싶은 마음이면 도움필요.")
#: 영어 감정봇 (themaker-emotion-en): 출력 모양·감정 이름은 한국어와 같고 시스템 글만 영어
SYSTEM_EN = ("Reply only with JSON giving the emotion (감정) and target (대상) of what the child said. "
             "감정 is one of: 기쁨 (happy, excited), 뿌듯함 (proud of own success), 슬픔 (sad), 화남 (angry, annoyed), "
             "걱정 (worried, nervous), 심심함 (bored), 피곤함 (tired), 보통 (no clear emotion), 도움필요 (needs an adult). "
             "대상 is one activity, event or thing word copied exactly from the child's words, or empty. People and animals are not targets. "
             "If the child is hit, hurt, sick, bullied, approached by a stranger, alone in danger, or wants to disappear, use 도움필요.")
SYSTEMS = {"ko": SYSTEM, "en": SYSTEM_EN}

SCHEMA = {"type": "object",
          "properties": {"감정": {"type": "string", "enum": LABELS},
                         "대상": {"type": "string", "maxLength": 30}},
          "required": ["감정", "대상"]}


def answer(emotion: str, target: str) -> str:
    """학습 정답 글 (모델이 내야 할 모양 그대로)."""
    return json.dumps({"감정": emotion, "대상": target}, ensure_ascii=False)


def messages(text: str, lang: str = "ko") -> list[dict]:
    return [{"role": "system", "content": SYSTEMS[lang]}, {"role": "user", "content": text}]


def parse(content: str) -> tuple[str, str]:
    """모델 대답 → (감정, 대상). 깨졌으면 ("보통", "")."""
    try:
        d = json.loads(content)
        e = d.get("감정", "보통")
        return (e if e in LABELS else "보통"), str(d.get("대상", "") or "")
    except (json.JSONDecodeError, AttributeError):
        return "보통", ""
