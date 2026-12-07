"""선호 학습(DPO): 학습을 마친 모델(예: runs/themaker-ko-v34/final)에 "좋은 답 / 나쁜 답" 짝을 보여 줘
나쁜 답 쪽으로 가지 않게 조금 더 학습합니다 (전체 미세조정, bf16, GPU 하나).

    python train_dpo.py --model runs/themaker-ko-v34/final --data data/dpo-v35.jsonl --out runs/themaker-ko-v35

- 가중치는 fp32, 계산은 bf16 (작은 학습률의 갱신이 사라지지 않게). 저장은 bf16.
- 손실 = DPO(beta) + alpha × 좋은 답의 NLL (+ --anchor면 일반 학습 대화 한 차례의 NLL: 일반 대화 말투를 지킴). 기준 모델은 처음 모델이고, 기준 확률은 학습 전에 한 번 계산해 둡니다
  (모델을 두 개 올리지 않음).
- 데이터 한 줄: {"prompt": [메시지...], "chosen": "...", "rejected": "...", "tools": bool} (dpo_data.py)
- 결과는 <out>/final (train.py의 final과 같은 모양이라 prune_vocab.py, export.py를 그대로 씀).
"""

from __future__ import annotations

import argparse
import json
import math
import random
import shutil
from pathlib import Path

from train import render


def encode(tok, ex: dict, max_len: int):
    """(좋은 답 ids, 좋은 답 길이, 나쁜 답 ids, 나쁜 답 길이) 또는 템플릿이 안 맞으면 None."""
    from tools import TOOLS

    tools = TOOLS if ex.get("tools") else None
    prompt = render(tok, ex["prompt"], True, tools)
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    out = []
    for ans in (ex["chosen"], ex["rejected"]):
        full = render(tok, ex["prompt"] + [{"role": "assistant", "content": ans}], False, tools)
        if not full.startswith(prompt):
            return None
        a_ids = tok(full[len(prompt):], add_special_tokens=False)["input_ids"]
        out += [(p_ids + a_ids)[-max_len:], len(a_ids)]
    return out


