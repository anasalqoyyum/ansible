# @vicinae.schemaVersion 1
# @vicinae.title Run Astur
# @vicinae.mode compact
# @vicinae.keywords ["astur", "run", "start", "launch", "wm"]

$asturPath = "C:\tools\astur\astur-windows-x64.exe"
$processName = "astur-windows-x64"

if (-not (Test-Path -LiteralPath $asturPath)) {
    Write-Error "Astur executable not found at $asturPath"
    exit 1
}

if (Get-Process -Name $processName -ErrorAction SilentlyContinue) {
    Write-Output "Astur is already running"
    exit 0
}

Start-Process -FilePath $asturPath -WorkingDirectory (Split-Path -LiteralPath $asturPath -Parent) -ErrorAction Stop
Write-Output "Started Astur"
exit 0
