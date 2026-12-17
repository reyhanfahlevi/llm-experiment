<#
.SYNOPSIS
    Starts RustingStrata (Qwen4-35B-A3B on :8082) + Rust llm-router.exe (on :8000)
    with automatic on-the-fly VRAM Expert Profile switching and defensive command guardrail!

.DESCRIPTION
    Point your coding client / IDE / curl to http://127.0.0.1:8000/v1
    - Uses CUDA (sm_89, NVRTC 12.9) + MTP=2 + 64K KV q4 + AntiLoop by default
    - Automatically detects domain (coding-backend, coding-web, sre-devops, general-id, reasoning-arch)
    - Hot-reloads the matching Qwen4 .f32 VRAM expert profile via POST /api/load
    - Inspects LLM responses & tool_calls for dangerous commands (GUARDRAIL_MODE=block|warn|off)
#>

param(
    [ValidateSet("coding-backend", "coding-web", "sre-devops", "general-id", "reasoning-arch", "default")]
    [string]$InitialProfile = "default",

    [ValidateSet("balanced", "longctx", "longctx64")]
    [string]$Mode = "longctx64",

    [ValidateSet("cuda", "vulkan")]
    [string]$Backend = "cuda",

    [ValidateSet("block", "warn", "off")]
    [string]$GuardrailMode = "block",

    [int]$Mtp = 2,
    [int]$RouterPort = 8000,
    [int]$BackendPort = 8082,
    [switch]$Heretic,
    [switch]$AntiLoop = $true,
    [switch]$Lan
)

$ErrorActionPreference = "Stop"

$ProfilesDir = "D:\Project\llm-experiments\profiles\qwen4-35b-a3b"
$ActiveProfile = Join-Path $env:LOCALAPPDATA "rusting_strata\profile-qwen4exp-40x256-912.f32"
$BaseModelDir = "D:\Project\llm-experiments\models\Qwen4-35B-A3B-UD-IQ4_XS\UD-IQ4_XS"
$BaseModelFile = "Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"
$HereticModelDir = "D:\Project\llm-experiments\models\Qwen4-35B-A3B-Uncensored-Heretic-v3-UD-IQ4_XS"
$HereticModelFile = "Qwen4-35B-A3B-Uncensored-Heretic-v3-UD-IQ4_XS-00001-of-00002.gguf"
$MtpModelPath = "D:\Project\llm-experiments\models\Qwen4-35B-A3B-UD-IQ4_XS\mtp-Qwen4-35B-A3B-Q4_K_M.gguf"
$RsExe = Join-Path $env:LOCALAPPDATA "Programs\RustingStrata\rustingstrata.exe"
$RouterExe = "D:\Project\llm-experiments\router\target\release\llm-router.exe"

$ModelDir = if ($Heretic) { $HereticModelDir } else { $BaseModelDir }
$ModelFile = if ($Heretic) { $HereticModelFile } else { $BaseModelFile }
$ModelPath = Join-Path $ModelDir $ModelFile

if ($Backend -eq "cuda") {
    $nvrtcBin = "D:\Project\llm-experiments\tools\nvrtc\nvidia\cuda_nvrtc\bin"
    if (Test-Path $nvrtcBin) {
        $env:PATH = "$nvrtcBin;$env:PATH"
    }
}

Copy-Item (Join-Path $ProfilesDir "$InitialProfile.f32") $ActiveProfile -Force

$rsArgs = @(
    "serve",
    "--model", $ModelPath,
    "--mtp-model", $MtpModelPath,
    "--models-dir", $ModelDir,
    "--gpu",
    "--backend", $Backend,
    "--addr", "127.0.0.1:$BackendPort",
    "--vram-margin", "750",
    "--think", "false",
    "--spec-type", "ngram-map-k"
)

if ($Mtp -gt 0) {
    $rsArgs += @("--mtp", "$Mtp")
}

switch ($Mode) {
    "balanced" {
        $rsArgs += @("--ctx", "8192", "--kv", "q8")
    }
    "longctx" {
        $rsArgs += @("--ctx", "32768", "--kv", "q8")
    }
    "longctx64" {
        $rsArgs += @("--ctx", "65536", "--kv", "q4")
    }
}

if ($AntiLoop) {
    $rsArgs += @("--temp", "0.3", "--top-p", "0.85", "--top-k", "20", "--presence-penalty", "1.0", "--dry-multiplier", "0.8", "--force-sampling")
}

Write-Host "[1/2] Starting RustingStrata ($Backend, $Mode, mtp=$Mtp, profile=$InitialProfile) on 127.0.0.1:$BackendPort..." -ForegroundColor Cyan
$rsProc = Start-Process -FilePath $RsExe -ArgumentList $rsArgs -PassThru -NoNewWindow

try {
    $routerBind = if ($Lan) { "0.0.0.0:$RouterPort" } else { "127.0.0.1:$RouterPort" }
    $env:ROUTER_ADDR = $routerBind
    $env:FAST_BACKEND_URL = "http://127.0.0.1:$BackendPort"
    $env:HEAVY_BACKEND_URL = "http://127.0.0.1:$BackendPort"
    $env:EXPERT_PROFILES_DIR = $ProfilesDir
    $env:ACTIVE_EXPERT_PROFILE = $ActiveProfile
    $env:HEAVY_MODEL_FILE = $ModelFile
    $env:INITIAL_EXPERT_PROFILE = $InitialProfile
    $env:AUTO_SWITCH_PROFILE = "true"
    $env:GUARDRAIL_MODE = $GuardrailMode

    Write-Host "[2/2] Starting llm-router.exe on http://$routerBind (guardrail=$GuardrailMode, Ctrl+C to stop both)..." -ForegroundColor Green
    & $RouterExe
} finally {
    if ($rsProc -and -not $rsProc.HasExited) {
        Write-Host "Stopping RustingStrata (PID $($rsProc.Id))..." -ForegroundColor Yellow
        Stop-Process -Id $rsProc.Id -Force -ErrorAction SilentlyContinue
    }
}
