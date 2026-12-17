# Experiment 04 — 4-bit NF4 QLoRA Fine-Tuning (`Qwen2.5-1.5B-Instruct`, SRE Taxonomy v1 vs v2)

## Machine & Environment Specs
- **Host / OS**: Windows 11 (x86_64)
- **CPU**: AMD Ryzen 5 7600 (6C/12T, AM5)
- **GPU**: NVIDIA GeForce RTX 4060 (8,188 MiB VRAM, sm_89, Driver 610.88, CUDA 13.3)
- **RAM**: 32 GB DDR5-6200 MT/s (OC from 6000 MT/s, memtest stable, UCLK=MCLK 1:1)
- **NVIDIA Sysmem Fallback**: Prefer No Sysmem Fallback
- **Model Storage**: Local NVMe SSD (D:\LLM / D:\Project\llm-experiments\models)

## Experiment Config & Summary
- **Base Model**: `Qwen2.5-1.5B-Instruct` (NF4 4-bit + double quant, `bf16` compute, LoRA `r=16, alpha=32`, completion-only loss masking)
- **Objective**: Teach an internal Indonesian SRE incident routing JSON taxonomy on 8GB VRAM (`2.87 GB` peak) and fix v1's severity shift + catastrophic forgetting via 22% general-knowledge replay in v2.

## Key Findings (20 Strictly Held-Out Unseen Examples)
| Metric | Before | QLoRA v1 (160 SRE) | **QLoRA v2 (200 SRE + 56 Replay)** |
| :--- | :---: | :---: | :---: |
| Raw JSON & Schema Valid | `0/20` | `20/20 (100%)` | **`20/20 (100%)`** |
| Exact `sla_minutes` | `0/20` | `12/20 (60%)` | **`20/20 (100%)`** |
| **All Fields Exact** | `0/20` | `12/20 (60%)` | **`18/20 (90.0%)`** *(+30 pp)* |
| General Retention (KV Cache ID) | Intact | Mild forgetting | **Fully restored** |
