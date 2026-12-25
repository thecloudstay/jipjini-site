# 운휴원 석모점 독립 발급 런처 (jjkiosk-runner.ps1)
# 역할: jipjini.com 에서 새 에이전트를 당겨 sha256 검증 → selftest(proto 왕복) 통과 시에만 교체(.bak 되돌림)
#       → 에이전트 가동, 꺼지면 재가동. 런처 자신도 서버에서 자가갱신.
# ★ 비밀 0줄. 설정·발급기·토큰은 로컬(C:\jjkiosk\local_config, issuer.ps1)에만.
$ErrorActionPreference='SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
$HERE=Split-Path -Parent $PSCommandPath
$AGENT=Join-Path $HERE 'jjkiosk-agent.ps1'
$VURL='https://jipjini.com/kiosk/agent/version.json'
$AURL='https://jipjini.com/kiosk/agent/jjkiosk-agent.ps1'
$RURL='https://jipjini.com/kiosk/agent/jjkiosk-runner.ps1'
$LOGDIR='C:\jjkiosk'; if(-not(Test-Path $LOGDIR)){ New-Item -ItemType Directory -Path $LOGDIR -Force | Out-Null }
$LOG=Join-Path $LOGDIR 'runner.log'
function Log($m){ try{ "$("{0:yyyy-MM-dd HH:mm:ss}" -f (Get-Date))  $m" | Out-File -Append -Encoding utf8 $LOG }catch{} }
function Sha([string]$p){ if(-not(Test-Path $p)){return $null}; try{ (Get-FileHash $p -Algorithm SHA256).Hash.ToLower() }catch{ $null } }
function Dl($u,$o){ try{ Invoke-WebRequest -Uri $u -OutFile $o -TimeoutSec 30 -UseBasicParsing; return (Test-Path $o) }catch{ return $false } }

# ── 에이전트 자가갱신: version.json 의 sha256 를 신뢰 기준으로 삼아 검증·되돌림 ──
function Update-Agent {
  $tmpV=Join-Path $env:TEMP ('jjkv_{0}.json' -f ([guid]::NewGuid().ToString('N')))
  if(-not (Dl $VURL $tmpV)){ Log 'version.json 받기 실패 — 기존 에이전트 유지'; return }
  try{ $v=Get-Content $tmpV -Raw -Encoding UTF8 | ConvertFrom-Json }catch{ Log 'version.json 파싱 실패 — 기존 유지'; Remove-Item $tmpV -Force; return }
  Remove-Item $tmpV -Force
  $want=[string]$v.sha256; if(-not $want){ return }
  if((Sha $AGENT) -eq $want){ return }   # 이미 최신
  $tmpA=Join-Path $env:TEMP ('jjka_{0}.ps1' -f ([guid]::NewGuid().ToString('N')))
  if(-not (Dl $AURL $tmpA)){ Log '에이전트 받기 실패 — 기존 유지'; return }
  $got=Sha $tmpA
  if($got -ne $want){ Log "sha 불일치 got=$got want=$want — 교체 안함"; Remove-Item $tmpA -Force; return }
  # selftest 게이트: 새 에이전트를 현재 발급기로 proto 왕복시켜 정상일 때만 교체
  $o=(& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $tmpA selftest 2>&1 | Out-String)
  if($o -match 'SELFTEST=OK'){
    if(Test-Path $AGENT){ Copy-Item $AGENT ($AGENT+'.bak') -Force }
    Copy-Item $tmpA $AGENT -Force
    Log "에이전트 교체 완료 ver=$($v.version) sha=$want (.bak 백업)"
  } else {
    $snip=if($o){ $o.Substring(0,[Math]::Min(140,$o.Length)) } else { '' }
    Log "selftest 실패 — 기존 에이전트 유지. out=$snip"
  }
  Remove-Item $tmpA -Force
}

# ── 런처 자가갱신: 서버 런처와 다르면 교체 후 재가동 ──
function Update-Self {
  $me=$PSCommandPath
  $tmpR=Join-Path $env:TEMP ('jjkr_{0}.ps1' -f ([guid]::NewGuid().ToString('N')))
  if(-not (Dl $RURL $tmpR)){ return $false }
  $sr=Sha $tmpR
  if($sr -and ($sr -ne (Sha $me)) -and ((Get-Item $tmpR).Length -gt 300)){
    Copy-Item $me ($me+'.bak') -Force
    Copy-Item $tmpR $me -Force
    Remove-Item $tmpR -Force
    Log '런처 자가갱신 감지 — 재가동'
    return $true
  }
  Remove-Item $tmpR -Force
  return $false
}

Log '런처 시작'
while($true){
  if(Update-Self){
    Start-Process powershell.exe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSCommandPath`""
    exit
  }
  Update-Agent
  if(Test-Path $AGENT){
    Log '에이전트 가동'
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File $AGENT run
    Log '에이전트 종료 — 3초 후 재가동'
  } else {
    Log '에이전트 파일 없음 — 서버에서 재시도'
  }
  Start-Sleep -Seconds 3
}
