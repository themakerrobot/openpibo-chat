"""code_cls.py: 값 다듬기, 학습 파일 만들기 (선생 기록을 가짜로), 파이썬 만들기 (기기 저장소가 있을 때만)."""
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not (ROOT / "data/code-units.jsonl").exists(), reason="data/code-units.jsonl 없음")


@pytest.fixture
def cc(monkeypatch):
    monkeypatch.chdir(ROOT)
    import code_cls
    return code_cls


def test_clean_values(cc):
    assert cc.clean_values("파이보", "motion_set_motion_dropdown", {"name": "wave1(물결·춤)"}, "춤") == {"name": "wave1"}
    assert cc.clean_values("파이보", "motion_set_motion_dropdown", {"name": "flying"}, "날아") == {}
    # 숫자 칸은 학생 말에 그 숫자가 있을 때만
    assert cc.clean_values("파이보", "motion_set_motor", {"no": "오른팔[2]", "pos": "30"}, "오른팔 30도") == \
        {"no": "오른팔[2]", "pos": "30"}
    assert cc.clean_values("파이보", "motion_set_motor", {"pos": "45"}, "오른팔 올려") == {}


def test_build(cc, tmp_path, monkeypatch):
    num = {uid.split(":")[-1]: k for k, uid in cc.sheet("파이보", blocks_only=True)[1].items()}
    log = tmp_path / "log.jsonl"
    recs = [{"key": "gen|파이보|motion_set_motion_dropdown", "device": "파이보", "block": "motion_set_motion_dropdown",
             "items": [f"춤 {i}번 추게 해줘" for i in range(6)] + ["손 흔들어"]},
            {"key": "none|파이보|0", "device": "파이보", "block": "없음", "items": ["오늘 급식 뭐야", "숙제 도와줘"]}]
    recs += [{"key": f"chk|파이보|춤 {i}번 추게 해줘", "pick": num["motion_set_motion_dropdown"], "값": {"name": "dance1"}}
             for i in range(6)]
    recs += [{"key": "chk|파이보|손 흔들어", "pick": num["motion_set_motor"], "값": {}},     # 선생이 다른 블록 → 뺌
             {"key": "chk|파이보|오늘 급식 뭐야", "pick": "없음", "값": {}}]                 # 숙제 도와줘는 검사 안 됨 → 뺌
    log.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
    monkeypatch.setattr(cc, "LOG", log)
    monkeypatch.setattr(cc, "OLD_LOG", tmp_path / "none.jsonl")
    monkeypatch.setattr(cc, "TRAIN", tmp_path / "train.jsonl")
    monkeypatch.setattr(cc, "TEST", tmp_path / "test.jsonl")
    monkeypatch.setattr(cc, "EXTRA", tmp_path / "no-extra.jsonl")
    cc.build(None)
    train = [json.loads(x) for x in (tmp_path / "train.jsonl").read_text(encoding="utf-8").splitlines()]
    test = [json.loads(x) for x in (tmp_path / "test.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(train) + len(test) == 7
    answers = [json.loads(t["messages"][-1]["content"]) for t in train]
    assert {"블록": "없음", "값": {}} in answers
    assert all(a["값"] == {"name": "dance1"} for a in answers if a["블록"] != "없음")
    assert "블록 목록" not in train[0]["messages"][0]["content"] and len(train[0]["messages"][0]["content"]) < 200


@pytest.mark.skipif(not Path(os.environ.get("PIBO_REPO", "~/openpibo-os.pibo")).expanduser()
                    .joinpath("ide/static/customblock.js").exists(), reason="기기 저장소 없음")
def test_python(cc):
    code = cc.python_of("파이보", "motion_set_motion_dropdown", {"name": "wave1"})
    assert "from openpibo.motion import Motion" in code and "motion.set_motion('wave1', 1)" in code
    assert "motion.set_motor(2, 30)" in cc.python_of("파이보", "motion_set_motor", {"no": "오른팔[2]", "pos": "30"})


def test_extra_valid(cc):
    """직접 쓴 보충 질문: 블록이 기기에 있고, 고르는 값은 목록 안, 실제 말투 시험과 같은 말 없음."""
    import re
    real = set()
    for f in ("mytest/code-real.jsonl", "mytest/code-real2.jsonl", "mytest/code-real3.jsonl"):
        real |= {re.sub(r"[\s.,!?~]", "", json.loads(x)["q"]) for x in (ROOT / f).read_text(encoding="utf-8").splitlines()}
    for line in (ROOT / "dataset/code-cls-extra.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        assert re.sub(r"[\s.,!?~]", "", r["q"]) not in real, r["q"]
        if r["block"] == "없음":
            continue
        u = cc.blocks(r["device"])[r["block"]]
        for f, v in r["values"].items():
            assert v in [lab for lab, _ in cc.dropdowns(u)[f]], r
