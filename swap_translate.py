#!/usr/bin/env python3
"""longrun의 quickdraw 분류 학습을 잠깐 멈추고 번역 모델을 먼저 학습한 뒤, quickdraw를 멈춘 에폭부터 이어서 함 (학습 PC에서).

    cd ~/openpibo-chat && git pull && python3 swap_translate.py          # 이번 에폭이 끝나 저장되면 바꿈 (돌린 것을 잃지 않음)
    python3 swap_translate.py --check                                    # 아무것도 멈추지 않고, 바꿀 수 있는지만 봄
    tail -f logs/swap.log                                                # 진행 (번역 학습은 logs/train-translate.log)

하는 일: ① 다음 에폭 저장(last.pt)을 기다림 ② last.pt에 이어서 하는 데 필요한 것이 다 있는지 열어 보고 사본을 둠
③ longrun(재시도하는 부모 먼저)과 학습을 멈춤 ④ 번역 학습 ⑤ longrun을 처음과 같은 명령·환경으로 다시 켬 → last.pt에서 이어짐.
번역이 실패해도 ⑤는 꼭 함. longrun의 잠금(.lock)을 잡고 있어 그 사이 다른 longrun이 끼어들지 않음.
"""
import argparse
import fcntl
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOG = HERE / "logs" / "swap.log"
STEP = ["--internal", "hub-cls", "quickdraw", "l"]
NEED = {"net", "model", "ema_updates", "optimizer", "epoch", "best"}
TICK = float(os.environ.get("SWAP_TICK", 10))


def say(msg: str) -> None:
    print(time.strftime("%m-%d %H:%M ") + msg, flush=True)


def cmdline(pid: int) -> list[str]:
    try:
        return [a for a in Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").split("\0") if a]
    except OSError:
        return []


def alive(pid: int) -> bool:
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def find() -> tuple[int, int]:
    """(longrun 부모, quickdraw 학습)."""
    kids = [int(p.name) for p in Path("/proc").iterdir() if p.name.isdigit()
            and (c := cmdline(int(p.name))) and any(a.endswith("long_run.py") for a in c) and c[-4:] == STEP
            and os.getpgid(int(p.name)) == int(p.name)]       # 데이터 읽는 일꾼 말고 맨 위 하나
    if len(kids) != 1:
        raise SystemExit(f"quickdraw 학습을 하나로 못 찾음 (찾은 수 {len(kids)}). 아무것도 멈추지 않았어요")
    kid = kids[0]
    parent = int(Path(f"/proc/{kid}/stat").read_text().rsplit(")", 1)[1].split()[1])
    c = cmdline(parent)
    if not any(a.endswith("long_run.py") for a in c) or "--internal" in c:
        raise SystemExit(f"학습의 부모({parent})가 longrun이 아님. 아무것도 멈추지 않았어요")
    return parent, kid


def look(python: str, last: Path, env: dict, cwd: str) -> int:
    """last.pt를 열어 이어서 할 수 있는지 보고 끝난 에폭 수를 돌려줌."""
    code = ("import sys, torch; s = torch.load(sys.argv[1], map_location='cpu', weights_only=False); "
            f"miss = {sorted(NEED)!r}; miss = [k for k in miss if k not in s]; "
            "print('MISS', miss) if miss else print('EPOCH', s['epoch'] + 1)")
    r = subprocess.run([python, "-c", code, str(last)], capture_output=True, text=True, cwd=cwd, env={**env, "CUDA_VISIBLE_DEVICES": ""})
    out = r.stdout.split()
    if len(out) != 2 or out[0] != "EPOCH":
        raise RuntimeError(f"last.pt로 이어서 할 수 없음: {r.stdout.strip()} {r.stderr.strip()[-300:]}")
    return int(out[1])


def gpu_used() -> int:
    return int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, check=True).stdout.split()[0])


