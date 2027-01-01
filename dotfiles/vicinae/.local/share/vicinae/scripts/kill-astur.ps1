# @vicinae.schemaVersion 1
# @vicinae.title Kill Astur
# @vicinae.mode compact
# @vicinae.keywords ["astur", "kill", "stop", "wm"]

$processName = "astur-windows-x64"
$processes = @(Get-Process -Name $processName -ErrorAction SilentlyContinue)

if ($processes.Count -eq 0) {
    Write-Output "Astur is not running"
    exit 0
}

$sentClose = $false
foreach ($proc in $processes) {
    & taskkill.exe /PID $proc.Id *> $null
    if ($LASTEXITCODE -eq 0) {
        $sentClose = $true
    }
}

if ($sentClose) {
    $deadline = (Get-Date).AddSeconds(2)
    while ((Get-Date) -lt $deadline) {
        $remaining = @(Get-Process -Name $processName -ErrorAction SilentlyContinue)
        if ($remaining.Count -eq 0) {
            Write-Output "Stopped Astur"
            exit 0
        }
        Start-Sleep -Milliseconds 100
    }
}

$remaining = @(Get-Process -Name $processName -ErrorAction SilentlyContinue)
if ($remaining.Count -gt 0) {
    $remaining | Stop-Process -Force -ErrorAction Stop
    Write-Output "Killed Astur"
} else {
    Write-Output "Stopped Astur"
}
exit 0
