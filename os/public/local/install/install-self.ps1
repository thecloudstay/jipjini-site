# 셀프 1회 설치(사장님이 직접 설치할 때). 설계 6.2 는 시범 전부 "대행 설치"지만, 셀프 길도 둔다.
# install.ps1 을 사양 점검·기본값으로 감싼 얇은 겉이다. 관리자 권한 파워셸에서 실행한다.
param(
  [Parameter(Mandatory=$true)][string]$BundleZip,
  [string]$PairingCode = "",
  [string]$ExternalBackupPath = ""
)
$ErrorActionPreference = "Stop"

# 관리자 권한 확인
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { throw "관리자 권한 파워셸에서 실행하세요." }

& (Join-Path $PSScriptRoot "install.ps1") -BundleZip $BundleZip -PairingCode $PairingCode -ExternalBackupPath $ExternalBackupPath

Write-Host ""
Write-Host "바탕화면의 「숙소 관리」를 열어 처음 설정 마법사를 진행하세요."
Write-Host "복구 문구 24단어는 종이에 적어 안전한 곳에 보관하세요. 이 컴퓨터가 꺼지면 새 입력을 할 수 없습니다."
