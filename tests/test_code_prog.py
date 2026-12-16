"""블록 프로그램(코딩 도우미 2단계): 씨앗이 IDE Blockly에 올라가는지, 시험 채점식이 정답 예시를 통과시키고 엉뚱한 것은 떨어뜨리는지,
가짜 openpibo가 센서 시나리오대로 도는지. node와 release/space-themaker/blockly/ 가 있어야 함."""
import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not shutil.which("node") or not (ROOT / "release/space-themaker/blockly/blockly_compressed.js").exists(),
                                reason="node 또는 Blockly 파일 없음")


@pytest.fixture
def cp(monkeypatch):
    monkeypatch.chdir(ROOT)
    import code_prog
    return code_prog


def test_seeds_run(cp):
    rows = [json.loads(x) for x in (ROOT / "dataset/code-prog-seed.jsonl").read_text(encoding="utf-8").splitlines()]
    for device in cp.DEVICES:
        mine = [(str(i), r["program"]) for i, r in enumerate(rows) if r["device"] == device]
        res = cp.run_programs(device, mine)
        bad = {k: v["error"] for k, v in res.items() if not v["ok"]}
        assert not bad, bad


def test_gold_passes_and_wrong_fails(cp):
    gold = {json.loads(x)["q"]: json.loads(x)["program"] for x in (ROOT / "mytest/code-prog-gold.jsonl").read_text(encoding="utf-8").splitlines()}
    for r in map(json.loads, (ROOT / "mytest/code-prog.jsonl").read_text(encoding="utf-8").splitlines()):
        b = cp.run_programs(r["device"], [("x", gold[r["q"]])])["x"]
        assert b["ok"], (r["q"], b.get("error"))
        assert cp.check_runs(b["python"], r["runs"])[0], r["q"]
        wrong = cp.run_programs(r["device"], [("x", [{"b": "speech_tts_play", "text": "음"}])])["x"]
        assert not cp.check_runs(wrong["python"], r["runs"])[0], r["q"]


def test_bad_programs_rejected(cp):
    res = cp.run_programs("파이브레인", [("a", [{"b": "motion_set_motion_dropdown", "name": "dance1"}]),   # 파이브레인에 몸 없음
                                         ("b", [{"b": "device_pibrain_button", "num": "SW1"}]),             # 값 블록을 줄에
                                         ("c", [{"b": "variables_set", "VAR": "숫자", "VALUE": 1}])])        # 변수 이름은 영어
    assert not any(r["ok"] for r in res.values())


def test_parse_program(cp):
    assert cp.parse_program('```json\n[{"b":"oled_show"}]\n```') == [{"b": "oled_show"}]
    assert cp.parse_program("모르겠어요") is None


def test_gold2_passes(cp):
    gold = {json.loads(x)["q"]: json.loads(x)["program"] for x in (ROOT / "mytest/code-prog2-gold.jsonl").read_text(encoding="utf-8").splitlines()}
    for r in map(json.loads, (ROOT / "mytest/code-prog2.jsonl").read_text(encoding="utf-8").splitlines()):
        b = cp.run_programs(r["device"], [("x", gold[r["q"]])])["x"]
        assert b["ok"] and cp.check_runs(b["python"], r["runs"])[0], r["q"]


def test_motion_words(cp):
    from code_prog_mock import run
    prog = cp.run_programs("파이보", [("x", [{"b": "motion_set_motion_dropdown", "name": "head_h", "cycle": 3}])])["x"]["python"]
    assert not cp.motion_words_ok("고개를 도리도리 세 번", run(prog)["trace"])
    prog = cp.run_programs("파이보", [("x", [{"b": "motion_set_motion_dropdown", "name": "no_h", "cycle": 3}])])["x"]["python"]
    assert cp.motion_words_ok("고개를 도리도리 세 번", run(prog)["trace"])


def test_schema_accepts_gold_rejects_made_up(cp):
    """체험 페이지·채점의 출력 스키마(code-prog.json): 정답 프로그램은 모두 통과, 지어낸 블록·동작 이름은 걸림."""
    jsonschema = pytest.importorskip("jsonschema")
    data = json.loads((ROOT / "release/space-themaker/code-prog.json").read_text(encoding="utf-8"))
    for d in cp.DEVICES:
        assert data["system"][d] == cp.system(d)
    files = ["dataset/code-prog-seed.jsonl", "mytest/code-prog-gold.jsonl", "mytest/code-prog2-gold.jsonl"]
    for f in files:
        for line in (ROOT / f).read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            devs = [r["device"]] if "device" in r else list(cp.DEVICES)
            assert any(not list(jsonschema.Draft202012Validator(data["schema"][d]).iter_errors(r["program"])) for d in devs), r["q"]
    v = jsonschema.Draft202012Validator(data["schema"]["파이보"])
    assert list(v.iter_errors([{"b": "motion_set_motion_dropdown", "name": "good_h"}]))
    assert list(v.iter_errors([{"b": "device_wake_up1"}]))
