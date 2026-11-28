@echo off
rem GBT-MonitorLoop task wrapper (Commander repo, 2026-11-27 v2)
rem v2 hardening: pin cwd, redirect output to a log file so a silently
rem dying resident loop is no longer invisible; delete a stale lock whose
rem pid is provably dead before launching (belt-and-braces with the
rem in-process _alive check in monitor-loop.py).
cd /d "C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander"
if exist "state\monitor-loop.lock" (
  powershell -NoProfile -Command "try { $l = Get-Content 'state\monitor-loop.lock' | ConvertFrom-Json; $p = Get-Process -Id $l.pid -ErrorAction Stop; } catch { Remove-Item 'state\monitor-loop.lock' -Force -ErrorAction SilentlyContinue }"
)
"C:\Python312\python.exe" "C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander\tools\codex-scripts\monitor-loop.py" --interval 300 >> "state\monitor-loop-run.log" 2>&1
