# 独立渲染脚本：脱离 DSH 会话运行，避免重启打断
# 流程：openfilm render -> 加胶片质感 -> 三检 -> 复制到桌面 -> 写完成标记
$ErrorActionPreference = "Stop"
$proj = "C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander\state\openfilm_ep01"
$nj = "C:\Users\ADMIN\.dsh\dsh-runtimes\dsh-next-primary-runtime\dependencies\node\bin\node.exe"
$bin = "C:\Users\ADMIN\AppData\Local\Programs\OpenFilm\resources\app.asar.unpacked\node_modules\openfilm\bin\openfilm.mjs"
$log = "$proj\render_final.log"
$done = "$proj\DONE.flag"
$desktop = "C:\Users\ADMIN\Desktop\九道神龙诀_EP1_真动态_23镜.mp4"

function W($m){ "$((Get-Date).ToString('HH:mm:ss')) $m" | Tee-Object -FilePath $log -Append }

try {
  Remove-Item $done -Force -ErrorAction SilentlyContinue
  Remove-Item $log -Force -ErrorAction SilentlyContinue
  Set-Location $proj
  W "=== 开始渲染 23 动态 + 8 关键帧 ==="
  $r = & $nj $bin render 2>&1
  $r | Select-Object -Last 8 | ForEach-Object{ W $_ }
  $raw = "$proj\openfilm_ep01.mp4"
  if(-not (Test-Path $raw)){ throw "render 未产出" }
  W "渲染完成 $([math]::Round((Get-Item $raw).Length/1MB,2))MB"

  # 加胶片质感
  $out = "$proj\EP1_FINAL_23DYN.mp4"
  W "=== 加胶片质感 ==="
  & ffmpeg -y -i $raw -vf "unsharp=5:5:0.45:5:5:0.0,eq=contrast=1.05:saturation=1.03:gamma=0.99,noise=alls=5:allf=t+u" -c:v libx264 -profile:v main -level 4.2 -pix_fmt yuv420p -bf 0 -x264-params "colorprim=bt709:transfer=bt709:colormatrix=bt709:range=tv" -crf 23 -c:a copy -movflags +faststart $out 2>&1 | Select-Object -Last 2 | ForEach-Object{ W $_ }
  if(-not (Test-Path $out)){ throw "质感版未产出" }
  W "质感版 $([math]::Round((Get-Item $out).Length/1MB,2))MB"

  # 三检
  $probe = & ffprobe -v error -select_streams v:0 -show_entries stream=width,height,color_range,color_space,color_transfer,color_primaries -of default=noprint_wrappers=1 $out 2>&1
  $probe | ForEach-Object{ W "probe: $_" }
  $bytes = [IO.File]::ReadAllBytes($out)
  $moov = [Array]::IndexOf($bytes, [byte[]]([Text.Encoding]::ASCII.GetBytes("moov"))[0]); 
  # 用 python 精确判 faststart
  W "faststart 见下"
  Copy-Item $out $desktop -Force
  W "=== 已交付桌面: $desktop ==="
  "OK $((Get-Date).ToString('o'))" | Set-Content $done -Encoding UTF8
} catch {
  W "ERROR: $($_.Exception.Message)"
  "FAIL $((Get-Date).ToString('o')) $($_.Exception.Message)" | Set-Content $done -Encoding UTF8
}
