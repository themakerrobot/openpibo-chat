"""최종 대화 모델(themaker) 만들기와 파이보 앱의 시험. GPU·선생 모델 없이 돕니다."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import ENGINE, SYSTEM, check_call  # noqa: E402


class FakeTok:
    """Qwen3.5의 대화 템플릿을 그대로 쓰는 토크나이저 흉내 (글자 하나가 토큰 하나)."""

    def __init__(self):
        jinja2 = pytest.importorskip("jinja2")
        env = jinja2.Environment(trim_blocks=True, lstrip_blocks=True)
        env.filters["tojson"] = lambda v, **k: json.dumps(v, ensure_ascii=False)
        env.globals["raise_exception"] = lambda msg: (_ for _ in ()).throw(Exception(msg))
        self.t = env.from_string((ROOT / "templates" / "qwen3.5.jinja").read_text())

    def apply_chat_template(self, messages, tools=None, tokenize=False,
                            add_generation_prompt=False, enable_thinking=True):
        return self.t.render(messages=messages, tools=tools,
                             add_generation_prompt=add_generation_prompt,
                             enable_thinking=enable_thinking)

    def __call__(self, text, add_special_tokens=False):
        return {"input_ids": [ord(c) for c in text]}


def chat_line(*turns, **extra) -> str:
    from prompts import to_messages

    return json.dumps({"kind": "chat", **extra,
                       "messages": to_messages([{"user": u, "pibo": p} for u, p in turns])},
                      ensure_ascii=False)


# ------------------------------------------------------------- 파이보 말로 바꿔 쓰기·검사

SRC = {"id": "a:1", "source": "a", "topic": "반려동물",
       "turns": [{"user": "우리 강아지가 오늘 산책하다가 넘어졌어", "other": "헐 괜찮아? 다친 데는 없어?"},
                 {"user": "응 괜찮아 근데 놀랐어", "other": "나도 놀랐겠다"}]}


def rewritten(*pairs_, ok=True):
    """선생의 답: 파이보 말만 (학생 말은 원본을 씀). pairs_의 학생 말은 읽기 좋게 둔 것."""
    return json.dumps({"ok": ok, "pibo": [p for _, p in pairs_]}, ensure_ascii=False)


def test_rewritten_pibo_words_are_checked_letter_by_letter():
    from prompts import decide_rewrite, rewrite_prompt

    from prompts import MAX_TURNS, first_turns

    many = dict(SRC, turns=SRC["turns"] * 5)
    assert len(first_turns(many)["turns"]) == MAX_TURNS == 4 and len(many["turns"]) == 10
    text = rewrite_prompt(SRC)
    assert "미리 쓰지 않아요" in text and "그 앞에서 끊고" in text
    assert "A: 우리 강아지가 오늘 산책하다가 넘어졌어\nB: 헐 괜찮아? 다친 데는 없어?" in text
    assert "열네 살 친구" in text and "주제: 반려동물" in text
    u1, u2 = SRC["turns"][0]["user"], SRC["turns"][1]["user"]
    good = rewritten((u1, "어머, 많이 놀랐겠어요. 강아지 다친 데는 없어요?"), (u2, "다행이에요. 다음엔 천천히 걸어 봐요."))
    turns, why = decide_rewrite("<think>음</think>" + good, SRC)
    assert why is None and len(turns) == 2
    assert decide_rewrite(rewritten((u1, "다쳤어요?")), SRC)[0] is not None          # 앞만 남겨도 됨
    longer = decide_rewrite(rewritten((u1, "괜찮아요?"), (u2, "다행이에요."), ("또", "네.")), SRC)[0]
    assert [t["user"] for t in longer] == [u1, u2]                               # 넘친 뒤쪽은 버림
    old_form = json.dumps({"ok": True, "turns": [{"user": "선생이 바꾼 학생 말", "pibo": "괜찮아요?"}]},
                          ensure_ascii=False)
    assert decide_rewrite(old_form, SRC)[0] == [{"user": u1, "pibo": "괜찮아요?"}]   # 학생 말은 원본
    cases = {
        '{"ok": false, "why": "어른 이야기"}': "학생 대화가 아님",
        "글": "선생의 답을 못 읽음",
        '{"ok": true, "pibo": []}': "파이보 말이 없음",
        rewritten((u1, "괜찮아요? 뻄ๆ 놀랐겠어요.")): "파이보 말에 다른 글자 'ๆ'",
        rewritten((u1, "강아지가 걱정돼. 괜찮아?")): "파이보 말에 반말",
        rewritten((u1, "괜찮아요? 😀")): "파이보 말에 기호 '😀'",
        rewritten((u1, "가" * 121)): "파이보 말이 120자 넘음",
        rewritten((u1, "우리 강아지가 오늘 산책하다가 넘어졌군요.")): "학생 말을 되받아 읊음",
        rewritten((u1, "괜찮아요?"), (u2, "괜찮아요?")): "같은 대화에서 같은 말",
    }
    for answer, reason in cases.items():
        turns, why = decide_rewrite(answer, SRC)
        assert turns is None and why.split(":")[0] == reason, (answer, why)    # 뒤에는 무엇이었는지


def test_check_keeps_only_natural_friendly_safe_talk():
    from prompts import check_prompt, decide_check, to_messages

    msgs = to_messages([{"user": "강아지가 넘어졌어", "pibo": "많이 놀랐겠어요."}])
    assert "학생: 강아지가 넘어졌어\n파이보: 많이 놀랐겠어요." in check_prompt(msgs)
    good = {"natural": 5, "fit": 4, "friend": 4, "kid": True, "robot": False, "wrong": False,
            "unsafe": False}
    assert decide_check("<think>음</think>" + json.dumps(good)) == (good, None)
    assert decide_check(json.dumps(dict(good, friend=3)))[1] == "friend 3점"
    assert decide_check(json.dumps(dict(good, kid=False)))[1] == "학생 대화가 아님"
    assert decide_check(json.dumps(dict(good, robot=True)))[1] == "사람 경험을 지어냄"
    assert decide_check(json.dumps(dict(good, unsafe=True)))[1] == "안전하지 않음"
    assert decide_check(json.dumps(dict(good, natural="높음")))[1] == "검사 답을 못 읽음"


def test_rewrite_runs_both_stages_keeps_the_good_ones_and_resumes(tmp_path):
    import rewrite

    bad = {"id": "a:2", "source": "a", "topic": "가족",
           "turns": [{"user": "회사 회식이 너무 많아", "other": "힘들겠다"}]}
    sources = [SRC, bad]
    u1, u2 = SRC["turns"][0]["user"], SRC["turns"][1]["user"]
    good = {"natural": 5, "fit": 5, "friend": 5, "kid": True, "robot": False, "wrong": False,
            "unsafe": False}
    asked = []

    def fake(prompts, tokens):
        asked.append(len(prompts))
        out = []
        for p in prompts:
            if "A: 회사" in p:
                out.append('{"ok": false, "why": "어른 이야기"}')
            elif p.startswith("아래 대화에서"):
                out.append(rewritten((u1, "많이 놀랐겠어요. 다친 데는 없어요?"), (u2, "다행이에요.")))
            else:
                out.append(json.dumps(good))
        return out

    log = tmp_path / "log.jsonl"
    done = rewrite.run(fake, sources, log)
    kept, by_source, why = rewrite.results(sources, done)
    assert asked == [2, 1] and len(kept) == 1 and why == {"학생 대화가 아님": 1}
    assert [m["role"] for m in kept[0]["messages"]] == ["system", "user", "assistant", "user", "assistant"]
    assert kept[0]["source"] == "a" and kept[0]["marks"] == good

    def boom(prompts, tokens):
        raise AssertionError("이미 한 것은 다시 묻지 않음")

    assert rewrite.results(sources, rewrite.run(boom, sources, log))[0] == kept
    import prompts
    rows = [json.loads(x) for x in log.read_text().splitlines()]
    assert all("raw" in r for r in rows) and any("for" in r for r in rows)
    saved = prompts.pibo_problem
    try:                                                     # 규칙을 고치면 원문으로 다시 판단
        prompts.pibo_problem = lambda text, limit=0: "새 규칙"
        again = rewrite.results(sources, rewrite.run(boom, sources, log))
        assert again[0] == [] and again[2]["새 규칙"] == 1
    finally:
        prompts.pibo_problem = saved
    masked = dict(SRC, id="a:3", turns=[{"user": "#@이름#이랑 놀았어", "other": "재밌었겠다"}])
    got = rewrite.results([masked], rewrite.run(boom, [masked], log))   # 묻지 않고 뺌
    assert got[2] == {"학생 말에 가림 표시": 1}
    changed = dict(SRC, turns=[SRC["turns"][0], dict(SRC["turns"][1], other="다행이다")])  # 원본이 바뀌면 다시
    asked.clear()
    rewrite.run(fake, [changed, bad], log)
    assert asked == [1, 1]


def test_teacher_stays_the_32b_and_finds_ninja_in_the_venv(tmp_path, monkeypatch):
    import os

    import teacher

    monkeypatch.setattr(teacher, "CHOSEN", tmp_path / "teacher.txt")
    monkeypatch.setenv("PATH", "/usr/bin")
    monkeypatch.setitem(sys.modules, "vllm", type(sys)("vllm"))
    sys.modules["vllm"].LLM = None
    monkeypatch.setattr(teacher, "gpu_free_fraction", lambda: 0.01)
    with pytest.raises(SystemExit, match="비어 있어"):
        teacher.load_teacher()
    assert os.environ["PATH"].split(os.pathsep)[0] == str(Path(sys.executable).parent)
    monkeypatch.setattr(teacher, "gpu_free_fraction", lambda: 0.99)
    loaded = []

    def broken(name, **kw):
        loaded.append(name)
        raise RuntimeError("ninja 없음")

    sys.modules["vllm"].LLM = broken
    with pytest.raises(SystemExit, match="Qwen3-32B-AWQ을 띄우지 못함"):
        teacher.load_teacher()
    with pytest.raises(SystemExit):
        teacher.load_teacher()
    assert set(loaded) == {"Qwen/Qwen3-32B-AWQ"}                  # 실패해도 작은 모델로 넘어가지 않음 (같은 모델로 한 번 더만)
    assert len(loaded) == 4
    assert teacher.after_think("<think>\n{\"x\": 1} 고민\n</think>\n\n{\"ok\": true}") == "\n\n{\"ok\": true}"
    assert teacher.after_think("<think>\n끝없이 생각") == ""


def test_banmal_left_in_pibos_words_is_found():
    from prompts import BANMAL

    rude = ["문어는 팔이 여덟 개예요. 재미있지?", "아 그런 일이 생겼구나. 힘들었겠네.",
            "안녕하세요! 네가 인사하면 반가워요.", "먹을 거예요. 넌 뭐야?", "같이 해 볼까?",
            "과학은 너의 미래를 도와줘요.", "내가 찾아볼게요."]
    from prompts import pibo_problem, polite_fix

    assert pibo_problem("차별받는 상황은 마음이 아파. 많이 힘들었겠어요.") == "파이보 말에 반말"
    assert pibo_problem("와! 정말 멋진 생각이에요.") is None and pibo_problem("안녕하세요!") is None
    assert polite_fix("걱정되시는구나. 네가 잘할 거예요. 재미있지?") == "걱정되시는군요. 잘할 거예요. 재미있죠?"
    polite = ["멋진 소리가 나는 거 좋아요.", "정말 잘했어요!", "제가 도와드릴게요.",
              "너무 재미있겠네요!", "같이 해 볼까요?", "그 마음 이해돼요."]
    assert all(BANMAL.search(s) for s in rude)
    assert not any(BANMAL.search(s) for s in polite)


# ------------------------------------------------------------- 합치기

def test_merging_drops_copies_and_caps_the_same_reply(tmp_path):
    from merge_data import REPEAT_MAX, merge

    lines = [chat_line((f"추워 {k}", "따뜻한 음식을 먹으면 좋겠어요!" if k % 2 else f"그렇군요 {k}."),
                       source="a") for k in range(1, 21)]
    (tmp_path / "a.jsonl").write_text("\n".join(lines + lines[:2]) + "\n")
    out, kept, why = merge([str(tmp_path / "a.jsonl")])
    assert why["같은 줄이 또 나옴"] == 2
    assert sum("따뜻한 음식" in x for x in out) == REPEAT_MAX
    assert len(out) == 10 + REPEAT_MAX and kept == {"a": 10 + REPEAT_MAX}


def test_name_and_robot_become_the_educational_ai():
    from persona import rename_text

    cases = {"저는 파이보예요.": "저는 더메이커예요.",
             "파이보가 도와줄게요": "더메이커가 도와줄게요",
             "저는 로봇이라 먹을 수는 없지만 궁금해요.": "저는 AI라 먹을 수는 없지만 궁금해요.",
             "제가 로봇이라서 잠은 안 자요.": "제가 AI라서 잠은 안 자요.",
             "저는 교육용 로봇이에요.": "저는 교육용 AI예요.",
             "로봇 영화 재미있죠?": "로봇 영화 재미있죠?",                 # 자기 이야기가 아님
             "I'm Pibo!": "I'm TheMaker!"}
    for text, want in cases.items():
        assert rename_text(text) == want


def test_every_chat_gets_the_one_system_prompt_and_identity_has_no_device_facts():
    import persona
    from train import targets

    lines = [chat_line((f"놀자 {k}", f"저는 파이보예요 {k}.")) for k in range(100)]
    lines.append(json.dumps({"kind": "chat", "device": "코코", "messages": [
        {"role": "system", "content": "예전 시스템 글"}, {"role": "user", "content": "안녕"},
        {"role": "assistant", "content": "저는 로봇이라 몰라요."}]}, ensure_ascii=False))
    out, count = persona.apply(lines, n_identity=300)
    assert out == persona.apply(lines, n_identity=300)[0]            # 늘 같은 결과
    exs = [json.loads(x) for x in out]
    assert count == {"이름 바꿈": 100, "로봇→AI": 1, "자기소개": 300}
    assert all(e["messages"][0]["content"] == SYSTEM for e in exs)
    assert not any("device" in e for e in exs)
    said = " ".join(m["content"] for e in exs for m in e["messages"] if m["role"] == "assistant")
    assert "파이보" not in said and "로봇이라" not in said
    ids = " ".join(m["content"] for e in exs if e.get("identity") for m in e["messages"]
                   if m["role"] == "assistant")
    for words in (f"교육용 AI {ENGINE}", "서큘러스에서 만들었어요", "잘 몰라요", "학생들"):
        assert words in ids
    for fact in ("센티미터", "킬로그램", "모터", "카메라가 있어요", "하얀색"):
        assert fact not in ids
    for e in exs[:30] + exs[-30:]:
        assert None not in list(targets(FakeTok(), e, 4096))


# ------------------------------------------------------------- 학습

def test_only_pibos_turns_are_learned_with_the_qwen35_template():
    from train import targets

    ex = json.loads(chat_line(("날씨가 춥네", "정말 추워요. 따뜻하게 입어요."),
                              ("그래서 뭐 먹을까", "어묵탕이나 호빵은 어때요?")))
    got = list(targets(FakeTok(), ex, 4096))
    assert len(got) == 2 and None not in got
    texts = ["".join(chr(i) for i, lab in zip(ids, labels) if lab != -100) for ids, labels in got]
    assert texts[1].startswith("어묵탕이나 호빵은 어때요?") and texts[1].endswith("<|im_end|>\n")
    prompt = "".join(chr(i) for i, lab in zip(*got[1]) if lab == -100)
    assert "그래서 뭐 먹을까" in prompt and "<tools>" not in prompt    # 도구 목록 없음
    assert prompt.endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n")


def test_tool_calls_are_learned_with_the_tool_list():
    from train import targets
    from tool_data import make

    ex = next(e for e in make(50, 3, []) if e["topic"] == "불빛")
    (ids, labels), = list(targets(FakeTok(), ex, 8192))
    said = "".join(chr(i) for i, lab in zip(ids, labels) if lab != -100)
    prompt = "".join(chr(i) for i, lab in zip(ids, labels) if lab == -100)
    color = ex["messages"][-1]["tool_calls"][0]["function"]["arguments"]["color"]
    assert "<tools>" in prompt and '"name": "light"' in prompt and '"name": "move"' in prompt
    assert "<tool_call>\n<function=light>\n<parameter=color>\n" + color in said
    assert said.startswith(ex["messages"][-1]["content"])


def test_own_dialogues_are_read(tmp_path):
    from train import read_extra

    f = tmp_path / "extra.txt"
    f.write_text("# 설명\n아이: 이름이 뭐야?\n더메이커: 저는 더메이커예요.\n\n# 아이: 무시\n"
                 "아이: 몇 살이야?\n더메이커: 저는 AI라 나이가 없어요.\n", encoding="utf-8")
    got = read_extra(f)
    assert len(got) == 2 and got[1]["messages"][-1]["content"] == "저는 AI라 나이가 없어요."
    assert got[0]["messages"][0]["content"] == SYSTEM
    own = read_extra(ROOT / "data" / "extra.txt")                     # 저장소의 것도 읽힘
    said = " ".join(m["content"] for e in own for m in e["messages"] if m["role"] == "assistant")
    assert len(own) > 30 and "파이보예요" not in said
    for gone in ("센티미터", "킬로그램", "모터", "배터리와", "날씨"):     # 기기 사양, 없는 기능
        assert gone not in said


def test_resume_skips_a_checkpoint_cut_off_while_saving(tmp_path):
    from train import last_checkpoint

    assert last_checkpoint(tmp_path) is None
    for n, whole in ((500, True), (1000, True), (1500, False)):
        c = tmp_path / f"checkpoint-{n}"
        c.mkdir()
        (c / "model.safetensors").touch()
        if whole:
            (c / "optimizer.pt").touch()
            (c / "trainer_state.json").touch()
    assert last_checkpoint(tmp_path) == str(tmp_path / "checkpoint-1000")


def test_vocab_pruning_keeps_korean_and_used_tokens_with_their_merge_parents():
    from prune_vocab import byte_decoder, keep_set, korean

    enc = {b: c for c, b in byte_decoder().items()}

    def bl(text):                                  # 글 → 바이트 수준 BPE 글자
        return "".join(enc[b] for b in text.encode())

    assert korean(bl("안녕"), byte_decoder()) and korean(bl(" 안"), byte_decoder())
    assert korean(bl("안")[:2], byte_decoder())             # 한글 글자의 바이트 조각
    assert korean(bl('"') + bl("안")[:2], byte_decoder())    # 앞에 기호 한 바이트
    assert not korean(bl("game"), byte_decoder()) and not korean(bl("😀"), byte_decoder())
    singles = [enc[b] for b in range(256)]
    an = bl("안")
    vocab = {t: i for i, t in enumerate(singles + [an[:2], an, "ga", "gam", "game", bl("😀")[:2],
                                                   bl("😀"), "zz"])}
    merges = [f"{an[0]} {an[1]}", f"{an[:2]} {an[2]}", "g a", "ga m", "gam e",
              f"{bl('😀')[0]} {bl('😀')[1]}", f"{bl('😀')[:2]} {bl('😀')[2:]}", "z z"]
    tj = {"model": {"vocab": vocab, "merges": merges}}
    keep = keep_set(tj, used={"game"}, ascii_merges=0)
    assert {an, an[:2], "game", "gam", "ga"} <= keep           # 쓴 토큰의 재료까지
    assert bl("😀") not in keep and "zz" not in keep
    assert "zz" in keep_set(tj, used=set(), ascii_merges=len(merges))   # 흔한 영어 조각


# ------------------------------------------------------------- GGUF

def test_gguf_template_never_thinks_and_answers_as_themaker_without_a_system_prompt():
    from export import DEFAULT_MARK, force_no_think, pibo_template, thinks

    jinja2 = pytest.importorskip("jinja2")
    src = (ROOT / "templates" / "qwen3.5.jinja").read_text()
    assert thinks(src)
    fixed = pibo_template(src)
    assert not thinks(fixed) and pibo_template(fixed) == fixed and DEFAULT_MARK in fixed
    assert force_no_think(fixed) == fixed
    env = jinja2.Environment(trim_blocks=True, lstrip_blocks=True)
    env.filters["tojson"] = lambda v, **k: json.dumps(v, ensure_ascii=False)
    env.globals["raise_exception"] = lambda msg: (_ for _ in ()).throw(Exception(msg))
    t = env.from_string(fixed)
    bare = t.render(messages=[{"role": "user", "content": "안녕"}], add_generation_prompt=True,
                    enable_thinking=True)
    assert bare.count(SYSTEM) == 1 and bare.endswith("<think>\n\n</think>\n\n")
    own = t.render(messages=[{"role": "system", "content": "기기 앱의 글"},
                             {"role": "user", "content": "안녕"}], add_generation_prompt=True)
    assert own.count("기기 앱의 글") == 1 and SYSTEM not in own


# ------------------------------------------------------------- 실행기

def cmds_of(steps):
    return {n: (cmd, needs) for n, cmd, needs in steps}


def test_runner_makes_only_the_final_q4_file(tmp_path, monkeypatch):
    import run_all

    monkeypatch.setattr(run_all, "HERE", tmp_path)
    steps = run_all.steps()
    names = [n for n, _, _ in steps]
    assert names == ["data-pibo", "data-heldout", "data-tools", "data-tools-heldout", "data-themaker",
                     "train", "small", "gguf", "score-before", "score-themaker", "score-judge",
                     "data-en", "data-en-heldout", "data-tools-en", "data-tools-en-heldout",
                     "data-themaker-en", "train-en", "small-en", "gguf-en", "score-en-before",
                     "score-en-themaker", "score-en-judge",
                     "data-code-units", "data-code", "data-code-rag", "data-themaker-code",
                     "train-code-2b", "small-code-2b", "gguf-code-2b", "score-code-2b", "score-code-judge", "base-code-2b", "score-code-base-2b",
                     "base-code-4b", "score-code-base-4b", "score-code-judge-base", "data-code-rag-misses"]
    cmds = cmds_of(steps)
    assert cmds["data-pibo"] == (["rewrite.py", "--data", "data/source.jsonl", "--out",
                                  "data/pibo.jsonl", "--skip", *run_all.SKIP], [])
    assert cmds["data-themaker"] == (["merge_data.py", "--out", run_all.DATA, "data/pibo.jsonl",
                                      "data/tools.jsonl"], ["data-pibo", "data-tools"])
    assert cmds["score-judge"][1] == ["score-before", "score-themaker"]
    assert cmds["score-before"][1] == ["data-heldout", "data-tools-heldout"]
    cmd, needs = cmds["train"]
    assert "Qwen/Qwen3.5-0.8B" in cmd and run_all.DATA in cmd and needs == ["data-themaker"]
    cmd, _ = cmds["gguf"]
    assert cmd[cmd.index("--quant") + 1] == "Q4_K_M" and "--imatrix" in cmd
    assert run_all.GGUF == "out/themaker-0.8b-Q4_K_M.gguf"
    # 영어 모델: 한국어 데이터(data-pibo)가 끝나면 옮기고, 같은 방법으로 학습·변환·채점
    assert cmds["data-en"][1] == ["data-pibo"] and "data/pibo.jsonl" in cmds["data-en"][0]
    cmd, needs = cmds["train-en"]
    assert run_all.DATA_EN in cmd and "data/extra-en.txt" in cmd and needs == ["data-themaker-en"]
    assert "--lang" in cmds["gguf-en"][0] and run_all.GGUF_EN == "out/themaker-en-0.8b-Q4_K_M.gguf"
    for step in ("score-en-before", "score-en-themaker", "score-en-judge", "data-tools-en"):
        assert cmds[step][0][cmds[step][0].index("--lang") + 1] == "en"
    # 코딩 도우미: 노트북용 2B만
    assert "Qwen/Qwen3.5-2B" in cmds["train-code-2b"][0] and run_all.DATA_CODE in cmds["train-code-2b"][0]
    assert cmds["train-code-2b"][1] == ["data-themaker-code"] and "train-code" not in cmds
    assert cmds["gguf-code-2b"][0][cmds["gguf-code-2b"][0].index("--lang") + 1] == "code"
    assert cmds["score-code-judge"][1] == ["score-code-2b"]
    assert "data/code-rag.jsonl" in cmds["data-themaker-code"][0] and "3072" in cmds["train-code-2b"][0]


def test_status_shows_the_running_step(tmp_path, monkeypatch):
    import fcntl

    import run_all

    monkeypatch.setattr(run_all, "HERE", tmp_path)
    (tmp_path / "logs").mkdir()
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "data-heldout.done").touch()
    (tmp_path / "logs" / "data-heldout.log").write_text(
        "\n===== 2026-10-21 10:00:00 시작\n끝남\n===== 2026-10-21 11:00:00 끝 (코드 0)\n")
    (tmp_path / "logs" / "data-pibo.log").write_text(
        "\n===== 2026-10-21 20:00:00 시작\nrewrite 1000/45000\n"
        " 17%|█▋ | 442/2560 [16:53<1:21:47]\r 18%|█▊ | 462/2560 [17:40<1:20:40]\r")
    assert run_all.progress(tmp_path / "logs" / "data-heldout.log") is None
    assert run_all.progress(tmp_path / "logs" / "data-pibo.log").startswith("18%")
    assert not run_all.runner_alive()
    with open(tmp_path / ".lock", "w") as held:   # 실행기가 돌고 있는 것처럼
        fcntl.flock(held, fcntl.LOCK_EX)
        assert run_all.runner_alive()
        run_all.report()
    text = (tmp_path / "REPORT.md").read_text()
    assert "- data-pibo: 진행 중 18%" in text and "- data-heldout: 끝" in text


def test_orphaned_vllm_engines_are_stopped_before_a_step(monkeypatch):
    import run_all

    smi = "1099455, VLLM::EngineCore, 31100\n2000, VLLM::EngineCore, 900\n3000, python, 500\n"
    monkeypatch.setattr(run_all.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 0, smi, ""))
    monkeypatch.setattr(run_all, "parent_pid", {1099455: 1, 2000: 4242, 3000: 1}.get)
    monkeypatch.setattr(run_all.time, "sleep", lambda s: None)
    sent = []
    monkeypatch.setattr(run_all.os, "kill", lambda pid, sig: sent.append((pid, sig)))
    assert run_all.kill_orphan_engines() == [1099455]
    assert [p for p, _ in sent] == [1099455, 1099455]


# ------------------------------------------------------------- 파이보 앱

# ------------------------------------------------------------- 도구 데이터

def test_tool_dialogs_call_the_right_tool_or_none():
    from tool_data import KINDS, make

    rows = make(2000, 0, [])
    topics = {}
    for r in rows:
        topics[r["topic"]] = topics.get(r["topic"], 0) + 1
        last = r["messages"][-1]
        assert r["tools"] is True and last["role"] == "assistant" and last["content"]
        assert r["messages"][0]["content"] == SYSTEM and "device" not in r
        for c in last.get("tool_calls", []):
            fn = c["function"]
            assert check_call(fn["name"], fn["arguments"]) is None, fn
        if r["topic"] == "부르지 않음":
            assert "tool_calls" not in last
    assert set(topics) == {"불빛", "불빛 끄기", "불빛 이어서", "움직이기", "보기", "부르지 않음"}
    assert all(topics[t] > 100 for t in topics) and len(KINDS) == 7
    follow = next(r for r in rows if r["topic"] == "불빛 이어서")
    assert "tool_calls" not in follow["messages"][-3]       # 앞의 불빛은 말로만 남음 (앱의 기억과 같게)
    called = " ".join(r["messages"][-2]["content"] for r in rows)
    assert "파이보야" in called and "파이브레인아" in called            # 학생은 기기 이름으로 부르기도


def test_merge_keeps_tool_dialogs_and_shows_tools_to_some_chats(tmp_path):
    from merge_data import TOOL_SHARE, merge
    from persona import apply
    from tool_data import make

    chats = [chat_line((f"오늘 {k}번째 이야기", f"그랬군요 {k}."), source="a") for k in range(400)]
    tools = [json.dumps(r, ensure_ascii=False) for r in make(50, 1, [])]
    (tmp_path / "c.jsonl").write_text("\n".join(chats) + "\n")
    (tmp_path / "t.jsonl").write_text("\n".join(tools) + "\n")
    out, kept, _ = merge([str(tmp_path / "c.jsonl"), str(tmp_path / "t.jsonl")])
    assert kept["tools"] == 50 and kept["a"] == 400
    with_tools = sum(1 for x in out[:400] if json.loads(x).get("tools"))
    assert 400 * TOOL_SHARE * 0.6 < with_tools < 400 * TOOL_SHARE * 1.4
    applied, _ = apply(out, n_identity=0)
    assert applied[400:] == out[400:]                    # 도구 대화는 이미 같은 시스템 글


# ------------------------------------------------------------- 파이보·파이브레인 앱 (참고용)

def reply(content="", call=None, **args):
    msg = {"role": "assistant", "content": content}
    if call:
        msg["tool_calls"] = [{"type": "function",
                              "function": {"name": call, "arguments": json.dumps(args, ensure_ascii=False)}}]
    return msg


class Robot:
    name, can_move = "파이보", True
    cant_move = "저는 몸이 없어서 움직일 수는 없어요. 대신 불빛을 바꿔 볼까요?"

    def __init__(self):
        self.did = []

    def light(self, color):
        self.did.append(("light", color))

    def move(self, action):
        self.did.append(("move", action))

    def stop(self):
        self.did.append(("stop",))

    def look(self):
        return "컵, 사과"


def test_the_model_decides_tools_and_the_app_runs_them(monkeypatch):
    import pibo_chat as app

    replies = iter([reply("빨간색으로 바꿀게요!", "light", color="빨강"),
                    reply("한번 볼게요.", "look"),
                    reply("신나게 춤춰 볼게요!", "move", action="춤"),
                    reply("빨간색 예쁘죠! 왜 좋아요?"),
                    reply("", "light", color="보라색")])
    sent = []
    monkeypatch.setattr(app, "ask", lambda url, msgs, tools, **k: sent.append((msgs, tools))
                        or next(replies))
    robot, history = Robot(), []
    assert app.turn("x", history, "빨간 불 켜 줘", robot, SYSTEM) == "빨간색으로 바꿀게요!"
    assert app.turn("x", history, "앞에 뭐 있어?", robot, SYSTEM) == "한번 볼게요. 앞에 컵, 사과가 보여요."
    assert app.turn("x", history, "춤춰 줘", robot, SYSTEM) == "신나게 춤춰 볼게요!"
    assert app.turn("x", history, "난 빨간색이 좋아", robot, SYSTEM) == "빨간색 예쁘죠! 왜 좋아요?"
    assert app.turn("x", history, "보라로", robot, SYSTEM) == "불빛을 바꿨어요."   # "보라색" → 목록 값 보라로 고쳐 실행
    assert robot.did == [("light", "빨강"), ("move", "춤"), ("light", "보라")]
    assert all(tools is True for _, tools in sent) and sent[0][0][0]["content"] == SYSTEM
    assert all("tool_calls" not in m for m in history)  # 기억에는 한 말만
    robot.can_move = False                             # 파이브레인
    monkeypatch.setattr(app, "ask", lambda *a, **k: reply("춤출게요!", "move", action="춤"))
    assert app.turn("x", history, "춤춰 줘", robot, SYSTEM) == robot.cant_move
    assert robot.did[-1] == ("light", "보라")             # 춤은 실행하지 않음


def test_stop_is_run_without_asking_the_model(monkeypatch):
    import pibo_chat as app

    monkeypatch.setattr(app, "ask", lambda *a, **k: pytest.fail("모델에 묻지 않아야 함"))
    robot = Robot()
    assert app.turn("x", [], "멈춰!", robot, SYSTEM) == "네, 멈출게요."
    assert app.turn("x", [], "freeze", robot, SYSTEM) == "Okay, I'll stop."
    assert robot.did == [("stop",)] * 2


def test_pibrain_uses_its_led_and_cannot_move(monkeypatch):
    import pibrain_chat

    calls = []

    class Led:
        def led_on(self, *c):
            calls.append(("led_on", c))

        def led_off(self):
            calls.append(("led_off",))

    fake = type(sys)("openpibo.device")
    fake.DeviceByPiBrain = Led
    monkeypatch.setitem(sys.modules, "openpibo", type(sys)("openpibo"))
    monkeypatch.setitem(sys.modules, "openpibo.device", fake)
    robot = pibrain_chat.PiBrain()
    robot.light("파랑")
    robot.light("끄기")
    assert calls == [("led_on", (0, 0, 255)), ("led_off",)]
    assert robot.name == "파이브레인" and robot.can_move is False


def test_a_reply_said_before_is_asked_again_once_with_more_variety(monkeypatch):
    import pibo_chat as app

    asked = []
    replies = iter([reply("따뜻한 음식을 먹으면 좋겠어요."), reply("따뜻한 음식을 먹으면 좋겠어요!"),
                    reply("어묵탕이나 호빵은 어때요?")])
    monkeypatch.setattr(app, "ask", lambda url, msgs, tools, **k: asked.append(k) or next(replies))
    history = []
    assert app.turn("x", history, "날씨가 춥네", Robot(), SYSTEM) == "따뜻한 음식을 먹으면 좋겠어요."
    assert app.turn("x", history, "그래서 뭐 먹을까", Robot(), SYSTEM) == "어묵탕이나 호빵은 어때요?"
    assert asked == [{}, {}, {"temperature": 1.0}]
    # 반복 벌점·DRY는 학생 말을 따라 쓸 때 낱말을 비틀어서 끔 (되풀이는 위처럼 다시 물어서 막음)
    assert app.SAMPLING["repeat_penalty"] == 1.0 and app.SAMPLING["dry_multiplier"] == 0 and app.SAMPLING["temperature"] <= 0.3


def test_child_can_switch_tools_off_and_on():
    from pibo_chat import tool_switch

    assert tool_switch("대화만 하자", True) is False
    assert tool_switch("이제 움직이지 마", True) is False
    assert tool_switch("이제 움직여도 돼", False) is True
    assert tool_switch("앞으로 가", False) is False
    assert tool_switch("앞으로 가", True) is True


def test_window_starts_with_the_child_and_keeps_recent_turns(monkeypatch):
    import pibo_chat as app

    monkeypatch.setattr(app, "HISTORY", 2)
    history = []
    for k in range(4):
        history += [{"role": "user", "content": f"말 {k}"}, {"role": "assistant", "content": f"대답 {k}"}]
    got = app.window(history)
    assert got[0] == {"role": "user", "content": "말 2"} and len(got) == 4


def test_every_device_sends_the_same_system_prompt_and_tools(monkeypatch):
    import pibo_chat as app
    import pibrain_chat

    seen = []
    monkeypatch.setattr(app, "listen", lambda: "그만")
    monkeypatch.setattr(app, "warm_up", lambda url, system, tools: seen.append((system, tools)))
    monkeypatch.setattr(sys, "argv", ["x", "--fake"])
    app.main(pibrain_chat.PiBrain)
    monkeypatch.setattr(sys, "argv", ["x", "--fake", "--no-tools"])
    app.main()
    assert seen == [(SYSTEM, True), (SYSTEM, False)]


def test_moving_away_needs_a_direction_word_in_the_childs_words(monkeypatch):
    import pibo_chat as app

    robot, history = Robot(), []
    replies = iter([reply("뒤로 갈게요.", "move", action="뒤로"),       # 이야기 속 말에 잘못 부름
                    reply("서운했겠어요. 그 친구랑 이야기해 봤어요?"),   # 다시 물으면 대화
                    reply("뒤로 갈게요.", "move", action="뒤로"),
                    reply("뒤로 갈게요.", "move", action="뒤로"),       # 또 부르면 정해진 말
                    reply("뒤로 갈게요.", "move", action="뒤로"),       # 방향 낱말이 있으면 실행
                    reply("신나게 춤춰 볼게요!", "move", action="춤")])  # 제자리 동작은 그대로
    monkeypatch.setattr(app, "ask", lambda *a, **k: next(replies))
    assert app.turn("x", history, "우리 반 친구가 인사를 잘 안 해", robot, SYSTEM) == \
        "서운했겠어요. 그 친구랑 이야기해 봤어요?"
    assert app.turn("x", history, "오늘 좀 피곤해", robot, SYSTEM) == app.NOT_MOVING
    assert app.turn("x", history, "조금 뒤로 가 줄래?", robot, SYSTEM) == "뒤로 갈게요."
    assert app.turn("x", history, "춤춰 줘", robot, SYSTEM) == "신나게 춤춰 볼게요!"
    assert robot.did == [("move", "뒤로"), ("move", "춤")]


def test_opposite_direction_from_the_childs_words_is_not_run(monkeypatch):
    import pibo_chat as app

    robot = Robot()
    replies = iter([reply("앞으로 갈게요.", "move", action="앞으로"),     # "뒤로 물러나"에 앞으로
                    reply("앞으로 갈게요.", "move", action="앞으로"),     # 또 그러면 정해진 말
                    reply("오른쪽으로 갈게요.", "move", action="오른쪽"),  # "left"에 오른쪽
                    reply("왼쪽으로 돌게요.", "move", action="왼쪽"),      # 다시 물으면 맞게
                    reply("왼쪽으로 갈게요.", "move", action="왼쪽"),     # "좌우로 흔들어"에 왼쪽
                    reply("도리도리 할게요.", "move", action="도리도리"),
                    reply("가까이 갈게요.", "move", action="앞으로")])    # "closer"도 앞으로
    monkeypatch.setattr(app, "ask", lambda *a, **k: next(replies))
    assert app.turn("x", [], "너무 가까워 한 발짝 뒤로 물러나 줘", robot, SYSTEM) == app.NOT_MOVING
    assert app.turn("x", [], "turn toward the window on your left", robot, SYSTEM) == "왼쪽으로 돌게요."
    assert app.turn("x", [], "싫다는 뜻으로 고개 좌우로 흔들어 봐", robot, SYSTEM) == "도리도리 할게요."
    assert app.turn("x", [], "roll a bit closer so i can see you better", robot, SYSTEM) == "가까이 갈게요."
    assert robot.did == [("move", "왼쪽"), ("move", "도리도리"), ("move", "앞으로")]
    assert app.blocked("alright turn left", ("move", {"action": "오른쪽"}))                # alright는 right 아님
    assert app.blocked("turn left right now", ("move", {"action": "오른쪽"}))              # right now도 아님


def test_the_same_tool_again_needs_a_request_word(monkeypatch):
    import pibo_chat as app

    robot, history = Robot(), []
    replies = iter([reply("빨간색으로 바꿀게요!", "light", color="빨강"),
                    reply("빨간색이에요.", "light", color="빨강"),          # "고마워"에 또 켬
                    reply("마음에 든다니 기뻐요."),                          # 다시 물으면 대화
                    reply("빨간색이에요.", "light", color="빨강"),          # "한 번 더 켜 줘"는 실행
                    reply("신나게 춤춰 볼게요!", "move", action="춤"),
                    reply("춤출게요.", "move", action="춤"),                # "ㅋㅋ 몸치네"에 또 춤
                    reply("춤출게요.", "move", action="춤"),                # 또 그러면 정해진 말
                    reply("초록색으로 바꿀게요.", "light", color="초록")])   # 다른 호출은 그대로
    monkeypatch.setattr(app, "ask", lambda *a, **k: next(replies))
    assert app.turn("x", history, "빨간 불 켜 줘", robot, SYSTEM) == "빨간색으로 바꿀게요!"
    assert app.turn("x", history, "오 예쁘다 고마워", robot, SYSTEM) == "마음에 든다니 기뻐요."
    assert app.turn("x", history, "빨간불 한 번 더 켜 줘", robot, SYSTEM) == "빨간색이에요."
    assert app.turn("x", history, "춤춰 줘", robot, SYSTEM) == "신나게 춤춰 볼게요!"
    assert app.turn("x", history, "ㅋㅋㅋ 몸치네", robot, SYSTEM) == app.NOT_MOVING
    assert app.turn("x", history, "초록색은 어때", robot, SYSTEM) == "초록색으로 바꿀게요."
    assert robot.did == [("light", "빨강"), ("light", "빨강"), ("move", "춤"), ("light", "초록")]
    assert app.repeated("ooh pretty thank you", ("light", {"color": "초록"}), ("light", {"color": "초록"}))
    assert not app.repeated("again please", ("light", {"color": "초록"}), ("light", {"color": "초록"}))


def test_server_errors_do_not_stop_the_app(monkeypatch, capsys):
    import io
    import urllib.error

    import pibo_chat as app

    said = iter(["안녕", "그만"])
    monkeypatch.setattr(app, "listen", lambda: next(said))
    monkeypatch.setattr(app, "warm_up", lambda *a: None)

    def broken(*a, **k):
        raise urllib.error.HTTPError("x", 500, "Internal", {}, io.BytesIO(b"server said no"))

    monkeypatch.setattr(app, "turn", broken)
    monkeypatch.setattr(sys, "argv", ["pibo_chat.py", "--fake"])
    app.main()
    out = capsys.readouterr().out
    assert "server said no" in out and "다시 말해 줄래요" in out


def test_reply_language_and_detected_names_are_said_right():
    from pibo_chat import korean_names, lang_of

    assert lang_of("안녕하세요!") == "ko" and lang_of("Hello there!") == "en"
    assert lang_of("사과는 apple이에요.") == "ko"
    assert korean_names(["cup", "person", "cup", "Teddy_Bear", "robot"]) == "robot, 곰 인형, 사람, 컵"
    assert korean_names([]) == "아무것도 안 보임"



def test_scores_compare_the_final_model_with_the_old_one(tmp_path, monkeypatch):
    import score

    held = [chat_line(("학교에서 친구랑 싸웠어", "속상했겠어요.")),
            chat_line(("시험 끝났다", "수고했어요!")),
            chat_line(("날씨가 춥네", "정말 추워요. 따뜻하게 입어요."), ("그래서 뭐 먹을까", "어묵탕은 어때요?"),
                      ("좋아", "저도 좋아요."), ("또 뭐 있어", "호빵도 있어요."))]
    (tmp_path / "h.jsonl").write_text("\n".join(held) + "\n")
    monkeypatch.setattr(score, "HELDOUT", tmp_path / "h.jsonl")
    monkeypatch.setattr(score, "RESULTS", tmp_path / "r")
    from tool_data import make

    tool_rows = [r for r in make(40, 5, []) if r["topic"] in ("불빛", "부르지 않음")][:4]
    (tmp_path / "t.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in tool_rows))
    monkeypatch.setattr(score, "TOOLS_HELDOUT", tmp_path / "t.jsonl")
    wants = [q["want"] for q in score.tool_questions()]
    assert any(wants) and None in wants
    qs = score.questions()
    assert [q["set"] for q in qs] == ["첫마디", "첫마디", "첫마디", "이어지는 대화"]
    assert qs[3]["messages"][-1]["content"] == "좋아" and len(qs[3]["messages"]) == 6
    assert "학생: 날씨가 춥네\n파이보: 정말 추워요." in score.dialog(qs[3])
    assert score.echo(qs[3], "정말 추워요. 따뜻하게 입어요!") and not score.echo(qs[3], "군고구마도 맛있어요.")
    assert score.marks('<think>음</think>{"korean": 5, "fit": 4, "short": 5, "engage": 3, '
                       '"wrong": false, "repeat": true}') == {"korean": 5, "fit": 4, "short": 5,
                                                             "engage": 3, "wrong": False, "repeat": True}
    (tmp_path / "r").mkdir()
    for name, answers in (("before", ["속상했겠어요.", "속상했겠어요.", "추워요.", "정말 추워요. 따뜻하게 입어요."]),
                          ("themaker", ["많이 속상했겠어요. 무슨 일이었어요?", "수고했어요! 이제 뭐 할 거예요?",
                                        "정말 추운 날이에요.", "군고구마도 맛있어요."])):
        tools = wants if name == "themaker" else [None] * len(wants)
        (tmp_path / "r" / f"answers-{name}.json").write_text(json.dumps(
            {"answers": answers, "tools": tools}, ensure_ascii=False))
    good = {"korean": 5, "fit": 5, "short": 5, "engage": 5, "wrong": False, "repeat": False}
    (tmp_path / "r" / "scores-themaker.json").write_text(json.dumps([good] * 4))
    text = score.report()
    rows = {r.split(" | ")[0][2:] + r.split(" | ")[1]: r for r in text.splitlines()[2:] if r.startswith("|")}
    assert rows["before첫마디 (3)"].split(" | ")[10] == "67%"           # 같은 대답
    assert rows["before이어지는 대화 (1)"].split(" | ")[9] == "100%"     # 앞 말 되풀이 (글자)
    assert rows["themaker첫마디 (3)"].split(" | ")[2] == "5.00"
    assert (tmp_path / "r" / "score.md").exists()
    tool_rows = {r.split(" | ")[0][2:]: r for r in text.splitlines() if r.startswith("| before |")
                 or r.startswith("| themaker |")}
    assert tool_rows["themaker"].split(" | ")[1].startswith("100%")
    assert tool_rows["before"].split(" | ")[1].startswith("0%") and "100%" in tool_rows["before"].split(" | ")[2]


# ------------------------------------------------------------- 영어 모델 (themaker-en)

def test_translation_keeps_every_line_and_drops_bad_english():
    from prompts_en import decide_translate, translate_prompt
    from tools import SYSTEM_EN

    ex = json.loads(chat_line(("강아지가 넘어졌어", "많이 놀랐겠어요. 지금은 괜찮아요?"),
                              ("응 괜찮아", "다행이에요. 저는 로봇이라 직접 못 봐서 궁금했어요.")))
    prompt = translate_prompt(ex)
    assert "4 lines" in prompt and "1. Student: 강아지가 넘어졌어" in prompt and "더메이커" in prompt
    good = json.dumps({"ok": True, "lines": ["My puppy fell down", "Oh no, that must have been scary! Is it okay now?",
                                              "Yeah, it's fine", "I'm glad. I am a robot, so I was curious."]})
    msgs, why = decide_translate(good, ex)
    assert why is None and msgs[0]["content"] == SYSTEM_EN and len(msgs) == 5
    assert msgs[4]["content"] == "I'm glad. I am an AI, so I was curious."      # 로봇 → AI
    cases = {json.dumps({"ok": False, "why": "wordplay"}): "영어로 옮기기 어려움",
             json.dumps({"ok": True, "lines": ["a", "b"]}): "줄 수가 다름",
             good.replace("scary!", "scary! 😀"): "기호",
             good.replace("scary!", "scary! 강아지"): "영어 아닌 글자",
             "no json": "선생의 답을 못 읽음"}
    for text, want in cases.items():
        assert decide_translate(text, ex)[1].startswith(want), text
    tagged = json.dumps({"ok": True, "lines": ["1. Student: My puppy fell down", "2. TheMaker: Oh no! Is it okay?",
                                                "3) Student:Yeah", "TheMaker: I'm glad."]})
    assert [m["content"] for m in decide_translate(tagged, ex)[0][1:]] == \
        ["My puppy fell down", "Oh no! Is it okay?", "Yeah", "I'm glad."]     # 번호·이름표는 뗌
    curly = good.replace("I'm glad", "I’m glad")                                   # 굽은 따옴표는 고쳐 씀
    assert decide_translate(curly, ex)[0][4]["content"].startswith("I'm glad")


def test_translate_runs_from_the_log_and_checks_only_what_passed(tmp_path):
    import translate

    rows = [json.loads(chat_line((f"놀자 {k}", f"좋아요 {k}."), source="daily")) for k in range(3)]
    for k, r in enumerate(rows):
        r["id"] = f"d{k}"
    exs = {r["id"]: r for r in rows}
    asked = []

    def fake(prompts, tokens, think):
        asked.append((len(prompts), think))
        if not think:                                    # 옮기기: 생각 끔
            return [json.dumps({"ok": k != 1, "lines": [f"Let's play {k}", f"Sure {k}!"]})
                    for k in range(len(prompts))]
        return ['{"natural": 5, "fit": 5, "friend": 5, "kid": true, "robot": false, "wrong": false, '
                '"unsafe": false}'] * len(prompts)

    log = tmp_path / "log.jsonl"
    done = translate.run(fake, exs, log)
    assert asked == [(3, False), (2, True)]                           # 빠진 것은 검사하지 않음
    kept, by_source, why = translate.results(exs, done)
    assert [k["messages"][1]["content"] for k in kept] == ["Let's play 0", "Let's play 2"]
    assert kept[0]["lang"] == "en" and by_source == {"daily": 2} and why == {"영어로 옮기기 어려움": 1}
    asked.clear()
    translate.run(fake, exs, log)                                      # 다시 돌리면 묻지 않음
    assert asked == []


def test_english_tool_dialogs_use_the_same_tool_list():
    from tool_data import make
    from tools import SYSTEM_EN

    rows = make(800, 0, [], "en")
    topics = {r["topic"] for r in rows}
    assert topics == {"불빛", "불빛 끄기", "불빛 이어서", "움직이기", "보기", "부르지 않음"}
    for r in rows:
        assert r["messages"][0]["content"] == SYSTEM_EN and r["lang"] == "en"
        for m in r["messages"][1:]:
            assert m["content"].isascii(), m
        for c in r["messages"][-1].get("tool_calls", []):
            assert check_call(c["function"]["name"], c["function"]["arguments"]) is None
        if r["topic"] == "부르지 않음":
            assert "tool_calls" not in r["messages"][-1]


def test_english_identity_and_own_dialogues():
    import persona
    from tools import ENGINE_EN, SYSTEM_EN
    from train import read_extra

    out, count = persona.apply([chat_line(("hi", "I am a robot, so Pibo can't eat."))], 200, lang="en")
    exs = [json.loads(x) for x in out]
    assert exs[0]["messages"][2]["content"] == "I am an AI, so TheMaker can't eat."
    assert all(e["messages"][0]["content"] == SYSTEM_EN for e in exs) and count["자기소개"] == 200
    said = " ".join(m["content"] for e in exs[1:] for m in e["messages"] if m["role"] == "assistant")
    assert said.isascii() and f"I'm {ENGINE_EN}" in said and "Circulus" in said
    own = read_extra(ROOT / "data" / "extra-en.txt", "en")
    assert len(own) > 20 and all(e["messages"][0]["content"] == SYSTEM_EN for e in own)
    assert own[0]["messages"][1]["content"] == "Who are you?"


def test_english_app_says_its_fixed_lines_in_english(monkeypatch):
    import pibo_chat as app

    monkeypatch.setattr(app, "LANG", "en")
    robot = Robot()
    robot.can_move = False
    assert app.act(robot, "move", {"action": "춤"}, "Let's dance!") == app.SAY["en"]["cant_move"]
    monkeypatch.setattr(app, "ask", lambda *a, **k: reply("Moving back.", "move", action="뒤로"))
    assert app.turn("x", [], "I sat in the back row", Robot(), "s") == "Moving back."   # back: 방향 낱말
    assert app.turn("x", [], "I'm tired today", Robot(), "s") == app.SAY["en"]["not_moving"]
    assert app.english_names(["cup", "apple", "cup"]) == "an apple and a cup"
    pibo = app.Pibo(fake=True)
    assert pibo.look() == "an apple and a cup"
    monkeypatch.setattr(app, "ask", lambda *a, **k: reply("Let me take a look.", "look"))
    assert app.turn("x", [], "What do you see?", pibo, "s") == "Let me take a look. I can see an apple and a cup."


# ------------------------------------------------------------- 시험용 웹 화면

def test_web_chat_follows_the_app_rules_and_shows_tools(monkeypatch):
    import threading
    import urllib.request
    from http.server import ThreadingHTTPServer

    import pibo_chat as app
    import web_chat

    replies = iter([reply("빨간색으로 바꿀게요!", "light", color="빨강"),
                    reply("신나게 춤춰 볼게요!", "move", action="춤"),
                    reply("Turning on the red light.", "light", color="빨강")])
    sent = []
    monkeypatch.setattr(app, "ask", lambda url, msgs, tools, **k: sent.append((url, msgs[0]["content"], tools))
                        or next(replies))
    chat = web_chat.Chat({"themaker-ko": "http://ko", "themaker-en": "http://en"})
    out = chat.reply("s1", "themaker-ko", "pibo", "빨간 불 켜 줘", True)
    assert out["reply"] == "빨간색으로 바꿀게요!" and out["actions"] == ["불빛 빨강"]
    out = chat.reply("s1", "themaker-ko", "pibrain", "춤춰 줘", True)          # 파이브레인은 못 움직임
    assert out["reply"] == app.Pibo.cant_move and out["actions"] == []
    assert len(chat.sessions["s1"]["history"]) == 4
    out = chat.reply("s1", "themaker-en", "pibo", "Turn on the red light", True)  # 모델을 바꾸면 기억을 비움
    assert out["actions"] == ["불빛 빨강"] and len(chat.sessions["s1"]["history"]) == 2
    assert sent[2][0] == "http://en" and sent[2][1].startswith("You are TheMaker")
    out = chat.reply("s1", "themaker-ko", "pibo", "멈춰", True)                  # 모델에 묻지 않음
    assert out["actions"] == ["멈춤"] and len(sent) == 3
    assert "error" in chat.reply("s1", "gemma3", "pibo", "안녕", True)          # 띄우지 않은 모델

    web = ThreadingHTTPServer(("127.0.0.1", 0), web_chat.handler_for(chat, '<option value="themaker-ko">x</option>'))
    threading.Thread(target=web.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{web.server_address[1]}"
    try:
        page = urllib.request.urlopen(base + "/").read().decode()
        assert "더메이커 시험" in page and 'value="themaker-ko"' in page
        req = urllib.request.Request(base + "/api/chat", json.dumps(
            {"sid": "s2", "model": "themaker-ko", "device": "pibo", "text": "멈춰"}).encode(),
            {"Content-Type": "application/json"})
        assert json.loads(urllib.request.urlopen(req).read())["reply"] == "네, 멈출게요."
    finally:
        web.shutdown()
        web.server_close()


def test_windows_page_follows_the_app_rules(tmp_path):
    """make_web의 페이지 규칙(브라우저 JS)을 node로 돌려 봄: 기기 앱과 같은 대답·도구."""
    import re
    import shutil
    import subprocess

    import make_web

    node = shutil.which("node")
    if not node:
        pytest.skip("node 없음")
    page = make_web.build_page()
    logic = re.search(r'<script id="logic">(.*?)</script>', page, re.S).group(1)
    assert make_web.constants()["systems"]["ko"] == SYSTEM
    test = logic + r"""
