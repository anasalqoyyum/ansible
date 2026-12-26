# @vicinae.schemaVersion 1
# @vicinae.title Kill WSL
# @vicinae.mode compact
# @vicinae.icon terminal
# @vicinae.keywords ["wsl", "shutdown", "kill"]
# @vicinae.exec ["pwsh", "-NoProfile", "-File"]

wsl --shutdown
Write-Output "WSL shut down"
