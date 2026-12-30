# @vicinae.schemaVersion 1
# @vicinae.title Kill WSL
# @vicinae.mode compact
# @vicinae.keywords ["wsl", "shutdown", "kill"]

Start-Process wsl.exe -ArgumentList "--shutdown" -WindowStyle Hidden -ErrorAction Stop
Write-Output "Shutting down WSL"