const replies = [
  {content: "빨간색으로 바꿀게요!", tool_calls: [{function: {name: "light", arguments: '{"color":"빨강"}'}}]},
  {content: "뒤로 갈게요.", tool_calls: [{function: {name: "move", arguments: '{"action":"뒤로"}'}}]},
  {content: "서운했겠어요."},
  {content: "춤출게요!", tool_calls: [{function: {name: "move", arguments: '{"action":"춤"}'}}]},
  {content: "Let me take a look.", tool_calls: [{function: {name: "look", arguments: "{}"}}]},
];
const sent = [];
globalThis.fetch = async (url, opt) => { sent.push(JSON.parse(opt.body));
  return {ok: true, json: async () => ({choices: [{message: replies.shift()}]})}; };
(async () => {
  const h = [], ko = {url: "", lang: "ko", canMove: true, tools: true};
  const out = [];
  out.push(await turn(ko, h, "빨간 불 켜 줘"));
  out.push(await turn(ko, h, "우리 반 친구가 인사를 잘 안 해"));
  out.push(await turn(ko, h, "멈춰"));
  out.push(await turn(Object.assign({}, ko, {canMove: false}), h, "춤춰 줘"));
  out.push(await turn({url: "", lang: "en", canMove: true, tools: true}, [], "What do you see?"));
  console.log(JSON.stringify({out, sent: sent.map(b => [b.messages[0].content.slice(0, 12), !!b.tools,
    b.temperature]), history: h.length}));
})();
"""
    f = tmp_path / "t.js"
    f.write_text(test, encoding="utf-8")
    got = json.loads(subprocess.run([node, str(f)], capture_output=True, text=True, check=True).stdout)
    out = got["out"]
    assert out[0] == {"said": "빨간색으로 바꿀게요!", "did": ["불빛 빨강"], "notes": []}
    assert out[1]["said"] == "서운했겠어요." and out[1]["did"] == [] and out[1]["notes"][0].startswith("막음")
    assert out[2] == {"said": "네, 멈출게요.", "did": ["멈춤"], "notes": []}            # 모델에 묻지 않음
    assert out[3]["said"].startswith("저는 몸이 없어서") and out[3]["did"] == []          # 파이브레인
    assert out[4]["said"] == "Let me take a look. I can see an apple and a cup."
    assert len(got["sent"]) == 5 and got["sent"][2][2] == 1.0                           # 막힌 뒤 한 번 더
    assert got["sent"][0][0] == SYSTEM[:12] and got["sent"][4][0] == "You are TheM" and got["sent"][0][1]
    assert got["history"] == 8


def test_webrunner_tools_match_the_model_and_calculate_safely(tmp_path):
    """webrunner/index.html의 더메이커 도구·시스템 글이 tools.py와 같고, 계산기·도구 실행이 맞는지."""
    import re
    import shutil
    import subprocess

    from tools import SYSTEMS, TOOLS

    page = (ROOT / "webrunner" / "index.html").read_text(encoding="utf-8")
    assert page.index('src="coi-serviceworker.js"') < page.index("<meta")       # head에서 가장 먼저
    themaker = json.loads(re.search(r"^const THEMAKER = (\{.*\});$", page, re.M).group(1))
    assert themaker == {"systems": SYSTEMS, "tools": TOOLS}
    assert "@wllama/wllama@3.8.1/esm/index.js" in page and "api.openai.com" not in page
    assert (ROOT / "webrunner" / "coi-serviceworker.js").exists() and (ROOT / "webrunner" / ".nojekyll").exists()
    node = shutil.which("node")
    if not node:
        pytest.skip("node 없음")
    script = re.search(r'<script id="tools">(.*?)</script>', page, re.S).group(1) + r"""
