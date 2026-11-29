@echo off
set "SHARPCAPTURE_CLOSE_ROOT=%~dp0"
powershell.exe -NoProfile -Command "$root=[IO.Path]::GetFullPath($env:SHARPCAPTURE_CLOSE_ROOT); Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($root,[StringComparison]::OrdinalIgnoreCase) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
echo SharpCapture processes in this folder have been closed.
pause
