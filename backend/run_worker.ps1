param([switch]$NoKill)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$py = Join-Path $PSScriptRoot "..\venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    $py = Join-Path $PSScriptRoot "..\my_venv\Scripts\python.exe"
}
$log = Join-Path $PSScriptRoot "worker.log"
$err = Join-Path $PSScriptRoot "worker.err.log"

$celedy = Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match "celery.*app.workers.celery_app" }
if ($celedy) {
    if ($NoKill) {
        Write-Output "Celery worker already running (PIDs: $($celedy.ProcessId -join ', ')). Use -NoKill to leave it."
        exit 0
    }
    @($celedy) | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 2
    Write-Output "Stopped existing celery worker(s)."
}

# Concurrency kept low on purpose: the free-tier Groq account rate-limits when
# many generations run in parallel, which is a big source of the long
# generation times. The solo pool is required on Windows — prefork crashes with
# "WinError 6: The handle is invalid".
Start-Process $py -ArgumentList '-m', 'celery', '-A', 'app.workers.celery_app.celery_app', 'worker', '--loglevel=info', '--pool=solo' `
    -WorkingDirectory $PSScriptRoot -WindowStyle Hidden `
    -RedirectStandardOutput $log -RedirectStandardError $err

Start-Sleep -Seconds 12
if (Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match "celery.*app.workers.celery_app" }) {
    Write-Output "Celery worker started (concurrency=2). Logs: $log / $err"
} else {
    Write-Output "Worker failed to start. See $err"
    if (Test-Path $err) { Get-Content $err -Tail 30 }
}