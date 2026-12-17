"""
4-bit NF4 QLoRA Fine-Tuning + Before/After Evaluation on RTX 4060 8 GB.

Base model: D:/Project/llm-experiments/models/Qwen2.5-1.5B-Instruct
Dataset:    sre_train.jsonl (160) & sre_test.jsonl (20 held-out)
Notes:
  - Uses `use_kernels=False` on transformers==5.25.0 Windows (avoids missing triton).
  - Applies completion-only loss masking (`labels = -100` on prompt tokens).
"""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import bitsandbytes as bnb
import torch
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, get_cosine_schedule_with_warmup

REQUIRED_KEYS = {"route_team", "severity", "sla_minutes", "runbook_id", "pager_duty", "summary_id"}


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class MaskedChatDataset(Dataset):
    def __init__(self, items: list[dict], tokenizer) -> None:
        self.samples: list[dict] = []
        eos_id = tokenizer.eos_token_id
        for item in items:
            msgs_prompt = [
                {"role": "system", "content": item["system"]},
                {"role": "user", "content": item["user"]},
            ]
            prompt_text = tokenizer.apply_chat_template(
                msgs_prompt, tokenize=False, add_generation_prompt=True
            )
            prompt_ids = tokenizer(prompt_text, add_special_tokens=False)["input_ids"]
            answer_ids = tokenizer(item["assistant"], add_special_tokens=False)["input_ids"] + [eos_id]
            input_ids = prompt_ids + answer_ids
            labels = ([-100] * len(prompt_ids)) + answer_ids
            self.samples.append({"input_ids": input_ids, "labels": labels})

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> dict:
        return self.samples[idx]


def make_collate_fn(pad_id: int):
    def collate(batch: list[dict]) -> dict[str, torch.Tensor]:
        max_len = max(len(x["input_ids"]) for x in batch)
        input_ids, attn_mask, labels = [], [], []
        for x in batch:
            pad_n = max_len - len(x["input_ids"])
            input_ids.append(x["input_ids"] + [pad_id] * pad_n)
            attn_mask.append([1] * len(x["input_ids"]) + [0] * pad_n)
            labels.append(x["labels"] + [-100] * pad_n)
        return {
            "input_ids": torch.tensor(input_ids, dtype=torch.long),
            "attention_mask": torch.tensor(attn_mask, dtype=torch.long),
            "labels": torch.tensor(labels, dtype=torch.long),
        }

    return collate


@torch.inference_mode()
def generate_reply(model, tokenizer, system: str, user: str, max_new_tokens: int = 160) -> str:
    prompt_text = tokenizer.apply_chat_template(
        [{"role": "system", "content": system}, {"role": "user", "content": user}],
        tokenize=False,
        add_generation_prompt=True,
    )
    inputs = tokenizer(prompt_text, return_tensors="pt").to("cuda")
    out = model.generate(
        **inputs,
        do_sample=False,
        max_new_tokens=max_new_tokens,
        pad_token_id=tokenizer.pad_token_id,
        eos_token_id=tokenizer.eos_token_id,
    )
    gen_ids = out[0, inputs["input_ids"].shape[1] :]
    return tokenizer.decode(gen_ids, skip_special_tokens=True).strip()


