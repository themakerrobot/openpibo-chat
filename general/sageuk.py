"""themaker 사극 말투 (한국어, 체험 페이지 web/용, 시험 중): 아무 문장이나 넣으면 조선시대 말투로 바꿈.

바탕: gogamza/kobart-base-v2 (MIT, 1.24억 개). 예문: general/sageuk-pairs.txt (직접 씀), 시험: general/sageuk-test.txt (예문에 없는 문장)
첫 시험 (예문 154쌍, 12바퀴, CPU 97초): 시험 13문장 중 말투는 12개가 바뀌었지만, 뜻까지 온전한 것은 3개. 긴 문장에서 내용을 빠뜨림 → 예문이 더 필요함.
주의: 이 모델은 시작 표시와 끝 표시가 같은 번호(1)라서, 만들 때 decoder_input_ids=[[1, 1]] 로 시작해야 빈 답이 안 나옴.

    python general/sageuk.py --out runs/sageuk
"""
import argparse
import math
import random
import time
from pathlib import Path

import torch
from transformers import BartForConditionalGeneration, PreTrainedTokenizerFast

HERE = Path(__file__).resolve().parent
MARK, PAD = 1, 3    # 시작·끝 표시, 빈칸


def batch(tok, texts):
    ids = [[MARK] + tok.encode(t, add_special_tokens=False) + [MARK] for t in texts]
    w = max(map(len, ids))
    return torch.tensor([x + [PAD] * (w - len(x)) for x in ids])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="gogamza/kobart-base-v2")
    p.add_argument("--out", required=True)
    p.add_argument("--epochs", type=int, default=12)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--lr", type=float, default=5e-5)
    a = p.parse_args()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    torch.manual_seed(0)
    r = random.Random(0)
    tok, model = PreTrainedTokenizerFast.from_pretrained(a.base), BartForConditionalGeneration.from_pretrained(a.base).to(dev)
    assert (tok.bos_token_id, tok.eos_token_id, tok.pad_token_id) == (MARK, MARK, PAD)
    rows = [x.split("|") for x in (HERE / "sageuk-pairs.txt").read_text(encoding="utf-8").splitlines() if x.strip()]
    per = math.ceil(len(rows) / a.batch)
    opt, step, t0 = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=.01), 0, time.time()
    model.train()
    for e in range(1, a.epochs + 1):
        r.shuffle(rows)
        run = 0.0
        for i in range(0, len(rows), a.batch):
            x, y = (batch(tok, [z[j] for z in rows[i:i + a.batch]]).to(dev) for j in (0, 1))
            d = torch.cat([torch.full((len(y), 1), MARK, device=dev), y[:, :-1]], 1)
            step += 1
            for g in opt.param_groups:
                g["lr"] = a.lr * min(1, step / 15) * (1 - .9 * step / (per * a.epochs))
            q = model(input_ids=x, attention_mask=(x != PAD).long(), decoder_input_ids=d).logits
            loss = torch.nn.functional.cross_entropy(q.flatten(0, 1), y.masked_fill(y == PAD, -100).flatten(), label_smoothing=.05)
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            run += loss.item()
        print(f"{e}/{a.epochs} 손실 {run / per:.3f} · {time.time() - t0:.0f}초", flush=True)
    model.eval()
    model.save_pretrained(a.out)
    tok.save_pretrained(a.out)
    for t in (HERE / "sageuk-test.txt").read_text(encoding="utf-8").splitlines():
        with torch.no_grad():
            g = model.generate(batch(tok, [t]).to(dev), decoder_input_ids=torch.tensor([[MARK, MARK]], device=dev), num_beams=4, max_new_tokens=60, no_repeat_ngram_size=4, forced_eos_token_id=None)
        print(t, "→", tok.decode(g[0], skip_special_tokens=True).strip(), flush=True)


if __name__ == "__main__":
    main()