def stop(parent: int, kid: int) -> None:
    os.kill(parent, signal.SIGTERM)                  # 부모 먼저: 살아 있으면 학습을 2분 뒤 다시 켬
    for _ in range(60):
        if not alive(parent):
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("longrun 부모가 안 꺼짐. 학습은 그대로 두었어요")
    os.killpg(kid, signal.SIGTERM)
    for i in range(120):
        if not alive(kid):
            return
        if i == 60:
            os.killpg(kid, signal.SIGKILL)
        time.sleep(0.5)
    raise RuntimeError("quickdraw 학습이 안 꺼짐")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    p.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    args = p.parse_args()
    parent, kid = find()
    cmd, cwd = cmdline(parent), os.readlink(f"/proc/{parent}/cwd")
    env = dict(e.split("=", 1) for e in Path(f"/proc/{parent}/environ").read_bytes().decode(errors="replace").split("\0") if "=" in e)
    kc = cmdline(kid)
    python, root = kc[0], Path(kc[kc.index("--root") + 1]).expanduser()
    run, log = root / "hub" / "quickdraw-cls-l", root / "logs" / "hubl-cls-quickdraw.log"
    last = run / "last.pt"
    src = next(Path(a) if a.startswith("/") else Path(cwd) / a for a in cmd if a.endswith("long_run.py"))
    if 'resume=(run / "last.pt").exists()' not in src.read_text(encoding="utf-8"):
        raise SystemExit(f"{src}에 이어서 하는 부분이 없음. 아무것도 멈추지 않았어요")
    if subprocess.run(["systemctl", "is-active", "--quiet", "translate"]).returncode == 0:
        raise SystemExit("번역 학습(unit translate)이 이미 걸려 있음: sudo systemctl stop translate 뒤에 다시")
    done = look(python, last, env, cwd)
    say(f"longrun {parent}, quickdraw 학습 {kid}, 저장된 에폭 {done}: 이어서 할 수 있음")
    if args.check:
        return
    LOG.parent.mkdir(exist_ok=True)
    if not args.inside:                              # 터미널을 닫아도 계속 (longrun과 같은 방식)
        with LOG.open("a") as f:
            subprocess.Popen([sys.executable, "-u", str(Path(__file__).resolve()), "--inside"], stdout=f, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, start_new_session=True, cwd=HERE)
        print(f"걸어 둠. 이번 에폭이 끝나면 바꿈. 진행: tail -f {LOG}")
        return

    mtime = last.stat().st_mtime
    say("이번 에폭이 끝나 저장되기를 기다리는 중")
    while last.stat().st_mtime == mtime:
        if not alive(kid):
            raise SystemExit("기다리는 동안 quickdraw 학습이 끝나거나 꺼짐. 아무것도 하지 않음")
        time.sleep(TICK)
    size = -1
    while last.stat().st_size != size:               # 다 써질 때까지
        size = last.stat().st_size
        time.sleep(TICK)
    now = look(python, last, env, cwd)
    if now <= done:
        raise SystemExit(f"새로 저장된 에폭이 이상함 ({done} → {now}). 아무것도 멈추지 않았어요")
    shutil.copy2(last, run / "last-before-swap.pt")
    say(f"에폭 {now}까지 저장됨 (사본 {run / 'last-before-swap.pt'}). quickdraw를 멈춤")
    out = os.readlink(f"/proc/{parent}/fd/1")        # 다시 켤 때 같은 파일에 이어 적음
    out = Path(out) if Path(out).is_file() else root / "resume.out"
    stop(parent, kid)
    lock = None
    try:
        lock = open(root / ".lock", "a")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for _ in range(60):
            if gpu_used() < 1500:
                break
            time.sleep(TICK / 2)
        else:
            raise RuntimeError("quickdraw를 껐는데도 GPU가 안 빔")
        say("번역 학습 시작 → logs/train-translate.log")
        with (HERE / "logs" / "train-translate.log").open("w") as f:
            r = subprocess.run(["bash", "train_general.sh"], cwd=HERE, env={**os.environ, "ONLY": "translate"}, stdout=f, stderr=subprocess.STDOUT)
        say("번역 학습 끝" if r.returncode == 0 else f"번역 학습이 도중에 멈춤 (코드 {r.returncode}). 로그를 볼 것")
    except Exception as e:                           # 무엇이 잘못돼도 quickdraw는 다시 켬
        say(f"번역을 못 함: {e}")
    finally:
        if lock:
            lock.close()
        before = log.stat().st_size
        with out.open("a") as f:
            new = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        say(f"quickdraw 다시 켬 (longrun {new.pid})")
    for _ in range(180):
        with log.open("rb") as f:
            f.seek(before)
            text = f.read().decode(errors="replace")
        hit = [x for x in text.splitlines() if x.startswith("resuming ")]
        if hit:
            say(f"이어짐 확인: {hit[-1]}")
            return
        time.sleep(TICK)
    say(f"30분 안에 이어졌다는 줄이 안 나옴. {log} 를 볼 것")


if __name__ == "__main__":
    main()