def evaluate_model(model, tokenizer, test_items: list[dict]) -> dict:
    model.eval()
    raw_ok = 0
    schema_ok = 0
    route_ok = 0
    runbook_ok = 0
    sla_ok = 0
    all_exact = 0
    samples_out = []

    for item in test_items:
        reply = generate_reply(model, tokenizer, item["system"], item["user"], max_new_tokens=160)
        parsed = None
        is_raw = False
        is_schema = False
        try:
            parsed = json.loads(reply)
            if isinstance(parsed, dict):
                is_raw = True
                if REQUIRED_KEYS.issubset(parsed.keys()):
                    is_schema = True
        except json.JSONDecodeError:
            pass

        tgt = item["target"]
        r_ok = bool(parsed and parsed.get("route_team") == tgt["route_team"])
        rb_ok = bool(parsed and parsed.get("runbook_id") == tgt["runbook_id"])
        s_ok = bool(parsed and parsed.get("sla_minutes") == tgt["sla_minutes"])
        full_ok = bool(
            is_schema
            and r_ok
            and rb_ok
            and s_ok
            and parsed.get("severity") == tgt["severity"]
            and parsed.get("pager_duty") == tgt["pager_duty"]
        )
        raw_ok += int(is_raw)
        schema_ok += int(is_schema)
        route_ok += int(r_ok)
        runbook_ok += int(rb_ok)
        sla_ok += int(s_ok)
        all_exact += int(full_ok)

        samples_out.append(
            {
                "id": item["id"],
                "category": item["category"],
                "raw_json": is_raw,
                "schema_valid": is_schema,
                "all_exact": full_ok,
                "output": reply,
            }
        )

    retention = [
        {
            "id": "ret-python",
            "prompt": "Tulis fungsi Python singkat `is_palindrome(s: str) -> bool` tanpa penjelasan panjang.",
            "output": generate_reply(
                model,
                tokenizer,
                "You are a concise coding assistant.",
                "Tulis fungsi Python singkat `is_palindrome(s: str) -> bool` tanpa penjelasan panjang.",
                max_new_tokens=120,
            ),
        },
        {
            "id": "ret-kv-id",
            "prompt": "Jelaskan dalam 2 kalimat Bahasa Indonesia apa fungsi KV Cache pada LLM.",
            "output": generate_reply(
                model,
                tokenizer,
                "Jawab ringkas dalam Bahasa Indonesia.",
                "Jelaskan dalam 2 kalimat Bahasa Indonesia apa fungsi KV Cache pada LLM.",
                max_new_tokens=120,
            ),
        },
    ]

    n = len(test_items)
    return {
        "n_test": n,
        "raw_json_valid": f"{raw_ok}/{n}",
        "schema_valid": f"{schema_ok}/{n}",
        "exact_route_team": f"{route_ok}/{n}",
        "exact_runbook_id": f"{runbook_ok}/{n}",
        "exact_sla": f"{sla_ok}/{n}",
        "all_fields_exact": f"{all_exact}/{n}",
        "all_fields_pct": round(100.0 * all_exact / n, 1),
        "samples": samples_out,
        "retention": retention,
    }


def dir_size_mb(path: Path) -> float:
    return round(sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) / (1024 * 1024), 2)


