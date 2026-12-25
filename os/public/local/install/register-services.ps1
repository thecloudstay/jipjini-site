# 서비스 2개 등록(WinSW). 창 없이 백그라운드로 돈다. 작업 스케줄러·시작 프로그램을 쓰지 않는다(설계 6.1).
# 전제: WinSW 실행 파일(WinSW.exe)을 각각 StayLocal.exe / StayLocalUpdater.exe 로 복사해 둔다(install.ps1 이 함).
#       같은 폴더에 StayLocal.xml / StayLocalUpdater.xml 이 있어야 한다.
param(
  [string]$Base = "C:\Program Files\StayLocal\current"
)
$ErrorActionPreference = "Stop"

function Register-One($exe, $xmlSrc, $xmlName) {
  $xmlDst = Join-Path $Base $xmlName
  Copy-Item $xmlSrc $xmlDst -Force
  # %BASE% 치환
  (Get-Content $xmlDst) -replace '%BASE%', $Base | Set-Content $xmlDst -Encoding UTF8
  & $exe install
  & $exe start
}

$winsw = Join-Path $Base "runtime\WinSW.exe"   # 설치 묶음에 함께 넣는다(코드 서명 인증서 불필요)
if (-not (Test-Path $winsw)) { throw "WinSW.exe 가 없습니다. 설치 묶음을 확인하세요(라이브 전 확인)." }

# 본체
$bodyExe = Join-Path $Base "StayLocal.exe"
Copy-Item $winsw $bodyExe -Force
Register-One $bodyExe (Join-Path $PSScriptRoot "staylocal-body.xml") "StayLocal.xml"

# 갱신기
$updExe = Join-Path $Base "StayLocalUpdater.exe"
Copy-Item $winsw $updExe -Force
Register-One $updExe (Join-Path $PSScriptRoot "staylocal-updater.xml") "StayLocalUpdater.xml"

Write-Host "서비스 2개 등록·시작 완료. 명령창은 뜨지 않습니다."