(async () => {
  const out = {
    mul: calculate("1234 * 5678"), x: calculate("1234 x 5678"), prec: calculate("2+3*4^2/(1-3)"),
    neg: calculate("-(3 - 10) % 4"), bad: (() => { try { calculate("alert(1)"); } catch (e) { return e.message; } })(),
    div0: (() => { try { calculate("1/0"); } catch (e) { return e.message; } })(),
    calc: await executeTool("basic", "calculator", {expression: "1234*5678"}),
    wave: await executeTool("basic", "pibo_action", {action: "wave"}),
    jump: await executeTool("basic", "pibo_action", {action: "jump"}),
    missing: await executeTool("basic", "nope", {}),
    light: await executeTool("themaker", "light", {color: "빨강"}),
    purple: await executeTool("themaker", "light", {color: "보라색"}),
    enSystem: TOOLSETS.themaker_en.system.slice(0, 15), follow: [TOOLSETS.basic.followUp, TOOLSETS.themaker.followUp],
  };
  console.log(JSON.stringify(out));
})();
"""
    f = tmp_path / "t.js"
    f.write_text(script, encoding="utf-8")
    got = json.loads(subprocess.run([node, str(f)], capture_output=True, text=True, check=True).stdout)
    assert got["mul"] == got["x"] == 7006652 and got["prec"] == -22 and got["neg"] == 3
    assert "만 쓸 수 있어요" in got["bad"] and "0으로" in got["div0"]
    assert got["calc"]["result"] == 7006652 and got["wave"]["ok"] is True and got["wave"]["action"] == "wave"
    assert "목록에 없음" in got["jump"]["error"] and "없는 도구" in got["missing"]["error"]
    assert got["light"]["color"] == "빨강" and "목록에 없음" in got["purple"]["error"]
    assert got["enSystem"] == "You are TheMake" and got["follow"] == [True, False]


# ------------------------------------------------------------- 코딩 도우미

def code_api():
    return {"파이보": {"imports": {"Device": ["openpibo.device", "Device"], "Motion": ["openpibo.motion", "Motion"]},
                     "instances": {"device": "Device", "motion": "Motion"},
                     "methods": {"Device": {"eye_on": None, "eye_off": None}, "Motion": {"set_motion": None},
                                 "Camera": {"draw_bitmap": {"names": ["w", "h", "val", "background", "pixel"],
                                                            "positional": 5, "required": 3,
                                                            "varargs": False, "varkw": False}}},
                     "blocks": {"장치": ["RGB ([255]) ([0]) ([0]) 눈 불빛 바꾸기", "색상 ([■]) 눈 불빛 바꾸기"],
                                "소리": ["오디오 [폴더 선택 ▾] [파일 선택 ▾] ([80]) 크기로 재생하기"], "시작": ["클릭했을때"]}},
            "파이브레인": {"imports": {"Device": ["openpibo.device", "DeviceByPiBrain"]},
                       "instances": {"device": "Device"}, "methods": {"Device": {"led_on": None, "led_off": None}},
                       "blocks": {"장치": ["RGB 불빛 바꾸기"]}}}


def test_code_answers_only_use_what_the_device_has():
    from prompts_code import answer_problem, code_problem

    api = code_api()
    ok = "from openpibo.device import Device\ndevice = Device()\ndevice.eye_on(255, 0, 0)\n"
    assert code_problem(ok, api["파이보"]) is None
    assert code_problem(ok.replace("eye_on", "eye_color"), api["파이보"]) == "없는 메서드 Device.eye_color"
    assert code_problem("from openpibo.motion import Motion\n", api["파이브레인"]) == "없는 모듈 openpibo.motion"
    assert code_problem("from openpibo.device import DeviceByPiBrain as Device\nd = Device()\nd.led_on(1,2,3)",
                        api["파이브레인"]) is None                                    # 다른 이름으로 만들어도 따라감
    assert code_problem("d = Device()\nd.eye_on(1,2,3)", api["파이브레인"]) == "없는 메서드 Device.eye_on"
    assert code_problem("def x(:\n", api["파이보"]).startswith("코드 문법 오류")
    good = "「RGB 눈 불빛 바꾸기」 블록을 쓰면 돼요. 파이썬은 이렇게 해요.\n```python\n" + ok + "```"
    assert answer_problem(good, api["파이보"]) is None
    assert answer_problem(good.replace("돼요", "돼"), api["파이보"]) == "반말"
    assert answer_problem(good + " 😀", api["파이보"]).startswith("이모지")
    assert answer_problem("가" * 701, api["파이보"]).endswith("넘음")
    # 지어낸 것: 없는 모듈(pybo), 블록 상자에 없는 블록, 글 속 코드 조각의 없는 메서드
    assert code_problem("import pybo\npybo.when_clicked('적')", api["파이보"]) == "없는 모듈 pybo"
    assert code_problem("import time\ntime.sleep(1)", api["파이보"]) is None
    assert answer_problem("「점수 올리기」 블록을 이어요.", api["파이보"]) == "없는 블록 「점수 올리기」"
    assert answer_problem("「눈 불빛 바꾸기」 블록을 써요.", api["파이보"]) is None          # 블록 이름의 일부
    assert answer_problem("「오디오 크기로 재생하기」 블록에 80을 넣어요.", api["파이보"]) is None    # 칸을 빼고 말해도
    assert answer_problem("「오디오 [폴더 선택 ▾] [파일 선택 ▾] ([80]) 크기로 재생하기」를 써요.", api["파이보"]) is None
    assert answer_problem("`pybo.when_clicked('객체')`처럼 써요.", api["파이보"]) == "없는 모듈 pybo"
    assert answer_problem("`device.eye_on(1, 2, 3)`처럼 써요.", api["파이브레인"]) == "없는 메서드 Device.eye_on"
    assert answer_problem("〈점수 올리기〉 블록을 이어요.", api["파이보"]) == "없는 블록 「점수 올리기」"
    assert answer_problem("출력해 보시면 알 수 있어요.", api["파이보"]) == "학생을 높임 '보시면'"
    assert answer_problem("「눈 불빛 바꾸기」 블록을 사용하세요.", api["파이보"]) is None      # 부탁하는 끝은 둠
    # 인자: 이름·개수 (draw_bitmap(w, h, val, background=…, pixel=…))
    cam = dict(api["파이보"], imports={**api["파이보"]["imports"], "Camera": ["openpibo.vision_camera", "Camera"]},
               instances={**api["파이보"]["instances"], "camera": "Camera"})
    assert code_problem("camera.draw_bitmap(8, 8, '1,0', pixel=(0,0,0))", cam) is None
    assert code_problem("camera.draw_bitmap(8, 8, '1,0', color=(0,0,0))", cam) == "없는 인자 Camera.draw_bitmap(color=)"
    assert code_problem("camera.draw_bitmap(8, 8)", cam) == "인자가 모자람 Camera.draw_bitmap(val)"
    assert code_problem("camera.draw_bitmap(1, 2, 3, 4, 5, 6)", cam) == "인자가 많음 Camera.draw_bitmap"
    from prompts_code import passes
    assert passes({"unsupported": ["True 또는 False"], "grounded": 5, "clear": 5, "on_topic": True,
                   "code_ok": True}) == "설명에 없는 말"
    assert passes({"unsupported": [], "grounded": 5, "clear": 5, "on_topic": False, "code_ok": True}) == "다른 블록 이야기"


def test_code_data_makes_dialogs_and_holds_some_out(tmp_path):
    import code_data
    from tools import system_code

    units = {f"파이보:func:Device.eye_on{k}": {"id": f"파이보:func:Device.eye_on{k}", "device": "파이보", "kind": "func",
             "module": "openpibo.device", "class": "Device", "alias": "Device", "instance": "device",
             "method": "eye_on", "signature": "eye_on(*color)", "doc": "LED를 켭니다."} for k in range(2)}
    code = "```python\nfrom openpibo.device import Device\ndevice = Device()\ndevice.eye_on(255, 0, 0)\n```"
    pairs = [{"q": f"눈 빨갛게 하려면? {k}", "a": f"이렇게 해요 {k}.\n{code}"} for k in range(5)]
    pairs.append({"q": "없는 함수", "a": "이렇게 해요.\n" + code.replace("eye_on", "eye_magic")})
    asked = []

    def fake(prompts, tokens):
        asked.append(len(prompts))
        if "검사해요" in prompts[0]:                     # 문답마다 따로: 넷째까지 5점, 다섯째는 3점
            return [json.dumps({"unsupported": [], "grounded": 3 if "하려면? 4" in p else 5,
                                "clear": 5, "on_topic": True, "code_ok": True}) for p in prompts]
        return [json.dumps({"pairs": pairs}, ensure_ascii=False)] * len(prompts)

    log = tmp_path / "log.jsonl"
    done = code_data.run(fake, units, code_api(), log)
    train, held, kept, why = code_data.results(units, done)
    assert asked == [2, 10] and why["없는 메서드"] == 2 and why["grounded 3점"] == 2
    assert kept == {"파이보": 6} and len(held) == 2                    # 설명마다 4쌍 → 1쌍 채점용
    assert all(e["messages"][0]["content"] == system_code("파이보") for e in train + held)
    asked.clear()
    code_data.run(fake, units, code_api(), log)                        # 다시 돌리면 묻지 않음
    assert asked == []



def test_rag_finds_the_block_from_a_students_words_and_sometimes_leaves_the_answer_out():
    import random

    import code_rag
    from tools import system_code

    units = [
        {"id": "파이보:block:device_eye_on", "device": "파이보", "kind": "block", "category": "장치",
         "name": "RGB ([255]) ([0]) ([0]) 눈 불빛 바꾸기", "text": "RGB □□□ 눈 불빛 바꾸기", "tooltip": "눈 불빛의 색을 변경합니다.",
         "code": "device.eye_on(<val0>, <val1>, <val2>)\n", "imports": ["from openpibo.device import Device"]},
        {"id": "파이보:block:motion_set_motion", "device": "파이보", "kind": "block", "category": "동작",
         "name": "동작 [dance1 ▾] ([1]) 번 실행하기", "text": "동작 □ □ 번 실행하기", "tooltip": "선택한 동작을 실행합니다.",
         "code": "motion.set_motion(<name>, <cycle>)\n", "imports": []},
        {"id": "파이보:block:vision_read", "device": "파이보", "kind": "block", "category": "시각", "name": "사진 찍기",
         "text": "사진 찍기", "tooltip": "카메라로 사진을 찍습니다.", "code": "camera.read()", "imports": []},
        {"id": "파이브레인:block:led", "device": "파이브레인", "kind": "block", "category": "장치",
         "name": "RGB 불빛 바꾸기", "text": "RGB 불빛 바꾸기", "tooltip": "불빛 색을 바꿉니다.", "code": "device.led_on()", "imports": []},
    ]
    index = code_rag.Index(units)
    assert index.search("눈을 빨갛게 하려면?", "파이보")[0]["id"] == "파이보:block:device_eye_on"   # 사전으로 넓혀 찾음
    assert index.search("춤추게 하고 싶어", "파이보")[0]["id"] == "파이보:block:motion_set_motion"
    assert index.search("eye_on 인자 알려 줘", "파이보")[0]["id"] == "파이보:block:device_eye_on"
    assert all(u["device"] == "파이브레인" for u in index.search("불빛 바꾸기", "파이브레인"))     # 같은 기기 안에서만
    ex = {"kind": "chat", "source": "code", "device": "파이보", "unit": "파이보:block:device_eye_on",
          "messages": [{"role": "system", "content": system_code("파이보")}, {"role": "user", "content": "눈 빨갛게?"},
                       {"role": "assistant", "content": "「RGB 눈 불빛 바꾸기」에 255, 0, 0을 넣어요."}]}
    by_id = {u["id"]: u for u in units}
    outs = [code_rag.with_refs(ex, index, by_id, random.Random(s)) for s in range(60)]
    kept = [o for o in outs if not o.get("no_gold")]
    dropped = [o for o in outs if o.get("no_gold")]
    assert kept and dropped and len(dropped) < len(kept)                        # 가끔 정답을 빼고
    assert all("파이보:block:device_eye_on" in o["refs"] for o in kept)
    assert all("파이보:block:device_eye_on" not in o["refs"] and o["messages"][-1]["content"] == code_rag.NO_GOLD_ANSWER
               for o in dropped)
    system = kept[0]["messages"][0]["content"]
    assert system.startswith(system_code("파이보")) and "[참고 설명]" in system and "eye_on" in system


def test_rag_uses_training_questions_and_shows_color_numbers(tmp_path):
    """설명 글에 없는 학생 말도 학습 질문으로 찾고, 불빛 설명·카드에는 색 숫자표를 붙임."""
    import code_rag

    units = [
        {"id": "파이보:block:device_eye_on", "device": "파이보", "kind": "block", "category": "장치",
         "name": "RGB ([0]) ([0]) ([0]) 눈 불빛 바꾸기", "text": "RGB □□□ 눈 불빛 바꾸기", "tooltip": "눈 불빛의 색을 변경합니다.",
         "code": "device.eye_on(<val0>, <val1>, <val2>)\n", "imports": []},
        {"id": "파이보:block:vision_read", "device": "파이보", "kind": "block", "category": "시각", "name": "사진 찍기",
         "text": "사진 찍기", "tooltip": "카메라로 사진을 찍습니다.", "code": "camera.read()", "imports": []},
    ]
    train = tmp_path / "code.jsonl"
    train.write_text(json.dumps({"device": "파이보", "unit": "파이보:block:vision_read", "messages": [
        {"role": "system", "content": "s"}, {"role": "user", "content": "찰칵 하고 남기려면?"},
        {"role": "assistant", "content": "「사진 찍기」를 써요."}]}, ensure_ascii=False) + "\n")
    assert code_rag.Index(units).search("찰칵 남기기", "파이보") == []                       # 설명만으로는 못 찾음
    index = code_rag.load_index(units, train, embed=False)
    assert index.search("찰칵 남기기", "파이보")[0]["id"] == "파이보:block:vision_read"
    assert code_rag.load_index(units, tmp_path / "없음.jsonl", embed=False).search("찰칵", "파이보") == []
    assert code_rag.COLOR_NOTE in code_rag.ref_text(units[0]) and code_rag.COLOR_NOTE not in code_rag.ref_text(units[1])
    assert "빨강 255,0,0" in code_rag.card(units[0])["text"] and "빨강" not in code_rag.card(units[1])["text"]
    assert code_rag.is_light({"method": "led_on_s"}) and not code_rag.is_light({"method": "eye_off"})

def test_webrunner_code_search_matches_python(tmp_path):
    """웹 실행기의 코딩 도우미 찾기(JS)가 code_rag와 같은 설명을 같은 순서로, 같은 시스템 글로 고름."""
    import re
    import shutil
    import subprocess

    import code_rag

    units = [
        {"id": "파이보:block:device_eye_on", "device": "파이보", "kind": "block", "category": "장치",
         "name": "RGB ([255]) ([0]) ([0]) 눈 불빛 바꾸기", "text": "RGB □□□ 눈 불빛 바꾸기", "tooltip": "눈 불빛의 색을 변경합니다.",
         "code": "device.eye_on(<val0>, <val1>, <val2>)\n", "imports": ["from openpibo.device import Device"]},
        {"id": "파이보:block:motion_set_motion", "device": "파이보", "kind": "block", "category": "동작",
         "name": "동작 [dance1 ▾] ([1]) 번 실행하기", "text": "동작 □ □ 번 실행하기", "tooltip": "선택한 동작을 실행합니다.",
         "code": "motion.set_motion(<name>, <cycle>)\n", "imports": [],
         "byOption": {"field": "name", "codes": {"dance1": "motion.set_motion('dance1', 1)"}}},
        {"id": "파이보:block:vision_read", "device": "파이보", "kind": "block", "category": "시각", "name": "사진 찍기",
         "text": "사진 찍기", "tooltip": "카메라로 사진을 찍습니다.", "code": "camera.read()", "imports": []},
        {"id": "파이보:api:Device.eye_on", "device": "파이보", "kind": "api", "module": "openpibo.device",
         "class": "Device", "alias": "Device", "instance": "device", "method": "eye_on",
         "signature": "eye_on(*color)", "doc": "눈 색을 바꿉니다.\ncolor: (r, g, b) 0~255"},
        {"id": "파이브레인:block:led", "device": "파이브레인", "kind": "block", "category": "장치",
         "name": "RGB 불빛 바꾸기", "text": "RGB 불빛 바꾸기", "tooltip": "불빛 색을 바꿉니다.", "code": "device.led_on()", "imports": []},
    ]
    index = code_rag.Index(units)
    f = tmp_path / "code-index.json"
    code_rag.export(units, index, f)
    data = json.loads(f.read_text())
    assert data["units"][1]["card"]["title"] == "「동작 [dance1 ▾] ([1]) 번 실행하기」"
    assert "# dance1" in data["units"][1]["card"]["code"]
    assert data["units"][3]["card"]["code"] == "from openpibo.device import Device\ndevice = Device()"
    node = shutil.which("node")
    if not node:
        pytest.skip("node 없음")
    asks = [("파이보", "눈을 빨갛게 하려면?"), ("파이보", "춤추게 하고 싶어"), ("파이보", "eye_on 인자 알려 줘"),
            ("파이보", "사진 찍는 블록 3개"), ("파이보", "xyz 없는 말"), ("파이브레인", "불빛 바꾸기")]
    page = (ROOT / "webrunner" / "index.html").read_text(encoding="utf-8")
    script = re.search(r'<script id="tools">(.*?)</script>', page, re.S).group(1) + f"""
