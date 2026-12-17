"""
4-bit NF4 QLoRA v2 Fine-Tuning + Evaluation on RTX 4060 8 GB.

Improvements over v1:
  - Uses sre_train_v2.jsonl (200 diverse SRE examples + 56 general ID/coding replay examples)
  - Eliminates catastrophic forgetting on Bahasa Indonesia explanations
  - Fixes severity/SLA shift under unseen prompt headers (WARNING / ESKALASI / Log monitoring)
  - Evaluates on the EXACT same held-out sre_test.jsonl (20 unseen examples) for fair comparison.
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
from torch.utils.data import DataLoader
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, get_cosine_schedule_with_warmup

from train_qlora import MaskedChatDataset, dir_size_mb, evaluate_model, load_jsonl, make_collate_fn


def main() -> None:
    model_dir = r"D:\Project\llm-experiments\models\Qwen2.5-1.5B-Instruct"
    train_items = load_jsonl(Path(r"D:\Project\llm-experiments\finetune\sre_train_v2.jsonl"))
    test_items = load_jsonl(Path(r"D:\Project\llm-experiments\finetune\sre_test.jsonl"))
    adapter_dir = Path(r"D:\Project\llm-experiments\finetune\adapters\qwen2.5-1.5b-sre-qlora-v2")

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

    print("\n=== [Step A] Preparing LoRA v2 (r=16, alpha=32, replay=22%) & Training ===", flush=True)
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
    epochs = 4
    grad_accum = 4
    total_opt_steps = math.ceil(len(dl) / grad_accum) * epochs

    opt = bnb.optim.PagedAdamW8bit(model.parameters(), lr=1.5e-4, weight_decay=0.01)
    sched = get_cosine_schedule_with_warmup(opt, num_warmup_steps=8, num_training_steps=total_opt_steps)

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
                if opt_step == 1 or opt_step % 16 == 0 or opt_step == total_opt_steps:
                    rec = {"step": opt_step, "epoch": epoch, "loss": round(accum_loss, 4)}
                    loss_curve.append(rec)
                    print(f"  step {opt_step:03d}/{total_opt_steps} (ep {epoch}): loss={accum_loss:.4f}", flush=True)
                accum_loss = 0.0

    train_s = round(time.perf_counter() - t_train0, 2)
    peak_vram_mb = round(torch.cuda.max_memory_allocated() / (1024 * 1024), 1)
    adapter_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(adapter_dir)
    adapter_mb = dir_size_mb(adapter_dir)
    print(f"Training done in {train_s}s | Peak VRAM={peak_vram_mb} MB | Adapter={adapter_mb} MB", flush=True)

    print("\n=== [Step B] Evaluating AFTER QLoRA v2 (same held-out sre_test.jsonl) ===", flush=True)
    model.gradient_checkpointing_disable()
    model.config.use_cache = True
    after_metrics = evaluate_model(model, tokenizer, test_items)
    print(
        f"After v2 -> raw={after_metrics['raw_json_valid']} schema={after_metrics['schema_valid']} "
        f"route={after_metrics['exact_route_team']} runbook={after_metrics['exact_runbook_id']} "
        f"sla={after_metrics['exact_sla']} exact={after_metrics['all_fields_exact']} ({after_metrics['all_fields_pct']}%)",
        flush=True,
    )
    for ret in after_metrics["retention"]:
        print(f"  [{ret['id']}] {ret['output']!r}", flush=True)

    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "version": "v2-replay-diverse",
        "base_model": model_dir,
        "quantization": "NF4 4-bit + double quant + bf16 compute",
        "lora_config": {"r": 16, "alpha": 32, "dropout": 0.05, "lr": 1.5e-4, "completion_only_loss": True},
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
        "after": after_metrics,
    }
    out_path = Path(r"D:\Project\llm-experiments\benchmarks\phase3_qlora_sre_v2.json")
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved QLoRA v2 report to {out_path}", flush=True)


if __name__ == "__main__":
    main()
