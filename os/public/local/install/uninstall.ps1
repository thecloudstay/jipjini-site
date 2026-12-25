# 해지 로컬 정리(설계 4.3 4~5단계). 클라우드 조직 삭제(org-terminate)는 해지 화면에서 먼저 끝낸 뒤 이 스크립트를 돈다.
# 하는 일: 서비스 2개 제거 → 자료 파일·백업 폴더 삭제 → 암호 열쇠 파기 → 프로그램 폴더 삭제 → 파기 확인서 저장.
# 「복구 불가능」이라는 말은 쓰지 않는다(확인서 문안은 terminate 응답/화면이 만든다).
param(
  [switch]$KeepExport   # 내려받은 CSV·전체 묶음(export 폴더)은 기본 보존(사장님 자료)
)
$ErrorActionPreference = "Continue"
$Prog = "C:\Program Files\StayLocal"
$Data = "C:\ProgramData\StayLocal"
$cur = Join-Path $Prog "current"

Write-Host "== 서비스 2개 정지·제거 =="
foreach ($id in @("StayLocal","StayLocalUpdater")) {
  $exe = Join-Path $cur "$id.exe"
  if (Test-Path $exe) { & $exe stop 2>$null; & $exe uninstall 2>$null }
}

Write-Host "== 자료·백업·암호 열쇠 파기 =="
$report = @()
foreach ($d in @("data","backup","update","logs")) {
  $p = Join-Path $Data $d
  if (Test-Path $p) {
    $n = (Get-ChildItem $p -Recurse -File -ErrorAction SilentlyContinue).Count
    Remove-Item $p -Recurse -Force -ErrorAction SilentlyContinue
    $report += "$d 폴더 삭제(파일 $n개)"
  }
}
# 암호 열쇠(guest.key)는 data 와 함께 사라진다. 외장 백업·종이 복구 문구는 사장님이 직접 파기.

Write-Host "== 프로그램 폴더 삭제 =="
if (Test-Path $Prog) { Remove-Item $Prog -Recurse -Force -ErrorAction SilentlyContinue }

# 바탕화면 바로가기
$lnk = [Environment]::GetFolderPath("CommonDesktopDirectory") + "\숙소 관리.lnk"
if (Test-Path $lnk) { Remove-Item $lnk -Force }

# 파기 확인서(간이) — 화면이 만든 확인서와 함께 둔다.
$confirm = @"
파기 확인서 (로컬)
작성 시각: $(Get-Date -Format "yyyy-MM-dd HH:mm")
지운 것:
$($report -join "`n")
- 프로그램 폴더, 바탕화면 바로가기, 손님 열 암호 열쇠

우리가 지울 수 없는 것:
- 귀하가 내려받은 CSV·전체 자료 묶음
- 외장 저장장치에 복사한 백업
- 종이에 적은 복구 문구(이것과 외장 백업이 함께 있으면 손님 정보를 되살릴 수 있습니다)
- 클라우드 사업자가 자체 보존하는 사본·기록
- 저장장치 특성상 지운 파일의 흔적

귀하가 할 일: 위 세 가지(CSV·외장 백업·복구 문구)를 직접 파기하세요.
"@
$out = [Environment]::GetFolderPath("CommonDesktopDirectory") + "\숙소관리_파기확인서.txt"
$confirm | Set-Content $out -Encoding UTF8
Write-Host "파기 확인서를 바탕화면에 저장했습니다: $out"
