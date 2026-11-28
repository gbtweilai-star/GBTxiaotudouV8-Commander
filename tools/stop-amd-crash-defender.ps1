# Stop AMD Crash Defender (amdfendr.sys) to stop repeated 0x50 BSOD.
# ASCII-only on purpose: Windows PowerShell 5.1 reads .ps1 as GBK when no BOM,
# so any non-ASCII text breaks parsing. Run this in an ELEVATED PowerShell.
$ErrorActionPreference = 'Stop'
$svc = 'AMD Crash Defender Service'

Write-Output '=== BEFORE ==='
$s = Get-Service -Name $svc -ErrorAction SilentlyContinue
if (-not $s) { Write-Output "Service not found: $svc (already disabled or not installed)"; exit 0 }
$s | Select-Object Name, Status, StartType | Format-List

Write-Output '=== APPLY ==='
if ($s.Status -eq 'Running') {
    Stop-Service -Name $svc -Force
    Write-Output "Stopped: $svc"
}
Set-Service -Name $svc -StartupType Disabled
Write-Output "StartupType=Disabled: $svc"

Write-Output '=== AFTER (readback) ==='
Get-Service -Name $svc | Select-Object Name, Status, StartType | Format-List
$drv = 'C:\Windows\System32\drivers\amdfendr.sys'
if (Test-Path $drv) { Write-Output "Driver file kept (recoverable): $drv" }

Write-Output '=== ROLLBACK (if needed) ==='
Write-Output ("Set-Service '" + $svc + "' -StartupType Automatic; Start-Service '" + $svc + "'")