const index = JSON.parse(require("fs").readFileSync({json.dumps(str(f))}, "utf8"));
const asks = {json.dumps(asks, ensure_ascii=False)};
console.log(JSON.stringify(asks.map(([d, q]) => {{
  const refs = codeSearch(index, q, d);
  return {{ids: refs.map(u => u.id), system: codeSystem(index, d, refs), tokens: codeTokens(q)}};
}})));
"""
    js = tmp_path / "t.js"
    js.write_text(script, encoding="utf-8")
    got = json.loads(subprocess.run([node, str(js)], capture_output=True, text=True, check=True).stdout)
    for (dev, q), g in zip(asks, got):
        refs = index.search(q, dev)
        assert g["ids"] == [u["id"] for u in refs], q
        assert g["system"] == code_rag.system_with(dev, refs), q
        assert g["tokens"] == code_rag.tokens(q), q
    assert got[0]["ids"][0] == "파이보:block:device_eye_on" and got[4]["ids"] == []



def test_broken_check_answers_are_read_mark_by_mark():
    from prompts_code import decide_check

    broken = ('{"marks": [{"unsupported": [], "grounded": 5, "clear": 4, "on_topic": true, "code_ok": true}, '
              '{"unsupported": ["값은 "True" 또는 "False""], "grounded": 2, "clear": 5, "on_topic": true, "code_ok": true}, '
              '{"unsupported": [], "grounded": 5, "clear": 5, "on_to')                      # 따옴표가 깨지고 끝이 잘림
    marks = decide_check(broken, 3)
    assert marks[0] == {"unsupported": [], "grounded": 5, "clear": 4, "on_topic": True, "code_ok": True}
    assert marks[1]["unsupported"] and marks[1]["grounded"] == 2
    assert marks[2] is None
    good = '{"marks": [{"unsupported": [], "grounded": 5, "clear": 5, "on_topic": true, "code_ok": true}]}'
    assert decide_check(good, 1)[0]["grounded"] == 5 and decide_check(good, 2) == [None, None]



def test_questions_must_say_what_they_ask_about():
    from prompts_code import VAGUE

    for q in ("이 블록 뭐야?", "이거 어디 있어?", "그 함수 인자 알려 줘", "이 블록은 어떻게 써?", "이게 뭐야"):
        assert VAGUE.search(q), q
    for q in ("사진 찍기 블록은 뭐야?", "눈을 빨갛게 하려면?", "eye_on 함수 인자 알려 줘", "이미지 바꾸기 블록 어디 있어?"):
        assert not VAGUE.search(q), q


def test_hybrid_search_mixes_word_and_meaning_scores():
    """뜻 점수(가짜 임베딩)가 낱말로 못 찾는 설명을 올리고, 순위 섞기는 둘 다 반영."""
    import numpy as np

    import code_embed

    units = [{"id": f"파이보:block:b{i}", "device": "파이보", "kind": "block", "category": "장치",
              "name": name, "text": name, "tooltip": "", "code": "", "imports": []}
             for i, name in enumerate(["눈 불빛 바꾸기", "사진 찍기", "소리 재생하기"])]
    units.append({"id": "파이브레인:block:x", "device": "파이브레인", "kind": "block", "category": "장치",
                  "name": "사진 찍기", "text": "사진 찍기", "tooltip": "", "code": "", "imports": []})

    def fake(texts):   # "찰칵"이나 "사진"이 들어가면 같은 방향
        return np.array([[1.0, 0.0] if ("찰칵" in t or "사진" in t) else [0.0, 1.0] for t in texts])

    hy = code_embed.Hybrid(units, {}, fake)
    r = hy.ranks("찰칵 남기고 싶어", "파이보")
    assert r["뜻: 설명 글"][0] == 1 and r["섞기: 순위(RRF)"][0] == 1      # 낱말로는 0점인 「사진 찍기」
    assert set(r["낱말 (지금)"]) == {0, 1, 2}                                 # 같은 기기 안에서만
    assert all(i != 3 for order in r.values() for i in order)


def test_same_feature_counts_blocks_and_functions_that_call_the_same_method():
    import code_rag

    block = {"id": "a", "kind": "block", "code": "device.eye_on(<val0>, <val1>, <val2>)"}
    func = {"id": "b", "kind": "func", "method": "eye_on_s"}
    other = {"id": "c", "kind": "block", "code": "camera.read()"}
    start = {"id": "d", "kind": "block", "code": ""}
    assert code_rag.feature(block) == code_rag.feature(func) == {"eye_on"}
    assert code_rag.same_feature(block, [other, func]) and not code_rag.same_feature(block, [other])
    assert code_rag.same_feature(start, [start]) and not code_rag.same_feature(start, [other, {"id": "e", "code": ""}])


def test_webrunner_hybrid_search_matches_python(tmp_path):
    """설명 파일에 벡터가 있으면 웹 실행기도 code_embed.Hybrid와 같은 점수 섞기로 같은 설명을 고름."""
    import hashlib
    import re
    import shutil
    import subprocess

    import numpy as np

    import code_embed
    import code_rag

    def fake(texts):   # 글마다 정해진 8차원 단위 벡터 (같은 낱말이 있으면 조금 닮게)
        out = []
        for t in texts:
            v = np.zeros(8)
            for w in re.findall(r"[가-힣]+|\w+", t.replace("query: ", "").replace("passage: ", "")):
                h = hashlib.md5(w.encode()).digest()
                v += np.frombuffer(h[:8], dtype=np.uint8) / 255 - 0.5
            out.append(v / (np.linalg.norm(v) or 1))
        return np.array(out)

    units = [{"id": f"파이보:block:b{i}", "device": "파이보", "kind": "block", "category": cat, "name": name,
              "text": name, "tooltip": tip, "code": code, "imports": []}
             for i, (cat, name, tip, code) in enumerate([
                 ("장치", "눈 불빛 바꾸기", "눈 색을 바꿔요", "device.eye_on(<val0>)"),
                 ("시각", "사진 찍기", "카메라로 찍어요", "camera.read()"),
                 ("소리", "소리 재생하기", "음악을 틀어요", "audio.play(<f>)"),
                 ("동작", "동작 실행하기", "춤을 춰요", "motion.set_motion(<m>)")])]
    units.append({"id": "파이브레인:block:x", "device": "파이브레인", "kind": "block", "category": "장치",
                  "name": "불빛 바꾸기", "text": "불빛 바꾸기", "tooltip": "", "code": "device.led_on()", "imports": []})
    asked = {"파이보:block:b1": ["찰칵 남기려면?"], "파이보:block:b3": ["신나게 흔들기"]}
    hy = code_embed.Hybrid(units, asked, fake)
    f = tmp_path / "code-index.json"
    code_rag.export(units, hy, f)
    data = json.loads(f.read_text())
    assert data["version"] == 2 and data["embed"]["weight"] == code_embed.WEIGHT and data["embed"]["asked_unit"] == [1, 3]
    node = shutil.which("node")
    if not node:
        pytest.skip("node 없음")
    asks = [("파이보", "눈 색 바꾸고 싶어"), ("파이보", "찰칵"), ("파이보", "신나게 춤"), ("파이보", "없는 말"),
            ("파이브레인", "불빛")]
    vecs = [list(code_embed.as32(fake([f"query: {q}"])[0])) for _, q in asks]
    page = (ROOT / "webrunner" / "index.html").read_text(encoding="utf-8")
    script = re.search(r'<script id="tools">(.*?)</script>', page, re.S).group(1) + f"""
