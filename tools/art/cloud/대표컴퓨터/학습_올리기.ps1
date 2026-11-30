# 대표 컴퓨터: 자료 폴더 → 저장소 초안 릴리스(lora-data)에 올리기 → 모달 학습 시작  (창 없이: 학습_올리기.vbs 로 부름)
# 예) 학습_올리기.vbs props          → D:\art_train\클라우드자료\props 를 올려 소품+동물 학습
#     학습_올리기.vbs bg 1200        → 배경
#     학습_올리기.vbs test           → 연결 시험(가짜 5장·20걸음, 자료 안 올림)
# 필요: 깃허브 명령줄 도구(gh) 로그인만. 모달 열쇠는 깃허브 비밀값에만 있음.
param([string]$Bundle = "test", [int]$Steps = 1200, [string]$Folder = "")
$ErrorActionPreference = "Stop"
$Repo = "thecloudstay/jipjini-site"
$Log = "D:\art_train\학습\클라우드_기록.txt"
New-Item -ItemType Directory -Force -Path (Split-Path $Log) | Out-Null
function Say($m) { Add-Content -Path $Log -Value ("{0} {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m) -Encoding UTF8 }
try {
  if ($Bundle -notin @("props", "bg", "test")) { throw "묶음 이름은 props / bg / test 중 하나" }
  if ($Bundle -ne "test") {
    if (-not $Folder) { $Folder = "D:\art_train\클라우드자료\$Bundle" }
    $sub = Get-ChildItem -Path $Folder -Directory | Where-Object { $_.Name -notmatch '^\d+_[A-Za-z0-9_]+$' }
    if ($sub) { throw "폴더 이름은 영문 「숫자_이름」(예 10_props): $($sub.Name -join ', ')" }
    $n = (Get-ChildItem -Path $Folder -Recurse -File -Include *.png, *.jpg, *.jpeg, *.webp).Count
    if ($n -lt 5) { throw "그림이 너무 적음: $n 장" }
    $zip = Join-Path $env:TEMP "$Bundle.zip"
    if (Test-Path $zip) { Remove-Item $zip -Force }
    Compress-Archive -Path (Join-Path $Folder "*") -DestinationPath $zip -CompressionLevel Optimal
    gh release view lora-data -R $Repo *> $null
    if ($LASTEXITCODE -ne 0) {
      gh release create lora-data -R $Repo --draft --title "학습 자료(초안, 비공개)" --notes "대표 컴퓨터가 올리는 학습 자료 묶음" | Out-Null
    }
    gh release upload lora-data $zip -R $Repo --clobber
    if ($LASTEXITCODE -ne 0) { throw "자료 올리기 실패" }
    Say "자료 올림: $Bundle $n장 ($([math]::Round((Get-Item $zip).Length/1MB))MB)"
  }
  gh workflow run lora-modal.yml -R $Repo -f bundle=$Bundle -f steps=$Steps
  if ($LASTEXITCODE -ne 0) { throw "학습 시작 실패" }
  Say "학습 시작 요청: $Bundle 걸음 $Steps"
} catch { Say "오류: $_" ; exit 1 }
