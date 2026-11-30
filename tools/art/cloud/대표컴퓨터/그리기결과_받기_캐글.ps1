# 대표 컴퓨터: 끝난 캐글 그리기(초안 릴리스 draw-jjdraw_*)를 D:\art_train\결과\<회차>\<단계>\ 로 받음 (창 없이: 그리기결과_받기_캐글.vbs)
# 작업 스케줄러 30분마다. 이미 받은 것은 건너뜀(D:\art_train\결과\_캐글받음\<태그>.txt).
# 시간 한도로 못 그린 장이 있으면 같은 회차를 다시 올림(그리기_올리기_캐글.ps1 이 이미 그린 장을 빼고 이어 그림).
$ErrorActionPreference = "Continue"
$Repo = "thecloudstay/jipjini-site"
$Art = "D:\art_train"
$Py = "C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe"
$Kg = Join-Path (Split-Path $PSScriptRoot -Parent) "kaggle"
if (-not (Test-Path (Join-Path $Kg "draw_prepare.py"))) { $Kg = "D:\croll\코드\cloud\kaggle" }
$Mark = Join-Path $Art "결과\_캐글받음"
$Log = Join-Path $Art "결과\캐글_그리기기록.txt"
New-Item -ItemType Directory -Force -Path $Mark | Out-Null
function Say($m) { Add-Content -Path $Log -Value ("{0} [받기] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m) -Encoding UTF8 }
$mutex = New-Object System.Threading.Mutex($false, "Global\jj_draw_kaggle_fetch")
if (-not $mutex.WaitOne(0)) { exit 0 }
try {
  $rels = gh api "repos/$Repo/releases?per_page=50" | ConvertFrom-Json
  foreach ($r in $rels) {
    if ($r.tag_name -notlike "draw-jjdraw_*") { continue }
    if (Test-Path (Join-Path $Mark "$($r.tag_name).txt")) { continue }
    $tmp = Join-Path $env:TEMP $r.tag_name
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    foreach ($a in $r.assets) {   # 초안 릴리스는 자산 번호로 받음
      Start-Process -FilePath "gh" -ArgumentList @("api", "-H", "Accept: application/octet-stream", "repos/$Repo/releases/assets/$($a.id)") `
        -RedirectStandardOutput (Join-Path $tmp $a.name) -NoNewWindow -Wait
    }
    $z = Join-Path $tmp "result.zip"; $s = Join-Path $tmp "summary.json"
    if (-not (Test-Path $z)) { Say "결과 압축 없음: $($r.tag_name)"; continue }
    & $Py -u (Join-Path $Kg "draw_prepare.py") "풀기" --zip $z --요약 $s --art $Art 2>&1 | ForEach-Object { Say $_ }
    if ($LASTEXITCODE -ne 0) { Say "풀기 실패: $($r.tag_name)"; continue }
    Set-Content -Path (Join-Path $Mark "$($r.tag_name).txt") -Value (Get-Date -Format "yyyy-MM-dd HH:mm") -Encoding UTF8
    $sum = Get-Content $s -Raw -Encoding UTF8 | ConvertFrom-Json
    Say "받음 $($r.tag_name): $($sum.회차) $($sum.그린장수)/$($sum.주문장수)장 · 장당 $($sum.장당초_평균)초 · 시간당 $($sum.시간당장수)장 · 빠진 학습 파일 $($sum.빠진학습파일 -join ',')"
    if ($sum.state -eq "시간한도로끊김" -and $sum.못그림.Count -gt 0) {
      Say "못 그린 $($sum.못그림.Count)장 — 같은 회차 다시 올림"
      & powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File (Join-Path $PSScriptRoot "그리기_올리기_캐글.ps1") -Round $sum.회차 -Stage $sum.단계
    }
    Remove-Item $tmp -Recurse -Force
  }
} finally { $mutex.ReleaseMutex() }
