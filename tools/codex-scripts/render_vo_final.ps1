# 独立渲染脚本：旁白版 + 音频标准化（脱离会话，防中断）
$ErrorActionPreference = "Stop"
$proj = "C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander\state\openfilm_ep01"
$nj = "C:\Users\ADMIN\.dsh\dsh-runtimes\dsh-next-primary-runtime\dependencies\node\bin\node.exe"
$bin = "C:\Users\ADMIN\AppData\Local\Programs\OpenFilm\resources\app.asar.unpacked\node_modules\openfilm\bin\openfilm.mjs"
$log = "$proj\render_vo.log"
$done = "$proj\DONE_VO.flag"
$raw = "$proj\openfilm_ep01.mp4"
$graded = "$proj\EP1_VO_graded.mp4"
$final = "$proj\EP1_VO_FINAL.mp4"
$desktop = "C:\Users\ADMIN\Desktop\九道神龙诀_EP1_清晰脸版.mp4"
function W($m){ "$((Get-Date).ToString('HH:mm:ss')) $m" | Tee-Object -FilePath $log -Append }
try {
  Remove-Item $done,$log -Force -ErrorAction SilentlyContinue
  Set-Location $proj
  W "=== 1) 渲染带旁白时间线（9旁白+38音效）==="
  $r = & $nj $bin render 2>&1
  $r | Select-Object -Last 4 | ForEach-Object{ W $_ }
  if(-not (Test-Path $raw)){ throw "render 未产出" }
  W "渲染完成 $([math]::Round((Get-Item $raw).Length/1MB,2))MB"

  W "=== 2) 胶片质感 + 音频 loudnorm 到 -14 LUFS（消除削波）==="
  & ffmpeg -y -i $raw `
    -vf "unsharp=5:5:0.45:5:5:0.0,eq=contrast=1.05:saturation=1.03:gamma=0.99,noise=alls=5:allf=t+u" `
    -c:v libx264 -profile:v main -level 4.2 -pix_fmt yuv420p -bf 0 `
    -x264-params "colorprim=bt709:transfer=bt709:colormatrix=bt709:range=tv" -crf 23 `
    -af "loudnorm=I=-14:TP=-1.5:LRA=11" -c:a aac -b:a 192k -ar 48000 -ac 2 `
    -movflags +faststart $final 2>&1 | Select-Object -Last 2 | ForEach-Object{ W $_ }
  if(-not (Test-Path $final)){ throw "质感版未产出" }
  W "成品 $([math]::Round((Get-Item $final).Length/1MB,2))MB"

  W "=== 3) 三检 ==="
  $probe = & ffprobe -v error -select_streams v:0 -show_entries stream=width,height,color_range,color_space -of default=noprint_wrappers=1 $final 2>&1
  $probe | ForEach-Object{ W "probe: $_" }
  & ffmpeg -v error -i $final -f null - 2>&1 | ForEach-Object{ W "decode-err: $_" }
  $lu = & ffmpeg -i $final -af ebur128=peak=true -f null - 2>&1 | Select-String "I:|Peak:" | Select-Object -Last 2
  $lu | ForEach-Object{ W "loudness: $($_.Line.Trim())" }

  Copy-Item $final $desktop -Force
  W "=== 已交付: $desktop ==="
  "OK $((Get-Date).ToString('o'))" | Set-Content $done -Encoding UTF8
} catch {
  W "ERROR: $($_.Exception.Message)"
  "FAIL $((Get-Date).ToString('o')) $($_.Exception.Message)" | Set-Content $done -Encoding UTF8
}