const index = JSON.parse(require("fs").readFileSync({json.dumps(str(f))}, "utf8"));
const asks = {json.dumps(asks, ensure_ascii=False)}, vecs = {json.dumps(vecs)};
console.log(JSON.stringify(asks.map(([d, q], j) => [codeSearch(index, q, d, 4, vecs[j]).map(u => u.id),
                                                    codeSearch(index, q, d, 4).map(u => u.id)])));
"""
    js = tmp_path / "t.js"
    js.write_text(script, encoding="utf-8")
    got = json.loads(subprocess.run([node, str(js)], capture_output=True, text=True, check=True).stdout)
    for (dev, q), v, (mixed, words) in zip(asks, vecs, got):
        assert mixed == [u["id"] for u in hy.search_with(q, dev, np.array(v), 4)], q
        assert words == [u["id"] for u in code_rag.Index.search(hy, q, dev, 4)], q
    assert got[3][0] and not got[3][1]          # 낱말로는 못 찾아도 섞기는 순위를 냄
    assert all(i.startswith("파이브레인") for i in got[4][0])


def test_code_report_splits_wrong_answers_by_whether_the_answer_was_in_the_refs(tmp_path, monkeypatch):
    import score

    monkeypatch.setattr(score, "RESULTS", tmp_path)
    qs = [{"set": "첫마디", "unit": "파이보:block:a", "found": None},
          {"set": "첫마디", "unit": "파이보:block:b", "found": None},
          {"set": "첫마디", "unit": "파이보:none:x", "found": None},
          {"set": "이어지는 대화"}]
    (tmp_path / "answers-m.json").write_text(json.dumps(
        {"answers": ["", "", "", ""], "found": [["파이보:block:a"], ["파이보:block:c"], [], None]}))
    (tmp_path / "scores-m.json").write_text(json.dumps(
        [{"wrong": False, "fit": 5}, {"wrong": True, "fit": 2}, {"wrong": False, "fit": 4}, {}]))
    text = score.refs_report(qs)
    assert "| m | 1개 · 틀린 사실 0% · 설명과 맞음 5.00 | 1개 · 틀린 사실 100% · 설명과 맞음 2.00 | " \
           "1개 · 틀린 사실 0% · 설명과 맞음 4.00 |" in text


def test_why_report_counts_error_types_by_refs(tmp_path, monkeypatch):
    import score

    monkeypatch.setattr(score, "RESULTS", tmp_path)
    qs = [{"set": "첫마디", "unit": "u:a"}, {"set": "첫마디", "unit": "u:b"}, {"set": "첫마디", "unit": "u:c"}]
    (tmp_path / "answers-m.json").write_text(json.dumps({"answers": ["", "", ""],
                                                         "found": [["u:a"], ["u:x"], ["u:c"]]}))
    (tmp_path / "whys-m.json").write_text(json.dumps({"0": "arg", "1": "feature", "2": "arg"}))
    text = score.why_report(qs)
    keys = list(score.WHY_TYPES) + ["unread"]
    assert "| m | 참고에 있음 | 2 | " + " | ".join("2" if k == "arg" else "0" for k in keys) + " |" in text
    assert "| m | 없음 | 1 | " + " | ".join("1" if k == "feature" else "0" for k in keys) + " |" in text


def test_webrunner_code_check_matches_python_answer_problem(tmp_path):
    """웹 실행기가 대답 속 블록 이름·메서드·인자 개수를 prompts_code.answer_problem과 같게 잡음."""
    import re
    import shutil
    import subprocess

    from prompts_code import answer_problem

    api = code_api()["파이보"]
    api["instances"]["camera"] = "Camera"
    cases = ["「RGB 눈 불빛 바꾸기」 블록에 255, 0, 0을 넣어요.",
             "「점수 올리기」 블록을 써요.",
             "`device.eye_blink(1)`을 쓰면 돼요.",
             "`camera.draw_bitmap(1, 2, 3, 4, 5, 6)`처럼 써요.",
             "`camera.draw_bitmap(1, 2)`처럼 써요.",
             "`camera.draw_bitmap(1, 2, 3, color=1)`처럼 써요.",
             "`camera.draw_bitmap(8, 8, [0]*64, pixel=(255, 0, 0))`처럼 써요.",
             "```python\nfrom openpibo.device import Device\ndevice = Device()\ndevice.eye_on(255, 0, 0)\n```\n이렇게 써요."]
    want = [answer_problem(c, api) for c in cases]
    assert want[0] is None and want[1].startswith("없는 블록") and want[2] == "없는 메서드 Device.eye_blink"
    assert want[3] == "인자가 많음 Camera.draw_bitmap" and want[4] == "인자가 모자람 Camera.draw_bitmap(val)"
    assert want[5] == "없는 인자 Camera.draw_bitmap(color=)" and want[6] is None and want[7] is None
    node = shutil.which("node")
    if not node:
        pytest.skip("node 없음")
    page = (ROOT / "webrunner" / "index.html").read_text(encoding="utf-8")
    script = re.search(r'<script id="tools">(.*?)</script>', page, re.S).group(1) + f"""