def main() -> None:
    model_dir = r"D:\Project\llm-experiments\models\Qwen2.5-1.5B-Instruct"
    train_items = load_jsonl(Path(r"D:\Project\llm-experiments\finetune\sre_train.jsonl"))
    test_items = load_jsonl(Path(r"D:\Project\llm-experiments\finetune\sre_test.jsonl"))
    adapter_dir = Path(r"D:\Project\llm-experiments\finetune\adapters\qwen2.5-1.5b-sre-qlora")

    print("Loading tokenizer & 4-bit NF4 base model...", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(model_dir)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    bnb_cfg = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.bfloat16,
    )
    model = AutoModelForCausalLM.from_pretrained(
        model_dir,
        quantization_config=bnb_cfg,
        device_map={"": 0},
        use_kernels=False,
    )

    print("\n=== [Step A] Evaluating BEFORE QLoRA ===", flush=True)
    t_a = time.perf_counter()
    before_metrics = evaluate_model(model, tokenizer, test_items)
    print(
        f"Before -> raw={before_metrics['raw_json_valid']} schema={before_metrics['schema_valid']} "
        f"route={before_metrics['exact_route_team']} runbook={before_metrics['exact_runbook_id']} "
        f"exact={before_metrics['all_fields_exact']} ({time.perf_counter()-t_a:.1f}s)",
        flush=True,
    )

    print("\n=== [Step B] Preparing LoRA (r=16, alpha=32) & Training ===", flush=True)
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    lora_cfg = LoraConfig(
        r=16,
        lora_alpha=32,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    )
    model = get_peft_model(model, lora_cfg)
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    trainable_pct = round(100.0 * trainable / total, 2)
    print(f"Trainable params: {trainable:,} / {total:,} ({trainable_pct}%)", flush=True)

    ds = MaskedChatDataset(train_items, tokenizer)
    dl = DataLoader(ds, batch_size=2, shuffle=True, collate_fn=make_collate_fn(tokenizer.pad_token_id))
    epochs = 3
    grad_accum = 4
    total_opt_steps = math.ceil(len(dl) / grad_accum) * epochs

    opt = bnb.optim.PagedAdamW8bit(model.parameters(), lr=2e-4, weight_decay=0.01)
    sched = get_cosine_schedule_with_warmup(opt, num_warmup_steps=5, num_training_steps=total_opt_steps)

    torch.cuda.reset_peak_memory_stats()
    model.train()
    opt.zero_grad()

    opt_step = 0
    accum_loss = 0.0
    loss_curve: list[dict] = []
    t_train0 = time.perf_counter()

    for epoch in range(1, epochs + 1):
        for step_idx, batch in enumerate(dl, 1):
            batch = {k: v.to("cuda") for k, v in batch.items()}
            with torch.amp.autocast("cuda", dtype=torch.bfloat16):
                outputs = model(**batch)
                loss = outputs.loss / grad_accum
            loss.backward()
            accum_loss += float(loss.item())

            if step_idx % grad_accum == 0 or step_idx == len(dl):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
                sched.step()
                opt.zero_grad()
                opt_step += 1
                if opt_step == 1 or opt_step % 10 == 0 or opt_step == total_opt_steps:
                    rec = {"step": opt_step, "epoch": epoch, "loss": round(accum_loss, 4)}
                    loss_curve.append(rec)
                    print(f"  step {opt_step:02d}/{total_opt_steps} (ep {epoch}): loss={accum_loss:.4f}", flush=True)
                accum_loss = 0.0

    train_s = round(time.perf_counter() - t_train0, 2)
    peak_vram_mb = round(torch.cuda.max_memory_allocated() / (1024 * 1024), 1)
    adapter_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(adapter_dir)
    adapter_mb = dir_size_mb(adapter_dir)
    print(f"Training done in {train_s}s | Peak VRAM={peak_vram_mb} MB | Adapter={adapter_mb} MB", flush=True)

    print("\n=== [Step C] Evaluating AFTER QLoRA ===", flush=True)
    model.gradient_checkpointing_disable()
    model.config.use_cache = True
    after_metrics = evaluate_model(model, tokenizer, test_items)
    print(
        f"After  -> raw={after_metrics['raw_json_valid']} schema={after_metrics['schema_valid']} "
        f"route={after_metrics['exact_route_team']} runbook={after_metrics['exact_runbook_id']} "
        f"exact={after_metrics['all_fields_exact']}",
        flush=True,
    )

    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "base_model": model_dir,
        "quantization": "NF4 4-bit + double quant + bf16 compute",
        "lora_config": {"r": 16, "alpha": 32, "dropout": 0.05, "completion_only_loss": True},
        "train_examples": len(train_items),
        "test_examples": len(test_items),
        "trainable_params": trainable,
        "total_params": total,
        "trainable_pct": trainable_pct,
        "epochs": epochs,
        "optimizer_steps": opt_step,
        "train_time_s": train_s,
        "peak_vram_mb": peak_vram_mb,
        "adapter_dir": str(adapter_dir),
        "adapter_size_mb": adapter_mb,
        "loss_curve": loss_curve,
        "before": before_metrics,
        "after": after_metrics,
    }
    out_path = Path(r"D:\Project\llm-experiments\benchmarks\phase3_qlora_sre.json")
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved QLoRA report to {out_path}", flush=True)


if __name__ == "__main__":
    main()
