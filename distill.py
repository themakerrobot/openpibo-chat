"""증류(knowledge distillation): 큰 Qwen3.5 선생(예: v3.1 데이터로 학습한 4B)의 다음 토큰 확률을
작은 학생(Qwen3.5-0.8B)이 따라 배우게 합니다 (전체 미세조정, bf16, GPU 하나).

    python distill.py --student Qwen/Qwen3.5-0.8B --teacher runs/teacher-ko-4b/final \
        --data dataset/themaker-ko-chat.jsonl dataset/themaker-ko-tools.jsonl --out runs/themaker-ko-kd --lang ko

- 학습 차례는 train.py와 똑같이 만듦 (같은 데이터, 같은 대화 템플릿, 대답에만 손실).
- 손실 = alpha × 정답 글의 CE + (1 - alpha) × KL(선생 ‖ 학생) (대답 토큰마다, 어휘 전체 확률).
  정답 글만 보는 지금 학습(train.py)과 달리, 선생이 "다음에 올 만한 말"을 얼마나 그럴듯하게 보는지까지 배움.
  Qwen이 자기 작은 모델(Qwen3 0.6B 등)을 큰 모델에서 만든 방식과 같은 갈래 (그쪽은 여기에 학생이 직접 한
  대답으로 하는 증류를 더함).
- 선생과 학생은 같은 토크나이저여야 함 (Qwen3.5 가족끼리). 다르면 멈춤.
- 어휘 줄이기(prune_vocab.py)는 증류가 끝난 학생에만 (선생 확률을 어휘 전체로 맞추려고).
- 결과는 <out>/final (train.py의 final과 같은 모양이라 prune_vocab.py, export.py를 그대로 씀).
"""

from __future__ import annotations

import argparse
import gc
import math
import shutil
from pathlib import Path

from train import build_rows


