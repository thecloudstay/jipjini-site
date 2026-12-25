# 대행 설치(시범 전부, 설계 6.2). 대행자가 원격으로 접속해 이 스크립트로 설치한다. 셀프 설치기·코드 서명 인증서는 없다.
# 순서: 사양 점검 → 파일 풀기 → 폴더·권한 → 암호 열쇠 → 서비스 2개 → 짝짓기 → 백신 예외 → 전원(절전 끔)
#       → 윈도우 갱신 재시작 시간대(새벽 4~6시) → 외장 백업 위치 → 바로가기.
# ★ 복구 문구·주인 비밀번호·앱 인증기는 대행자가 받지 않는다(사장님이 처음 설정 마법사에서 직접).
param(
  [Parameter(Mandatory=$true)][string]$BundleZip,   # 설치 묶음(zip): dist + runtime(node.exe, WinSW.exe)
  [string]$PairingCode,                              # 짝짓기 코드(영숫자 10자리, 10분, 1회)
  [string]$ExternalBackupPath = ""                   # 외장 백업 위치(있으면)
)
$ErrorActionPreference = "Stop"
$Prog = "C:\Program Files\StayLocal"
$Data = "C:\ProgramData\StayLocal"

Write-Host "== 1) 사양 점검 =="
$os = [System.Environment]::OSVersion.Version
if ($os.Build -lt 19045) { Write-Warning "윈도우 10 22H2(빌드 19045) 이상을 권장합니다." }
$mem = (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB
if ($mem -lt 4) { Write-Warning "메모리 4기가 미만입니다($([math]::Round($mem,1))GB)." }
$free = (Get-PSDrive C).Free / 1GB
if ($free -lt 2) { throw "여유 디스크 2기가 미만입니다." }

Write-Host "== 2) 파일 풀기 =="
$ver = "v-" + (Get-Date -Format "yyyy.MM.dd.HHmm")
$target = Join-Path $Prog $ver
New-Item -ItemType Directory -Force -Path $target | Out-Null
Expand-Archive -Path $BundleZip -DestinationPath $target -Force
$cur = Join-Path $Prog "current"
if (Test-Path $cur) { (Get-Item $cur).Delete() }
cmd /c mklink /J "$cur" "$target" | Out-Null

Write-Host "== 3) 폴더·권한 =="
foreach ($d in @("data","logs","backup","update")) { New-Item -ItemType Directory -Force -Path (Join-Path $Data $d) | Out-Null }
# 자료 폴더는 서비스 계정과 관리자만. 상속 끊고 최소 권한(라이브 전 확인: 가상 서비스 계정 SID).
icacls $Data /inheritance:r /grant "Administrators:(OI)(CI)F" "SYSTEM:(OI)(CI)F" | Out-Null

Write-Host "== 4) 암호 열쇠 =="
# 손님 열 암호 열쇠는 본체가 처음 뜰 때 DPAPI 로 감싸 만든다(crypto.ts). 여기서는 자리만 확인.

Write-Host "== 5) 서비스 2개 등록(창 없이) =="
& (Join-Path $cur "install\register-services.ps1") -Base $cur

Write-Host "== 6) 짝짓기 =="
if ($PairingCode) {
  # 본체 API 로 짝짓기 코드를 넘긴다(pair-device 엣지 함수 호출은 본체가). 라이브 전 확인.
  try {
    Invoke-RestMethod -Uri "http://127.0.0.1:7325/api/pair" -Method Post -Body (@{ code = $PairingCode } | ConvertTo-Json) -ContentType "application/json" | Out-Null
  } catch { Write-Warning "짝짓기는 클라우드 계정 연결 뒤에 됩니다(라이브 전)." }
}

Write-Host "== 7) 백신 예외 =="
try { Add-MpPreference -ExclusionPath $Prog, $Data -ErrorAction SilentlyContinue } catch {}

Write-Host "== 8) 전원(절전 끔) =="
powercfg /change standby-timeout-ac 0 2>$null
powercfg /change hibernate-timeout-ac 0 2>$null

Write-Host "== 9) 윈도우 갱신 재시작 시간대(새벽 4~6시) =="
# 활성 시간을 06~04 로 잡아 새벽 재시작을 피한다(라이브 전 확인: 조직 정책과 상충 여부).
try {
  New-ItemProperty -Path "HKLM:\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings" -Name "ActiveHoursStart" -Value 6 -PropertyType DWord -Force | Out-Null
  New-ItemProperty -Path "HKLM:\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings" -Name "ActiveHoursEnd" -Value 4 -PropertyType DWord -Force | Out-Null
} catch {}

Write-Host "== 10) 외장 백업 위치 =="
if ($ExternalBackupPath) {
  # setting 표에 외장 경로를 넣는다(본체 API). 라이브 전 확인.
  try { Invoke-RestMethod -Uri "http://127.0.0.1:7325/api/backup-ext" -Method Post -Body (@{ path = $ExternalBackupPath } | ConvertTo-Json) -ContentType "application/json" | Out-Null } catch {}
}

Write-Host "== 11) 바로가기 =="
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut([Environment]::GetFolderPath("CommonDesktopDirectory") + "\숙소 관리.lnk")
$lnk.TargetPath = "http://127.0.0.1:7325/"
$lnk.Save()

Write-Host "설치 완료. 사장님이 처음 설정 마법사를 직접 진행하세요(복구 문구는 대행자 화면에 보이지 않게 그 단계에서 원격 화면을 끊습니다)."
