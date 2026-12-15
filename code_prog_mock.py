"""블록 프로그램이 만든 파이썬을 로봇 없이 돌려 보는 가짜 openpibo: 어떤 함수를 어떤 인자로 몇 번 불렀는지 기록.

    python code_prog_mock.py < 입력.json      # {"python": "...", "scenario": {...}} → {"ok", "trace", "error"} (한 번에 하나)

시나리오 (센서·음성 인식이 돌려줄 값, 차례대로 쓰고 다 쓰면 마지막 값을 계속):
    {"touch": ["", "", "touch"], "pir": ["", "person"], "button": {"1": ["off", "on"]}, "stt": ["안녕"], "limit": 300}
값은 openpibo-os 기준: 파이보 device.get_touch() → "touch" 또는 "", get_pir() → "person" 또는 "",
파이브레인 device.get_button(n) → "on"/"off" (openpibo/device.py, examples/device.json에서 확인).
파이보 device.get_button() 값은 저장소에서 확인하지 못해 시나리오 "pibo_button"으로만 줌 (기본 "").

멈춤: 기록된 부름이 limit(기본 300)을 넘거나, 가짜 시계가 120초를 넘거나, 줄 실행이 20만 번을 넘으면 그만 (오류 아님, "stopped": true).
"""
from __future__ import annotations

import json
import random
import sys
import types


class Stop(Exception):
    pass


class Runner:
    def __init__(self, scenario: dict):
        self.sc = scenario or {}
        self.trace: list[list] = []
        self.clock = 0.0
        self.limit = int(self.sc.get("limit", 300))
        self.idx: dict[str, int] = {}

    def take(self, key: str, default=""):
        seq = self.sc.get(key)
        if isinstance(seq, dict):          # 버튼 번호별
            return default
        if not seq:
            return default
        i = self.idx.get(key, 0)
        self.idx[key] = i + 1
        return seq[min(i, len(seq) - 1)]

    def take_button(self, n):
        seq = (self.sc.get("button") or {}).get(str(n))
        if not seq:
            return "off"
        key = f"button{n}"
        i = self.idx.get(key, 0)
        self.idx[key] = i + 1
        return seq[min(i, len(seq) - 1)]

    def log(self, name: str, args, kwargs):
        self.trace.append([name, list(args), dict(kwargs)])
        if len(self.trace) > self.limit:
            raise Stop()

    def sleep(self, s):
        self.log("time.sleep", [s], {})
        try:
            self.clock += float(s)
        except (TypeError, ValueError):
            pass
        if self.clock > 120:
            raise Stop()


def fake_class(runner: Runner, cls_name: str, returns: dict | None = None):
    returns = returns or {}

    class Fake:
        def __init__(self, *a, **k):
            pass

        def __getattr__(self, meth):
            def call(*args, **kwargs):
                runner.log(f"{cls_name}.{meth}", args, kwargs)
                r = returns.get(meth)
                return r(*args, **kwargs) if callable(r) else r
            return call
    Fake.__name__ = cls_name
    return Fake


def install(runner: Runner):
    mods = {}

    def mod(name):
        m = types.ModuleType(name)
        mods[name] = m
        return m

    root = mod("openpibo")
    dev = mod("openpibo.device")
    dev.Device = fake_class(runner, "device", {
        "get_touch": lambda *a: runner.take("touch"), "get_pir": lambda *a: runner.take("pir"),
        "get_button": lambda *a: runner.take("pibo_button"), "get_system": lambda *a: "",
        "get_battery": lambda *a: "100", "get_dc": lambda *a: "off"})
    dev.DeviceByPiBrain = fake_class(runner, "device", {"get_button": lambda n=1, *a: runner.take_button(n)})
    mod("openpibo.motion").Motion = fake_class(runner, "motion", {"get_motion": lambda *a: [], "get_mymotion": lambda *a: []})
    sp = mod("openpibo.speech")
    sp.SpeechOnDevice = fake_class(runner, "speech", {"stt": lambda *a, **k: runner.take("stt", "")})
    sp.Speech = fake_class(runner, "speech", {"stt": lambda *a, **k: runner.take("stt", ""),
                                               "call_llm": lambda *a, **k: "좋아요"})
    mod("openpibo.audio").Audio = fake_class(runner, "audio")
    ol = mod("openpibo.oled")
    ol.Oled = fake_class(runner, "oled")
    ol.OledByPiBrain = fake_class(runner, "oled")
    col = mod("openpibo.collect")
    for c in ("Wikipedia", "Weather", "News"):
        setattr(col, c, fake_class(runner, c.lower(), {"search_s": lambda *a, **k: "맑음"}))
    for name in ("vision_camera", "vision_detect", "vision_face", "vision_classify", "edu_v1"):
        m = mod(f"openpibo.{name}")
        m.__getattr__ = lambda attr, _n=name: fake_class(runner, attr.lower())
    root.__path__ = []
    t = types.ModuleType("time")
    t.sleep = runner.sleep
    t.time = lambda: runner.clock
    t.localtime = __import__("time").localtime
    t.strftime = __import__("time").strftime
    mods["time"] = t
    return mods


def run(python: str, scenario: dict | None = None) -> dict:
    runner = Runner(scenario or {})
    saved = {k: sys.modules.get(k) for k in install(runner)}
    sys.modules.update(install(runner))
    random.seed(0)
    lines = [0]

    def tracer(frame, event, arg):
        if event == "line" and frame.f_code.co_filename == "<prog>":
            lines[0] += 1
            if lines[0] > 200_000:
                raise Stop()
        return tracer

    out = {"ok": True, "stopped": False, "error": None}
    old = sys.gettrace()
    sys.settrace(tracer)
    try:
        exec(compile(python, "<prog>", "exec"),
             {"__name__": "__main__", "print": lambda *a, **k: runner.log("print", a, {})})
    except Stop:
        out["stopped"] = True
    except BaseException as e:                       # noqa: BLE001 (프로그램의 어떤 오류든 기록)
        out["ok"] = False
        out["error"] = f"{type(e).__name__}: {e}"
    finally:
        sys.settrace(old)
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    out["trace"] = runner.trace
    return out


if __name__ == "__main__":
    req = json.loads(sys.stdin.read())
    print(json.dumps(run(req["python"], req.get("scenario")), ensure_ascii=False))
