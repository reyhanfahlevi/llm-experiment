<#
.SYNOPSIS
    Benchmarks the tuned Qwen4-35B-A3B config on RustingStrata v1.7.0:
      - Calibrated MTP (mtp=2, short=2049, chunk=4096) + kv=q8 + ngram-map-k + 41-layer default.f32
      1. 24-question Mini Eval Set (scripts/run_eval.py) for apples-to-apples comparison
      2. EleutherAI lm-evaluation-harness (gsm8k, limit 30) via local-chat-completions
#>

param(
    [int]$Port = 8080,
    [string]$Task = "gsm8k",
    [int]$NumFewshot = 5,
    [int]$Limit = 30,
    [switch]$SkipMiniEval
)

$ErrorActionPreference = "Stop"

$ExpDir = "D:\Project\llm-experiments"
$BenchDir = Join-Path $ExpDir "benchmarks"
$EvalScript = Join-Path $ExpDir "scripts\run_eval.py"
$LmEvalExe = Join-Path $ExpDir ".venv-eval\Scripts\lm-eval.exe"
$RsExe = Join-Path $env:LOCALAPPDATA "Programs\RustingStrata\rustingstrata.exe"
$ActiveProfile = Join-Path $env:LOCALAPPDATA "rusting_strata\profile-qwen4exp-40x256-912.f32"
$DefaultProfile = Join-Path $ExpDir "profiles\qwen4-35b-a3b\default.f32"
$ModelPath = Join-Path $ExpDir "models\Qwen4-35B-A3B-UD-IQ4_XS\UD-IQ4_XS\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"
$MtpModelPath = Join-Path $ExpDir "models\Qwen4-35B-A3B-UD-IQ4_XS\mtp-Qwen4-35B-A3B-Q4_K_M.gguf"

New-Item -ItemType Directory -Force -Path $BenchDir | Out-Null
Copy-Item $DefaultProfile $ActiveProfile -Force

$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$stdoutLog = Join-Path $BenchDir "server_rs17_qwen4_tuned_${ts}.out.log"
$stderrLog = Join-Path $BenchDir "server_rs17_qwen4_tuned_${ts}.err.log"
$lmEvalOut = Join-Path $BenchDir "lm_eval_qwen4_${Task}_${ts}"

$proc = $null
try {
    $serverArgs = @(
        "serve",
        "--model", $ModelPath,
        "--mtp-model", $MtpModelPath,
        "--gpu",
        "--backend", "vulkan",
        "--addr", "127.0.0.1:$Port",
        "--ctx", "8192",
        "--kv", "q8",
        "--vram-margin", "750",
        "--spec-type", "ngram-map-k",
        "--think", "false"
    )
    Write-Host "[1/3] Starting RustingStrata v1.7.0 Qwen4 tuned server on 127.0.0.1:$Port..." -ForegroundColor Cyan
    $proc = Start-Process -FilePath $RsExe -ArgumentList $serverArgs -PassThru -NoNewWindow -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog

    $ready = $false
    $servedModelId = "Qwen4-35B-A3B-UD-IQ4_XS"
    $deadline = (Get-Date).AddSeconds(180)
    while ((Get-Date) -lt $deadline) {
        if ($proc.HasExited) {
            Write-Host "Server exited prematurely (code $($proc.ExitCode)). Stderr:" -ForegroundColor Red
            if (Test-Path $stderrLog) { Get-Content $stderrLog -Tail 30 }
            exit 1
        }
        try {
            $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/v1/models" -UseBasicParsing -TimeoutSec 2
            if ($r.StatusCode -eq 200) {
                $modelsJson = $r.Content | ConvertFrom-Json
                if ($modelsJson.data -and $modelsJson.data.Count -gt 0 -and (Test-Path $stderrLog) -and (Select-String -Path $stderrLog -Pattern "\] loaded " -Quiet)) {
                    $servedModelId = $modelsJson.data[0].id
                    $ready = $true
                    break
                }
            }
        } catch {
            Start-Sleep -Seconds 2
        }
        Start-Sleep -Seconds 1
    }

    if (-not $ready) {
        Write-Host "Timed out waiting for server readiness." -ForegroundColor Red
        if (Test-Path $stderrLog) { Get-Content $stderrLog -Tail 30 }
        exit 1
    }

    Write-Host "[OK] Server ready! Served model ID: $servedModelId" -ForegroundColor Green

    if (-not $SkipMiniEval) {
        Write-Host "`n[2/3] Running 24-question Mini Eval Set (run_eval.py)..." -ForegroundColor Cyan
        & uv run $EvalScript `
            --base-url "http://127.0.0.1:$Port/v1" `
            --model "qwen4-35b-a3b-iq4xs-rs17-mtp2-nothink" `
            --engine "rustingstrata-vulkan" `
            --temperature "0.2" `
            --max-tokens "1024" `
            --disable-thinking
        if ($LASTEXITCODE -ne 0) {
            Write-Host "[WARN] run_eval.py exited with code $LASTEXITCODE" -ForegroundColor Yellow
        }
    }

    Write-Host "`n[3/3] Running EleutherAI lm-evaluation-harness ($Task, fewshot=$NumFewshot, limit=$Limit)..." -ForegroundColor Cyan
    $env:OPENAI_API_KEY = "local"
    $env:HF_HUB_DISABLE_XET = "1"
    $env:HF_DATASETS_OFFLINE = "1"
    $env:NO_PROXY = "127.0.0.1,localhost"
    $env:no_proxy = "127.0.0.1,localhost"
    $env:NLTK_DATA = Join-Path $ExpDir ".venv-eval\nltk_data"
    $modelArgs = "model=$servedModelId,base_url=http://127.0.0.1:$Port/v1/chat/completions,num_concurrent=1,max_retries=3,tokenized_requests=False,eos_string=<|im_end|>"
    $t0 = Get-Date
    & $LmEvalExe run `
        --model local-chat-completions `
        --model_args $modelArgs `
        --tasks $Task `
        --num_fewshot $NumFewshot `
        --limit $Limit `
        --apply_chat_template `
        --output_path $lmEvalOut
    $lmRc = $LASTEXITCODE
    $elapsed = [math]::Round(((Get-Date) - $t0).TotalSeconds, 1)
    Write-Host "[DONE] lm-eval finished in ${elapsed}s (rc=$lmRc) | output: $lmEvalOut" -ForegroundColor Green
    if ($lmRc -ne 0) {
        exit $lmRc
    }
} finally {
    if ($proc -and -not $proc.HasExited) {
        Write-Host "Stopping RustingStrata server (PID $($proc.Id))..." -ForegroundColor Yellow
        Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 1
    }
}
