# 대표 컴퓨터: 우리가 만든 그림 폴더 → 저장소 초안 릴리스(lora-data) → 캐글 학습 시작  (창 없이: 학습_올리기_캐글.vbs 로 부름)
# 예) 학습_올리기_캐글.vbs props                    → D:\art_train\클라우드자료\props (소품+동물)
#     학습_올리기_캐글.vbs props+bg+chars+illust     → 네 묶음을 한 번의 캐글 실행에서 카드 두 장에 나눠 동시에(2개씩 두 판)
#     학습_올리기_캐글.vbs bg 1200                   → 배경, 걸음 1200 (걸음을 안 주면 묶음별 기본)
#     학습_올리기_캐글.vbs test                      → 연결 시험(가짜 5장·20걸음, 자료 안 올림)
#     학습_올리기_캐글.vbs test+test+test+test 0 2   → 동시 실측 시험(카드당 2개, 가벼운 설정) — 최대 메모리가 기록에 찍힘
# 올리는 폴더는 D:\art_train\클라우드자료\<묶음> (props·bg·chars·illust)으로 고정. 이 폴더에는 우리가 생성한 그림과 설명 글만 둔다.
# 수집 참고·연구 전용 자료는 넣지 말 것 — 이름에 수집·참고·연구 표시가 있으면 거절(깃허브 쪽 prepare.py 도 한 번 더 거절).
# 필요: 깃허브 명령줄 도구(gh) 로그인만. 캐글 열쇠는 깃허브 비밀값에만 있고 이 컴퓨터는 다루지 않음.
# 결과 받기는 모달과 같은 학습결과_받기.vbs(초안 릴리스 lora-jjprop_* → D:\art_train\학습\)를 그대로 씀.
param([string]$Bundle = "test", [int]$Steps = 0, [int]$PerGpu = 1)
$ErrorActionPreference = "Stop"
$Repo = "thecloudstay/jipjini-site"
$Log = "D:\art_train\학습\클라우드_기록.txt"
New-Item -ItemType Directory -Force -Path (Split-Path $Log) | Out-Null
function Say($m) { Add-Content -Path $Log -Value ("{0} [캐글] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m) -Encoding UTF8 }
# 동시에 두 번 돌지 않게 잠금
$mutex = New-Object System.Threading.Mutex($false, "Global\jj_lora_kaggle_upload")
if (-not $mutex.WaitOne(0)) { Say "이미 올리는 중 — 이번 요청은 건너뜀"; exit 0 }
try {
  $Kinds = @($Bundle -split '[+,\s]+' | Where-Object { $_ })
  if ($Kinds.Count -lt 1 -or $Kinds.Count -gt 4) { throw "묶음은 1~4개(+로 잇기)" }
  foreach ($k in $Kinds) { if ($k -notin @("props", "bg", "chars", "illust", "test")) { throw "묶음 이름은 props / bg / chars / illust / test: $k" } }
  if (($Kinds -contains "test") -and (@($Kinds | Sort-Object -Unique).Count -gt 1)) { throw "연결 시험(test)은 다른 묶음과 섞지 않음" }
  if ($Steps -ne 0 -and ($Steps -lt 20 -or $Steps -gt 4000)) { throw "걸음 수는 0(묶음별 기본) 또는 20~4000" }
  if ($PerGpu -notin @(1, 2)) { throw "카드당 수는 1 또는 2" }
  foreach ($Kind in @($Kinds | Sort-Object -Unique | Where-Object { $_ -ne "test" })) {
    $Folder = "D:\art_train\클라우드자료\$Kind"
    if (-not (Test-Path $Folder)) { throw "폴더 없음: $Folder" }
    $sub = Get-ChildItem -Path $Folder -Directory | Where-Object { $_.Name -notmatch '^\d+_[A-Za-z0-9_]+$' }
    if ($sub) { throw "폴더 이름은 영문 「숫자_이름」(예 10_props): $($sub.Name -join ', ')" }
    $bad = Get-ChildItem -Path $Folder -Recurse | Where-Object { $_.Name -match '수집|참고|연구|레퍼런스|reference|research|scrap|crawl|ref_' }
    if ($bad) { throw "수집·참고·연구 자료로 보이는 이름: $($bad.Name -join ', ')" }
    $other = Get-ChildItem -Path $Folder -Recurse -File | Where-Object { $_.Extension -notin @(".png", ".jpg", ".jpeg", ".webp", ".txt") }
    if ($other) { throw "그림·설명 글 말고 다른 파일: $($other.Name -join ', ')" }
    $n = (Get-ChildItem -Path $Folder -Recurse -File -Include *.png, *.jpg, *.jpeg, *.webp).Count
    if ($n -lt 5) { throw "그림이 너무 적음: $n 장" }
    $zip = Join-Path $env:TEMP "$Kind.zip"
    if (Test-Path $zip) { Remove-Item $zip -Force }
    Compress-Archive -Path (Join-Path $Folder "*") -DestinationPath $zip -CompressionLevel Optimal
    gh release view lora-data -R $Repo *> $null
    if ($LASTEXITCODE -ne 0) {
      gh release create lora-data -R $Repo --draft --title "학습 자료(초안, 비공개)" --notes "대표 컴퓨터가 올리는 학습 자료 묶음(우리가 만든 그림만)" | Out-Null
    }
    gh release upload lora-data $zip -R $Repo --clobber
    if ($LASTEXITCODE -ne 0) { throw "자료 올리기 실패" }
    Say "자료 올림: $Kind $n장 ($([math]::Round((Get-Item $zip).Length/1MB))MB)"
    Remove-Item $zip -Force
  }
  $B = ($Kinds -join "+")
  $S = if ($Steps -eq 0) { "" } else { "$Steps" }
  gh workflow run lora-kaggle.yml -R $Repo -f bundle=$B -f steps=$S -f per_gpu=$PerGpu
  if ($LASTEXITCODE -ne 0) { throw "학습 시작 실패" }
  Say "학습 시작 요청: $B 걸음 $(if ($S) { $S } else { '묶음별 기본' }) 카드당 $PerGpu (진행: 깃허브 자동 작업 「그림체 학습(캐글 무료 그래픽 카드)」)"
} catch { Say "오류: $_" ; exit 1 } finally { $mutex.ReleaseMutex() }
