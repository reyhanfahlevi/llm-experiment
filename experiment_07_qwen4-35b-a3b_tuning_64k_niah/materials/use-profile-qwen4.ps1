<#
.SYNOPSIS
    Switch RustingStrata VRAM expert routing profile (.f32) for Qwen4-35B-A3B-UD-IQ4_XS
    and optionally launch `rustingstrata serve` with your chosen daily preset.

.EXAMPLE
    .\use-profile-qwen4.ps1 -List
    .\use-profile-qwen4.ps1 -Profile coding-backend -Open
    .\use-profile-qwen4.ps1 -Profile coding-web -Mode refactor
    .\use-profile-qwen4.ps1 -Profile general-id -ApplyOnly
#>

param(
    [ValidateSet("coding-backend", "coding-web", "sre-devops", "general-id", "reasoning-arch", "default")]
    [string]$Profile = "coding-backend",

    [ValidateSet("balanced", "refactor", "longctx", "longctx64", "longctx128")]
    [string]$Mode = "balanced",

    [ValidateSet("vulkan", "cuda")]
    [string]$Backend = "vulkan",

    [int]$Mtp = 0,
    [int]$Port = 8080,
    [string]$BindHost = "127.0.0.1",
    [string]$AllowedHosts = "",
    [string]$Lora = "",
    [switch]$Heretic,
    [switch]$AntiLoop,
    [switch]$Lan,
    [switch]$Open,
    [switch]$ApplyOnly,
    [switch]$List
)

$ErrorActionPreference = "Stop"

$ProfilesDir = "D:\Project\llm-experiments\profiles\qwen4-35b-a3b"
$ActiveProfile = Join-Path $env:LOCALAPPDATA "rusting_strata\profile-qwen4exp-40x256-912.f32"
$ModelPath = "D:\Project\llm-experiments\models\Qwen4-35B-A3B-UD-IQ4_XS\UD-IQ4_XS\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"
$HereticModelPath = "D:\Project\llm-experiments\models\Qwen4-35B-A3B-Uncensored-Heretic-v3-UD-IQ4_XS\Qwen4-35B-A3B-Uncensored-Heretic-v3-UD-IQ4_XS-00001-of-00002.gguf"
$MtpModelPath = "D:\Project\llm-experiments\models\Qwen4-35B-A3B-UD-IQ4_XS\mtp-Qwen4-35B-A3B-Q4_K_M.gguf"
$RsExe = Join-Path $env:LOCALAPPDATA "Programs\RustingStrata\rustingstrata.exe"

if ($List) {
    Write-Host "`nAvailable Qwen4-35B-A3B Expert Profiles:" -ForegroundColor Cyan
    Get-ChildItem $ProfilesDir -Filter "*.f32" | Sort-Object Name | ForEach-Object {
        $name = $_.BaseName
        Write-Host ("  - {0,-16} ({1} bytes)" -f $name, $_.Length)
    }
    Write-Host "`nModes: balanced (default: kv=q8, ngram-map-k) | refactor (kv=q4, fast-cpu, suffix) | longctx (ctx=32768, kv=q8)`n"
    exit 0
}

$SourceProfile = Join-Path $ProfilesDir "$Profile.f32"
if (-not (Test-Path $SourceProfile)) {
    throw "Profile not found: $SourceProfile"
}

Copy-Item -Path $SourceProfile -Destination $ActiveProfile -Force
Write-Host "[OK] Active Qwen4 VRAM expert profile set to: $Profile ($SourceProfile)" -ForegroundColor Green

if ($ApplyOnly) {
    exit 0
}

if ($Lan) {
    $BindHost = "0.0.0.0"
    if (-not $AllowedHosts) {
        $lanHosts = @($env:COMPUTERNAME, "$($env:COMPUTERNAME).local")
        try {
            $ips = [System.Net.Dns]::GetHostAddresses([System.Net.Dns]::GetHostName()) |
                Where-Object { $_.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetwork -and $_.IPAddressToString -notlike "127.*" } |
                ForEach-Object { $_.IPAddressToString }
            $lanHosts += $ips
        } catch {}
        $AllowedHosts = ($lanHosts | Select-Object -Unique) -join ","
    }
}

$SelectedModelPath = if ($Heretic) { $HereticModelPath } else { $ModelPath }

if ($Backend -eq "cuda") {
    $nvrtcBin = "D:\Project\llm-experiments\tools\nvrtc\nvidia\cuda_nvrtc\bin"
    if (Test-Path $nvrtcBin) {
        $env:PATH = "$nvrtcBin;$env:PATH"
    }
}

$argsList = @(
    "serve",
    "--model", $SelectedModelPath,
    "--mtp-model", $MtpModelPath,
    "--gpu",
    "--backend", $Backend,
    "--addr", "${BindHost}:$Port",
    "--vram-margin", "750",
    "--think", "false"
)

if ($AllowedHosts) {
    $argsList += @("--allowed-hosts", $AllowedHosts)
}

if ($Lora) {
    $argsList += @("--lora", $Lora)
}

if ($Mtp -gt 0) {
    $argsList += @("--mtp", "$Mtp")
}

if ($AntiLoop) {
    $argsList += @("--temp", "0.3", "--top-p", "0.85", "--top-k", "20", "--presence-penalty", "1.0", "--dry-multiplier", "0.8", "--force-sampling")
}

switch ($Mode) {
    "balanced" {
        $argsList += @("--ctx", "8192", "--kv", "q8", "--spec-type", "ngram-map-k")
    }
    "refactor" {
        $argsList += @("--ctx", "8192", "--kv", "q4", "--fast-cpu", "--spec-type", "suffix", "--spec-draft-n-max", "16")
    }
    "longctx" {
        $argsList += @("--ctx", "32768", "--kv", "q8", "--spec-type", "ngram-map-k")
    }
    "longctx64" {
        $argsList += @("--ctx", "65536", "--kv", "q4", "--spec-type", "ngram-map-k")
    }
    "longctx128" {
        $argsList += @("--ctx", "131072", "--kv", "q4", "--spec-type", "ngram-map-k")
    }
}

if ($Open) {
    $argsList += "--open"
}

Write-Host "[RUN] rustingstrata $($argsList -join ' ')" -ForegroundColor Cyan
& $RsExe @argsList