def kd_loss(s_logits, t_logits, labels, alpha: float, temp: float = 1.0):
    """학생·선생 로짓(배치, 길이, 어휘)과 labels(-100은 손실 없음) → (전체 손실, CE, KL).
    로짓은 다음 토큰 예측이라 한 칸 밀어서 맞춤. 대답 토큰 자리에서만 계산 (메모리도 그 자리만큼만)."""
    import torch
    import torch.nn.functional as F

    lab = labels[:, 1:]
    pos = lab != -100
    s = s_logits[:, :-1][pos].float()            # (대답 토큰 수, 어휘)
    t = t_logits[:, :-1][pos].float()
    y = lab[pos]
    ce = F.cross_entropy(s, y)
    if alpha >= 1.0:
        return ce, ce.detach(), torch.zeros((), device=s.device)
    t_logp = F.log_softmax(t / temp, dim=-1)
    s_logp = F.log_softmax(s / temp, dim=-1)
    kl = (t_logp.exp() * (t_logp - s_logp)).sum(-1).mean() * temp * temp
    return alpha * ce + (1 - alpha) * kl, ce.detach(), kl.detach()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--student", required=True)
    p.add_argument("--teacher", required=True)
    p.add_argument("--data", required=True, nargs="+")
    p.add_argument("--out", required=True)
    p.add_argument("--lang", choices=["ko", "en"], default="ko", help="직접 쓴 대화의 시스템 글")
    p.add_argument("--extra", help="직접 쓴 대화 (기본: --data 옆의 extra.txt)")
    p.add_argument("--alpha", type=float, default=0.5, help="정답 글 CE의 몫 (나머지가 선생 KL)")
    p.add_argument("--temp", type=float, default=1.0)
    p.add_argument("--epochs", type=float, default=2)
    p.add_argument("--lr", type=float, default=2e-5)
    p.add_argument("--batch", type=int, default=2)
    p.add_argument("--accum", type=int, default=16)
    p.add_argument("--max-len", type=int, default=1536)
    p.add_argument("--allow-cpu", action="store_true", help="GPU 없이 (시험용, 아주 느림)")
    args = p.parse_args()

    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments

    out = Path(args.out)
    if (out / "final" / "config.json").exists():
        print(f"{out / 'final'}: 이미 끝남", flush=True)
        return
    if not torch.cuda.is_available() and not args.allow_cpu:
        raise SystemExit("GPU가 안 보여요: nvidia-smi를 확인하세요")
    tok = AutoTokenizer.from_pretrained(args.student)
    t_tok = AutoTokenizer.from_pretrained(args.teacher)
    if tok.get_vocab() != t_tok.get_vocab():
        raise SystemExit("선생과 학생의 토크나이저가 달라 증류할 수 없어요 (같은 Qwen3.5 가족이어야 함)")
    rows = build_rows(tok, args.data, args.max_len, args.extra, args.lang)
    pad = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
    vocab = len(tok)

    def collate(batch):
        n = max(len(b["input_ids"]) for b in batch)
        ids = torch.full((len(batch), n), pad)
        labels = torch.full((len(batch), n), -100)
        mask = torch.zeros((len(batch), n), dtype=torch.long)
        for i, b in enumerate(batch):
            k = len(b["input_ids"])
            ids[i, :k] = torch.tensor(b["input_ids"])
            labels[i, :k] = torch.tensor(b["labels"])
            mask[i, :k] = 1
        return {"input_ids": ids, "labels": labels, "attention_mask": mask}

    new = tuple(int(x) for x in transformers.__version__.split(".")[:2]) >= (4, 56)
    dt = torch.bfloat16 if torch.cuda.is_available() else torch.float32
    kw = {"dtype": dt} if new else {"torch_dtype": dt}
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    teacher = AutoModelForCausalLM.from_pretrained(args.teacher, **kw).to(dev).eval()
    for q in teacher.parameters():
        q.requires_grad_(False)
    print(f"선생 {args.teacher} ({sum(q.numel() for q in teacher.parameters()) / 1e9:.2f}B) → "
          f"학생 {args.student}, alpha {args.alpha}, 온도 {args.temp}", flush=True)

    class KD(Trainer):
        def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
            labels = inputs["labels"]
            s = model(input_ids=inputs["input_ids"], attention_mask=inputs["attention_mask"]).logits[..., :vocab]
            with torch.no_grad():
                t = teacher(input_ids=inputs["input_ids"], attention_mask=inputs["attention_mask"]).logits[..., :vocab]
            loss, ce, kl = kd_loss(s, t, labels, args.alpha, args.temp)
            self._parts = (ce.item(), kl.item())
            return (loss, None) if return_outputs else loss

        def log(self, logs, *a, **k):
            if hasattr(self, "_parts") and "loss" in logs:
                logs["ce"], logs["kl"] = round(self._parts[0], 4), round(self._parts[1], 4)
            super().log(logs, *a, **k)

    def load():
        return AutoModelForCausalLM.from_pretrained(args.student, **kw)

    model = load()
    out.mkdir(parents=True, exist_ok=True)
    batch, accum = args.batch, args.accum
    while True:
        steps = math.ceil(len(rows) / (batch * accum)) * args.epochs
        targs = TrainingArguments(
            output_dir=str(out), num_train_epochs=args.epochs, learning_rate=args.lr,
            per_device_train_batch_size=batch, gradient_accumulation_steps=accum,
            lr_scheduler_type="cosine", warmup_steps=max(1, int(0.03 * steps)), weight_decay=0.0,
            bf16=torch.cuda.is_available(), gradient_checkpointing=True, logging_steps=20,
            save_strategy="no", report_to=[], dataloader_num_workers=2 if torch.cuda.is_available() else 0,
            seed=0, remove_unused_columns=False, use_cpu=not torch.cuda.is_available())
        trainer = KD(model=model, args=targs, train_dataset=rows, data_collator=collate)
        print(f"배치 {batch} × 누적 {accum} (한 걸음에 {batch * accum}개), 학습 차례 {len(rows)}개", flush=True)
        try:
            trainer.train()
            break
        except torch.OutOfMemoryError:
            if batch == 1:
                raise
            batch, accum = batch // 2, accum * 2     # 한 걸음에 보는 양은 같게
            print(f"GPU 메모리 부족: 배치 {batch}로 줄여 처음부터 다시", flush=True)
            del trainer, model
            gc.collect()
            torch.cuda.empty_cache()
            for ck in out.glob("checkpoint-*"):
                shutil.rmtree(ck)
            model = load()
    trainer.save_model(str(out / "final"))
    tok.save_pretrained(str(out / "final"))
    print(f"저장: {out / 'final'}", flush=True)


if __name__ == "__main__":
    main()