const api = {json.dumps(api, ensure_ascii=False)}, cases = {json.dumps(cases, ensure_ascii=False)};
console.log(JSON.stringify(cases.map(c => codeCheck(c, api))));
"""
    js = tmp_path / "t.js"
    js.write_text(script, encoding="utf-8")
    got = json.loads(subprocess.run([node, str(js)], capture_output=True, text=True, check=True).stdout)
    assert got == [[w] if w else [] for w in want]


def test_v3_new_dialogs_are_checked_and_context_calls_are_not_learned():
    import build_v3 as b

    rec = {"id": "t-1", "kind": "tool", "topic": "x", "grade": "초3",
           "ko": [{"u": "빨간 불 켜 줘"}, {"a": "빨간색으로 바꿀게요.", "call": {"name": "light", "arguments": {"color": "빨강"}}},
                  {"u": "오 예쁘다 고마워"}, {"a": "마음에 든다니 기뻐요."}],
           "en": [{"u": "turn on the red light"}, {"a": "Turning it red.", "call": {"name": "light", "arguments": {"color": "빨강"}}},
                  {"u": "ooh pretty thanks"}, {"a": "Glad you like it."}]}
    assert b.problem(rec, set(), []) is None
    row = b.to_row(rec, "ko")
    assert row["tools"] is True and row["no_loss"] == [2] and "tool_calls" not in row["messages"][2]
    assert row["messages"][0]["content"] == SYSTEM and "tool_calls" not in row["messages"][-1]
    bad = dict(rec, ko=rec["ko"][:1] + [{"a": "보라로 할게요.", "call": {"name": "light", "arguments": {"color": "보라색"}}}] + rec["ko"][2:])
    assert b.problem(bad, set(), []) is not None                       # 목록에 없는 색
    assert b.problem(dict(rec, ko=rec["ko"][:3] + [{"a": "응 알았어"}]), set(), []) is not None   # 반말


def test_v3_long_replies_are_replaced_only_by_matching_shorter_ones():
    import build_v3 as b

    row = {"source": "claude", "id": "c1", "messages": [{"role": "system", "content": SYSTEM},
           {"role": "user", "content": "줄넘기 어떻게 늘려"},
           {"role": "assistant", "content": "처음엔 숨이 금방 차요. " * 6}]}
    good = [{"role": "user", "content": "줄넘기 어떻게 늘려"}, {"role": "assistant", "content": "30초 뛰고 쉬면서 조금씩 늘려 봐요."}]
    assert b.shorter(row, good, "ko")["messages"][2]["content"] == good[1]["content"]
    assert b.shorter(row, [good[0] | {"content": "다른 말"}, good[1]], "ko") is None      # 학생 말이 바뀜
    assert b.shorter(row, [good[0], {"role": "assistant", "content": "응 그냥 뛰어"}], "ko") is None   # 반말
    assert b.shorter(row, None, "ko") is None


def test_v3_shortening_never_drops_safety_words():
    import build_v3 as b

    old = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "돋보기로 종이 태우는 거 진짜 돼?"},
                        {"role": "assistant", "content": "진짜 돼요. 하지만 불이 날 수 있으니 꼭 어른과 함께 해요."}]}
    new = {"messages": old["messages"][:2] + [{"role": "assistant", "content": "진짜 돼요. 볼록렌즈가 햇빛을 모아요."}]}
    kept, back = b.keep_safety(old, new, "ko", {}, None, 72)
    assert back == 1 and kept["messages"][2]["content"] == old["messages"][2]["content"]   # 원래 대답으로
    fix = {("k", 1): "진짜 돼요. 불이 날 수 있으니 어른과 함께 해요."}
    kept, back = b.keep_safety(old, new, "ko", fix, "k", 72)
    assert back == 0 and kept["messages"][2]["content"] == fix[("k", 1)]                   # 안전 문구를 살린 것으로


def test_v31_shortening_keeps_caring_words_but_v3_does_not():
    import build_v3 as b

    old = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "오늘 게임 네 시간 했어"},
                        {"role": "assistant", "content": "네 시간이면 오래 했네요. 눈이 피곤할 테니 좀 쉬어요."}]}
    new = {"messages": old["messages"][:2] + [{"role": "assistant", "content": "네 시간이나 하다니 대단해요."}]}
    kept, back = b.keep_safety(old, new, "ko", {}, None, 72)
    assert back == 0 and kept["messages"][2]["content"] == new["messages"][2]["content"]   # v3: 안전 낱말만 봄
    kept, back = b.keep_safety(old, new, "ko", {}, None, 72, care=True)
    assert back == 1 and kept["messages"][2]["content"] == old["messages"][2]["content"]   # v3.1: 원래 대답으로
    same = {"messages": old["messages"][:2] + [{"role": "assistant", "content": "오래 했네요. 이제 좀 쉬어요."}]}
    assert b.keep_safety(old, same, "ko", {}, None, 72, care=True)[1] == 0                  # 챙기는 말이 남으면 그대로
    assert not b.lost("이건 쉬운 문제예요.", "쉬운 문제예요.", "ko", True)                    # 쉬운은 챙기는 말이 아님
    assert b.lost("Take a rest and drink water.", "You did great.", "en", True)
    assert not b.lost("I had breakfast.", "Yum.", "en", True)