def answer_logp(model, ids: list[int], n: int, device):
    """대답 부분(마지막 n토큰)의 로그 확률 합."""
    import torch

    x = torch.tensor([ids], device=device)
    with torch.autocast("cuda", dtype=torch.bfloat16):     # 계산은 bf16, 가중치는 fp32
        logits = model(input_ids=x).logits[:, :-1]
    logits = logits.float()
    logp = torch.log_softmax(logits, -1).gather(-1, x[:, 1:].unsqueeze(-1)).squeeze(-1)
    return logp[0, -n:].sum()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True, help="학습을 마친 모델 폴더 (train.py의 <out>/final)")
    p.add_argument("--data", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--beta", type=float, default=0.1)
    p.add_argument("--alpha", type=float, default=0.2, help="좋은 답 NLL의 무게 (말이 무너지지 않게)")
    p.add_argument("--lr", type=float, default=1e-6)
    p.add_argument("--epochs", type=int, default=2)
    p.add_argument("--accum", type=int, default=8)
    p.add_argument("--max-len", type=int, default=1536)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--anchor", help="함께 볼 일반 학습 데이터 (예: data/train-themaker-v34.jsonl). 짝마다 여기서 한 차례를 "
                                    "골라 그 대답의 NLL을 더함 → 안전 대화만 보다가 일반 대화 말투가 흔들리지 않게")
    p.add_argument("--history", type=int, default=0, help="함께 볼 일반 대화의 앞 대화를 최근 몇 번으로 (train.py --history와 같게)")
    p.add_argument("--anchor-weight", type=float, default=1.0)
    p.add_argument("--anchor-n", type=int, default=3000, help="일반 학습 데이터에서 뽑아 둘 차례 수")
    args = p.parse_args()

    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.cuda.is_available():
        raise SystemExit("GPU가 안 보여요")
    device = "cuda"
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    tok = AutoTokenizer.from_pretrained(args.model)
    # 가중치는 fp32로: 학습률이 작아(1e-6) bf16 가중치에서는 갱신이 반올림에 묻혀 사라짐
    new = tuple(int(x) for x in transformers.__version__.split(".")[:2]) >= (4, 56)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, **({"dtype": torch.float32} if new else {"torch_dtype": torch.float32})).to(device)

    rows, broken = [], 0
    for line in Path(args.data).read_text(encoding="utf-8").splitlines():
        if line.strip():
            e = encode(tok, json.loads(line), args.max_len)
            if e is None:
                broken += 1
            else:
                rows.append(e)
    print(f"짝 {len(rows)}개, 템플릿이 안 맞아 뺀 것 {broken}개", flush=True)
    if not rows or broken > 0.02 * (len(rows) + broken):
        raise SystemExit("대화 템플릿이 예상과 달라 학습할 수 없어요")

    anchors = []
    if args.anchor:
        from train import targets
        lines = [l for l in Path(args.anchor).read_text(encoding="utf-8").splitlines() if l.strip()]
        random.shuffle(lines)
        # 절반은 도구를 부르는 대화의 차례로: 말로 답하는 짝만 보다가 도구 부르는 법을 잊지 않게 (v4d 도구 80% → 72%였음)
        talk, call = [], []
        half = args.anchor_n // 2
        for line in lines:
            ex = json.loads(line)
            if str(ex.get("id", "")).startswith(("v3-pairs", "v3-hn")):    # 짝 데이터와 같은 대화는 빼고
                continue
            is_call = any(m.get("tool_calls") for m in ex["messages"])
            pool = call if is_call else talk
            if len(pool) >= half:
                if len(talk) >= half and len(call) >= half:
                    break
                continue
            for t in targets(tok, ex, args.max_len, args.history):
                if t is not None:
                    pool.append(t)
        anchors = talk[:half] + call[:half]
        print(f"함께 볼 학습 차례 {len(anchors)}개 (말 {len(talk[:half])}, 도구 부르기 포함 {len(call[:half])}, "
              f"무게 {args.anchor_weight})", flush=True)

    def anchor_nll():
        ids, labels = random.choice(anchors)
        x = torch.tensor([ids], device=device)
        y = torch.tensor([labels[1:]], device=device)
        with torch.autocast("cuda", dtype=torch.bfloat16):
            logits = model(input_ids=x).logits[:, :-1]
        return torch.nn.functional.cross_entropy(logits.float().reshape(-1, logits.shape[-1]), y.reshape(-1),
                                                 ignore_index=-100)

    # 기준 확률 (처음 모델) + 학습 전에 이미 좋은 답을 더 높게 보는 비율
    model.eval()
    ref = []
    with torch.no_grad():
        for c, nc, r, nr in rows:
            ref.append((answer_logp(model, c, nc, device).item(), answer_logp(model, r, nr, device).item()))
    print(f"학습 전: 좋은 답을 더 높게 보는 짝 {sum(a > b for a, b in ref)}/{len(ref)}", flush=True)

    model.train()
    model.gradient_checkpointing_enable()
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.0)
    steps = math.ceil(len(rows) / args.accum) * args.epochs
    warm = max(1, steps // 10)
    sched = torch.optim.lr_scheduler.LambdaLR(     # 앞 10%는 천천히 올리고 그다음 0까지 곧게 내림
        opt, lambda s: (s + 1) / warm if s < warm else max(0.0, (steps - s) / max(1, steps - warm)))
    order = list(range(len(rows)))
    step = 0
    for epoch in range(args.epochs):
        random.shuffle(order)
        tot = acc = 0.0
        for k, i in enumerate(order, 1):
            c, nc, r, nr = rows[i]
            rc, rr = ref[i]
            pc = answer_logp(model, c, nc, device)
            pr = answer_logp(model, r, nr, device)
            margin = args.beta * ((pc - rc) - (pr - rr))
            loss = -torch.nn.functional.logsigmoid(margin) + args.alpha * (-pc / nc)
            if anchors:
                loss = loss + args.anchor_weight * anchor_nll()
            (loss / args.accum).backward()
            tot += loss.item()
            acc += float(margin.item() > 0)
            if k % args.accum == 0 or k == len(order):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
                sched.step()
                opt.zero_grad(set_to_none=True)
                step += 1
                if step % 10 == 0:
                    print(f"  {epoch + 1}회 {k}/{len(order)} 손실 {tot / k:.3f} 좋은 답 쪽 {acc / k:.0%}", flush=True)
        print(f"{epoch + 1}회 끝: 손실 {tot / len(order):.3f}, 좋은 답 쪽 {acc / len(order):.0%}", flush=True)

    model.eval()
    with torch.no_grad():
        after = sum(answer_logp(model, c, nc, device).item() > answer_logp(model, r, nr, device).item()
                    for c, nc, r, nr in rows)
    print(f"학습 뒤: 좋은 답을 더 높게 보는 짝 {after}/{len(rows)}", flush=True)

    final = Path(args.out) / "final"
    final.mkdir(parents=True, exist_ok=True)
    model.gradient_checkpointing_disable()
    model.to(torch.bfloat16).save_pretrained(final, safe_serialization=True)   # 처음 모델과 같은 bf16으로
    tok.save_pretrained(final)
    for f in Path(args.model).iterdir():          # 템플릿 등 처음 모델 폴더에만 있던 것
        if f.is_file() and f.suffix != ".safetensors" and not (final / f.name).exists():
            shutil.copy(f, final / f.name)
    (Path(args.out) / "dpo-settings.json").write_text(json.dumps(vars(args), ensure_ascii=False, indent=1))
    print(f"저장: {final}", flush=True)


if __name__ == "__main__":
    main()
