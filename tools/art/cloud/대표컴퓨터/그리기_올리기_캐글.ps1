# 대표 컴퓨터: 한 회차 주문 → 배정(캐글/집) → 캐글 몫 묶어 초안 릴리스(draw-data) → 캐글 그리기 시작 · 집 몫은 미술팀 요청으로
# 창 없이: 그리기_올리기_캐글.vbs <회차> [단계] [학습파일방식]   예) 그리기_올리기_캐글.vbs s01_본편배경판 완성
# 필요: 깃허브 명령줄 도구(gh) 로그인만. 캐글 열쇠는 깃허브 비밀값에만 있고 이 컴퓨터는 다루지 않음.
# 결과 받기: 그리기결과_받기_캐글.vbs (작업 스케줄러 30분마다) → D:\art_train\결과\<회차>\<단계>\
param([Parameter(Mandatory = $true)][string]$Round, [string]$Stage = "완성", [string]$Mode = "그대로", [int]$Threshold = 10)
$ErrorActionPreference = "Stop"
$Repo = "thecloudstay/jipjini-site"
$Art = "D:\art_train"
$Py = "C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe"
$Code = "D:\croll\코드"
$Kg = Join-Path (Split-Path $PSScriptRoot -Parent) "kaggle"
if (-not (Test-Path (Join-Path $Kg "draw_prepare.py"))) { $Kg = Join-Path $Code "cloud\kaggle" }
$Log = Join-Path $Art "결과\캐글_그리기기록.txt"
New-Item -ItemType Directory -Force -Path (Split-Path $Log) | Out-Null
function Say($m) { Add-Content -Path $Log -Value ("{0} [올리기] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m) -Encoding UTF8 }
$mutex = New-Object System.Threading.Mutex($false, "Global\jj_draw_kaggle_upload")
if (-not $mutex.WaitOne(0)) { Say "이미 올리는 중 — 건너뜀 $Round"; exit 0 }
try {
  if ($Round -notmatch '^[0-9A-Za-z가-힣_\-]{1,60}$') { throw "회차 이름 형식 오류: $Round" }
  if ($Stage -notin @("초안", "완성")) { throw "단계는 초안/완성" }
  if ($Mode -notin @("그대로", "우리것끔", "모두끔")) { throw "학습파일 방식 오류" }
  # 1) 이번 주 캐글 장부(학습과 함께 씀)를 저장소에서 읽어 배정
  $ledger = Join-Path $env:TEMP "jj_kaggle_ledger.json"
  $b64 = gh api "repos/$Repo/contents/tools/art/cloud/캐글_사용기록.json" --jq .content 2>$null
  if ($LASTEXITCODE -eq 0 -and $b64) { [IO.File]::WriteAllBytes($ledger, [Convert]::FromBase64String(($b64 -join ""))) } else { Remove-Item $ledger -ErrorAction SilentlyContinue }
  & $Py -u (Join-Path $Kg "draw_assign.py") $Round --단계 $Stage --art $Art --문턱 $Threshold --장부 $ledger 2>&1 | ForEach-Object { Say $_ }
  if ($LASTEXITCODE -ne 0) { throw "배정 실패" }
  $plan = Get-Content (Join-Path $Art "주문\${Round}_배정.json") -Raw -Encoding UTF8 | ConvertFrom-Json
  # 2) 집 몫 → 미술팀 요청(큐원 주문은 원래 대본으로 돌리므로 요청하지 않음)
  $homeWhy = ($plan.까닭 | ConvertTo-Json -Compress)
  if ($plan.집.Count -gt 0 -and $homeWhy -notmatch "큐원") {
    $req = Join-Path $Art "요청\집그리기_$Round.json"
    $j = @{ "작업" = "실행"; "파일" = "집그리기"; "인자" = @($Round, $Stage) } | ConvertTo-Json
    [IO.File]::WriteAllText($req, $j, (New-Object Text.UTF8Encoding $false))   # 요청 처리기는 BOM 없는 UTF-8 만 읽음
    Say "집 몫 $($plan.집.Count)장 → 요청 $req"
  }
  if ($plan.캐글.Count -eq 0) { Say "캐글 몫 없음 — $Round"; exit 0 }
  # 3) 캐글 몫 묶기(이미 그린 장은 빠짐)
  $tag = "draw_" + (Get-Date -Format "yyyyMMdd_HHmmss")
  $zip = Join-Path $env:TEMP "$tag.zip"
  $ids = Join-Path $Art "주문\${Round}_캐글ids.txt"
  $argv = @((Join-Path $Kg "draw_prepare.py"), "묶기", "--회차", $Round, "--art", $Art, "--code", $Code, "--단계", $Stage, "--out", $zip)
  if ((Get-Content $ids -Raw -Encoding UTF8).Trim() -ne "전체") { $argv += @("--ids", $ids) }
  & $Py -u @argv 2>&1 | ForEach-Object { Say $_ }
  if ($LASTEXITCODE -eq 3) { Say "그릴 장 없음 — $Round"; exit 0 }
  if ($LASTEXITCODE -ne 0) { throw "묶기 실패" }
  gh release view draw-data -R $Repo *> $null
  if ($LASTEXITCODE -ne 0) { gh release create draw-data -R $Repo --draft --title "캐글 그리기 묶음(초안, 비공개)" --notes "대표 컴퓨터가 올리는 그리기 주문·조건 그림 묶음" | Out-Null }
  gh release upload draw-data $zip -R $Repo --clobber
  if ($LASTEXITCODE -ne 0) { throw "묶음 올리기 실패" }
  # 4) 우리 학습 파일 새 판이 올라가 있으면 이번 실행에서 캐글 데이터셋으로 넘김
  $flag = Join-Path $Art "학습\캐글_학습파일_새판.txt"
  $up = if (Test-Path $flag) { "1" } else { "0" }
  gh workflow run draw-kaggle.yml -R $Repo -f bundle=$tag -f max_minutes=$($plan.최대분) -f lora_mode=$Mode -f lora_upload=$up
  if ($LASTEXITCODE -ne 0) { throw "캐글 그리기 시작 실패" }
  if ($up -eq "1") { Remove-Item $flag -Force }
  @{ "묶음" = $tag; "회차" = $Round; "단계" = $Stage; "장수" = $plan.캐글.Count; "예상시간" = $plan.예상시간; "최대분" = $plan.최대분; "때" = (Get-Date -Format "yyyy-MM-dd HH:mm") } |
    ConvertTo-Json | Set-Content -Path (Join-Path $Art "결과\캐글_진행_$Round.json") -Encoding UTF8
  Say "캐글 시작 요청: $Round $($plan.캐글.Count)장 · 묶음 $tag · 최대 $($plan.최대분)분 · 학습 파일 $Mode · 학습 파일 올림 $up"
  Remove-Item $zip -Force
} catch { Say "오류: $_"; exit 1 } finally { $mutex.ReleaseMutex() }
