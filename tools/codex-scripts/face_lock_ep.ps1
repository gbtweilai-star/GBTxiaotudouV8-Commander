# 宿主贴脸循环：读 direct_ep_keyframes.py 产出的 face_pending.json，
# 逐个调 .venv_face 的 face_lock.py（必须由 pwsh 直接调，不能由 python 脚本 subprocess 起——沙箱会拦孙进程）
param(
  [Parameter(Mandatory = $true)][int]$Ep
)

$root = "C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander"
$epdir = Join-Path $root ("state\ep_keyframes\ep{0:D2}" -f $Ep)
$pendingFile = Join-Path $epdir "face_pending.json"
$py = "C:\Users\ADMIN\Desktop\九道神龙诀\.venv_face\Scripts\python.exe"
$sc = Join-Path $root "tools\codex-scripts\face_lock.py"
$akiInput = "C:\Users\ADMIN\Desktop\ComfyUI-aki\ComfyUI-aki-v3.2\ComfyUI\input"

if (-not (Test-Path $pendingFile)) { Write-Host "没有待贴脸清单: $pendingFile"; exit 1 }
$pending = Get-Content $pendingFile -Raw -Encoding UTF8 | ConvertFrom-Json
Write-Host "待贴脸 $($pending.Count) 个"

$results = @()
$i = 0
foreach ($p in $pending) {
  $i++
  $base = $p.base
  $final = $p.final
  $anchor = $p.anchor
  $face = Join-Path $akiInput $anchor
  Write-Host "[$i/$($pending.Count)] cut $($p.cut) $(Split-Path $base -Leaf)" -NoNewline

  if (-not (Test-Path $base)) { Write-Host "  底图缺" ; $results += [pscustomobject]@{cut=$p.cut; ok=$false; why="no_base"}; continue }
  if (-not (Test-Path $face)) { Write-Host "  锚脸缺" ; $results += [pscustomobject]@{cut=$p.cut; ok=$false; why="no_anchor"}; continue }

  $out = & $py $sc --base $base --face $face --out $final --json 2>&1 | Select-String -Pattern '^\{' | Select-Object -Last 1
  if (-not $out) { Write-Host "  无回执" ; $results += [pscustomobject]@{cut=$p.cut; ok=$false; why="no_json"}; continue }

  try { $j = $out.ToString() | ConvertFrom-Json } catch { Write-Host "  解析失败" ; $results += [pscustomobject]@{cut=$p.cut; ok=$false; why="parse"}; continue }

  # 沙箱会把产物写到 temp，这里搬回目标
  if ($j.out -and $j.out -ne $final -and (Test-Path $j.out)) {
    try { Copy-Item $j.out $final -Force } catch {}
  }
  $cosTxt = if ($j.cos) { [math]::Round($j.cos, 4) } else { "none" }
  Write-Host "  ok=$($j.ok) cos=$cosTxt"
  $results += [pscustomobject]@{cut=$p.cut; ok=$j.ok; cos=$j.cos; final=$final; staged=$j.staged}
}

$report = Join-Path $epdir "face_report.json"
$results | ConvertTo-Json -Depth 4 | Set-Content $report -Encoding UTF8
$good = $results | Where-Object { $_.ok }
Write-Host ""
Write-Host "=== 贴脸完成 $($good.Count)/$($results.Count) -> $report ==="
$coss = $good | Where-Object { $_.cos } | ForEach-Object { [double]$_.cos }
if ($coss.Count -gt 0) {
  $min = ($coss | Measure-Object -Minimum).Minimum
  $max = ($coss | Measure-Object -Maximum).Maximum
  Write-Host ("cos 区间 {0:N4} ~ {1:N4} ；波动 {2:N4}" -f $min, $max, ($max - $min))
}
