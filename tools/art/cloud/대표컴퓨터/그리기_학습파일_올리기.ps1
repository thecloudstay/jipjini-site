# 대표 컴퓨터(가장 먼저 한 번, 학습 파일을 새로 채택할 때마다): 캐글 그림이 대표 컴퓨터와 같게 — 「올릴 파일 목록」을 만들고
# 대표 컴퓨터에만 있는 우리 학습 파일(.safetensors)을 초안 릴리스 draw-lora/lora.zip 으로 올림. 다음 캐글 그리기 때 비공개 데이터셋 jj-draw-lora 로 넘어감.
# 창 없이: 그리기_학습파일_올리기.vbs     목록: D:\art_train\결과\캐글_올릴파일\올릴파일목록.txt (경로·크기·받는 곳·허가)
# 공개 모델(바탕 모델·유니온·참고 어댑터·공개 학습 파일)은 올리지 않음 — 캐글이 공개 주소에서 직접 받고, 지문(sha256)으로 대표 컴퓨터 파일과 같은지 대조.
$ErrorActionPreference = "Stop"
$Repo = "thecloudstay/jipjini-site"
$Art = "D:\art_train"
$Py = "C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe"
$Comfy = "C:\comfy\ComfyUI_windows_portable\ComfyUI"
$Code = "D:\croll\코드"
$Kg = Join-Path (Split-Path $PSScriptRoot -Parent) "kaggle"
if (-not (Test-Path (Join-Path $Kg "draw_prepare.py"))) { $Kg = Join-Path $Code "cloud\kaggle" }
$Out = Join-Path $Art "결과\캐글_올릴파일"
$Log = Join-Path $Art "결과\캐글_그리기기록.txt"
New-Item -ItemType Directory -Force -Path $Out | Out-Null
function Say($m) { Add-Content -Path $Log -Value ("{0} [학습파일] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m) -Encoding UTF8 }
$mutex = New-Object System.Threading.Mutex($false, "Global\jj_draw_kaggle_lora")
if (-not $mutex.WaitOne(0)) { exit 0 }
try {
  & $Py -u (Join-Path $Kg "draw_prepare.py") "올릴목록" --art $Art --comfy $Comfy --code $Code --out $Out --지문 2>&1 | ForEach-Object { Say $_ }
  if ($LASTEXITCODE -ne 0) { throw "목록 만들기 실패" }
  $z = Join-Path $Out "lora.zip"
  if (-not (Test-Path $z)) { Say "올릴 우리 학습 파일 없음(목록만 만듦)"; exit 0 }
  gh release view draw-lora -R $Repo *> $null
  if ($LASTEXITCODE -ne 0) { gh release create draw-lora -R $Repo --draft --title "캐글 그리기용 우리 학습 파일(초안, 비공개)" --notes "대표 컴퓨터에만 있는 우리 학습 파일 + 지문" | Out-Null }
  gh release upload draw-lora $z -R $Repo --clobber
  if ($LASTEXITCODE -ne 0) { throw "올리기 실패" }
  Set-Content -Path (Join-Path $Art "학습\캐글_학습파일_새판.txt") -Value (Get-Date -Format "yyyy-MM-dd HH:mm") -Encoding UTF8
  Say "우리 학습 파일 올림 $([math]::Round((Get-Item $z).Length/1MB))MB — 다음 캐글 그리기 때 데이터셋으로 넘어감"
  Remove-Item $z -Force
} catch { Say "오류: $_"; exit 1 } finally { $mutex.ReleaseMutex() }
