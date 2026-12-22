"""swap_translate.py를 가짜 longrun으로 끝까지: 에폭 저장을 기다려 멈추고, 번역을 돌리고, 멈춘 에폭부터 이어지는지."""
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not Path("/proc/self/environ").exists(), reason="Linux만")

LONG_RUN = '''
import fcntl, json, os, subprocess, sys, time
from pathlib import Path
root = Path(sys.argv[sys.argv.index("--root") + 1]) if "--root" in sys.argv else Path(os.environ["FAKE_ROOT"])
if "--internal" in sys.argv:
    run = root / "hub" / "quickdraw-cls-l"
    def train(resume): pass
    train(resume=(run / "last.pt").exists())
    start = 0
    if (run / "last.pt").exists():
        start = json.loads((run / "last.pt").read_text())["epoch"] + 1
        print(f"resuming {run} at epoch {start + 1}, best top-1", flush=True)
    for e in range(start, 1000):
        time.sleep(1)
        (run / "last.pt").write_text(json.dumps({"net": 1, "model": 1, "ema_updates": 1, "optimizer": 1, "epoch": e, "best": 1}))
    sys.exit()
lock = open(root / ".lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX)
while True:
    with (root / "logs" / "hubl-cls-quickdraw.log").open("a") as f:
        subprocess.Popen([sys.executable, "-u", __file__, "--root", str(root), "--internal", "hub-cls", "quickdraw", "l"],
                         stdout=f, stderr=f, start_new_session=True).wait()
    time.sleep(0.3)
'''


def kill(root):
    for p in Path("/proc").iterdir():
        if p.name.isdigit():
            try:
                if f"FAKE_ROOT={root}".encode() in (p / "environ").read_bytes() and b"long_run.py" in (p / "cmdline").read_bytes():
                    os.kill(int(p.name), signal.SIGKILL)
            except OSError:
                pass


@pytest.mark.parametrize("ok", [True, False])
def test_swap(tmp_path, ok):
    root, ed, here, fake = (tmp_path / d for d in ("longrun", "ed", "chat", "bin"))
    for d in (root / "logs", root / "hub" / "quickdraw-cls-l", ed / "tools", here, fake):
        d.mkdir(parents=True)
    (ed / "tools" / "long_run.py").write_text(LONG_RUN)
    (fake / "torch.py").write_text("import json\ndef load(p, **k): return json.loads(open(p).read())\n")
    shutil.copy(ROOT / "swap_translate.py", here)
    (here / "train_general.sh").write_text(f'cp {root}/hub/quickdraw-cls-l/last.pt seen; echo "ONLY=$ONLY"; sleep 2; cp {root}/hub/quickdraw-cls-l/last.pt seen2\n'
                                           f'flock -n {root}/.lock true && echo FREE; exit {0 if ok else 1}\n')
    for name, body in (("nvidia-smi", "echo 41"), ("systemctl", "exit 3")):
        (fake / name).write_text("#!/bin/bash\n" + body + "\n")
        (fake / name).chmod(0o755)
    env = {**os.environ, "PATH": f"{fake}:{os.environ['PATH']}", "PYTHONPATH": str(fake), "FAKE_ROOT": str(root), "SECRET_MARK": "kept", "SWAP_TICK": "0.1"}
    try:
        first = subprocess.Popen([sys.executable, "-u", "tools/long_run.py", "--only", "x"], cwd=ed, env=env, stdout=(root / "drv.out").open("a"), start_new_session=True)
        while not (root / "hub" / "quickdraw-cls-l" / "last.pt").exists():
            time.sleep(0.1)
        r = subprocess.run([sys.executable, "swap_translate.py", "--check"], cwd=here, env=env, capture_output=True, text=True)
        assert "이어서 할 수 있음" in r.stdout and first.poll() is None, r
        subprocess.run([sys.executable, "swap_translate.py"], cwd=here, env=env, check=True, capture_output=True)
        text, end = "", time.time() + 30
        while "이어짐 확인" not in text and time.time() < end:
            time.sleep(0.2)
            text = (here / "logs" / "swap.log").read_text()
        assert "이어짐 확인" in text, text
        assert ("번역 학습 끝" if ok else "도중에 멈춤") in text
        assert (here / "seen").read_text() == (here / "seen2").read_text()          # 번역 동안 quickdraw는 꺼져 있음
        got = (here / "logs" / "train-translate.log").read_text()
        assert "ONLY=translate" in got and "FREE" not in got                       # longrun 잠금을 쥐고 있음
        import json
        assert f"at epoch {json.loads((here / 'seen').read_text())['epoch'] + 2}," in text       # 멈춘 바로 다음 에폭부터
        assert first.wait(5) == -signal.SIGTERM
        new = [p for p in Path("/proc").iterdir() if p.name.isdigit() and b"tools/long_run.py\0--only\0x" in (p / "cmdline").read_bytes()]
        assert len(new) == 1 and b"SECRET_MARK=kept" in (new[0] / "environ").read_bytes()
        assert "kept" not in text
    finally:
        kill(root)


def test_nothing_to_swap():
    r = subprocess.run([sys.executable, "swap_translate.py", "--check"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode and "아무것도 멈추지 않았어요" in r.stderr
