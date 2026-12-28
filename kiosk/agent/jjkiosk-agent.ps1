# 운휴원 석모점 독립 발급 에이전트 (자가갱신 대상 · 비밀 0줄)
# muin-os device_command 를 2초마다 폴링 → 로컬 발급기(jjkiosk-issuer.ps1) 모드 실행 → 결과 보고.
# ★ 비밀(토큰·키·코덱·UID)은 이 파일에 없다. 전부 로컬 설정(agent.conf)·발급기(issuer.ps1)에만 있다.
# ★ 이 파일만 서버(jipjini.com)에서 자가갱신된다. 런처(jjkiosk-runner.ps1)가 해시검증·되돌림을 맡는다.
param([string]$mode='run')
$ErrorActionPreference='SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12

$AGENT_VERSION='2026.12.28.1'
$HERE=Split-Path -Parent $PSCommandPath
$READY=Join-Path $HERE 'agent.ready'

# ── 설정 로드(비밀은 전부 여기서만) ──
function Load-Conf {
  $paths=@('C:\jjkiosk\local_config\agent.conf', (Join-Path $HERE '..\local_config\agent.conf'))
  foreach($p in $paths){ if(Test-Path $p){
    $h=@{}; foreach($ln in (Get-Content $p)){
      if($ln -match '^\s*#'){ continue }
      if($ln -match '^\s*([A-Za-z_]+)\s*=\s*(.+?)\s*$'){ $h[$matches[1]]=$matches[2] }
    }
    return $h
  } }
  return $null
}
$cfg=Load-Conf
if(-not $cfg){ Write-Host 'CONF=FAIL (no agent.conf)'; if($mode -eq 'selftest'){ exit 1 }; exit 2 }
$SB_URL=$cfg['SB_URL']; $ANON=$cfg['ANON']; $DEVICE=$cfg['DEVICE']; $TOKEN=$cfg['TOKEN']
$ISSUER=$cfg['ISSUER']; if(-not $ISSUER){ $ISSUER='C:\jjkiosk\jjkiosk-issuer.ps1' }
$LOG=Join-Path 'C:\jjkiosk' 'agent.log'
$ALLOWED=@('101','201','202','203','204','205','206','207','208','301','302','303','304','401','402','403','404','405','406','407','408')
$OPMODE=@{ status='status'; read_uid='read_uid'; selftest='selftest'; eject='eject'; collect='collect'; find='find'; proto='proto'; master='master'; return_card='return'; reset='reset' }
$RETURN_WAIT_SEC='60'        # 카드 받기: 손님이 카드를 넣을 때까지 기다리는 시간(발급기 자체 마감 = +20초)
$RETURN_LIMIT_MS=90000       # 카드 받기 프로세스 한도. 나머지 명령은 40초
# 발급기 암호문(.enc) 공개 경로 — 열쇠(key/iv)는 서버 함수 agent_keymeta 로만 받는다(이 파일에 비밀 없음).
$ENC_URL='https://jipjini.com/kiosk/agent/issuer.enc'
$script:IssuerNote=''

function Log($m){ try{ "$("{0:yyyy-MM-dd HH:mm:ss}" -f (Get-Date))  [v$AGENT_VERSION] $m" | Out-File -Append -Encoding utf8 $LOG }catch{} }
function Mark-Ready { try{ Set-Content -Path $READY -Value ("$AGENT_VERSION $("{0:yyyy-MM-dd HH:mm:ss}" -f (Get-Date)) $script:IssuerNote") -Encoding utf8 }catch{} }

# 발급기 모드 → 결과 줄 이름
function Get-ResultKey([string]$m){
  switch($m){
    'return'   { return 'COLLECT_RESULT' }
    'collect'  { return 'COLLECT_RESULT' }
    'status'   { return 'STATUS_RESULT' }
    'reset'    { return 'RESET_RESULT' }
    'read_uid' { return 'READ_RESULT' }
    default    { return 'ISSUE_RESULT' }
  }
}
function Run-IssuerAt([string]$path,[string]$m,[string]$arg,[int]$limitMs=40000){
  $a="-NoProfile -ExecutionPolicy Bypass -File `"$path`" $m"; if($arg){ $a="$a $arg" }
  $psi=New-Object System.Diagnostics.ProcessStartInfo
  $psi.FileName='powershell.exe'; $psi.Arguments=$a
  $psi.RedirectStandardOutput=$true; $psi.RedirectStandardError=$true
  $psi.UseShellExecute=$false; $psi.CreateNoWindow=$true
  $__oem=try{[Text.Encoding]::GetEncoding((Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Nls\CodePage' -EA Stop).OEMCP)}catch{[Text.Encoding]::GetEncoding(949)}
  $psi.StandardOutputEncoding=$__oem; $psi.StandardErrorEncoding=$__oem
  $p=[System.Diagnostics.Process]::Start($psi)
  $sbO=New-Object System.Text.StringBuilder; $sbE=New-Object System.Text.StringBuilder
  $act={ if($EventArgs.Data -ne $null){ [void]$Event.MessageData.AppendLine($EventArgs.Data) } }
  $eO=Register-ObjectEvent -InputObject $p -EventName OutputDataReceived -Action $act -MessageData $sbO
  $eE=Register-ObjectEvent -InputObject $p -EventName ErrorDataReceived  -Action $act -MessageData $sbE
  $p.BeginOutputReadLine(); $p.BeginErrorReadLine()
  $exited=$p.WaitForExit($limitMs)
  if(-not $exited){ try{ $p.Kill() }catch{} ; Start-Sleep -Milliseconds 400 }
  Start-Sleep -Milliseconds 200
  try{ Unregister-Event -SourceIdentifier $eO.Name }catch{}
  try{ Unregister-Event -SourceIdentifier $eE.Name }catch{}
  $txt=$sbO.ToString()+"`n"+$sbE.ToString()
  if(-not $exited -and $txt -notmatch "(?m)^$(Get-ResultKey $m)=OK"){ $txt=$txt+"`n$(Get-ResultKey $m)=FAIL (timeout_killed)" }
  return $txt
}
function Run-Issuer([string]$m,[string]$arg,[int]$limitMs=40000){ return (Run-IssuerAt $ISSUER $m $arg $limitMs) }

# ── 결과 가공: 발급기 출력 → kv(「키=값」 줄 모음) · output(결과 줄 먼저, 240자) · 성공 판정 ──
function Get-Kv([string]$out){
  $kv=@{}
  foreach($ln in ($out -split "[\r\n]+")){ if($ln.Trim() -cmatch '^([A-Z_]+)=(.*)$'){ $kv[$matches[1]]=[string]$matches[2].Trim() } }
  return $kv
}
function Format-Output([string]$out){
  if(-not $out){ return '' }
  $raw=($out -replace '[^\u0020-\u007E\uAC00-\uD7A3\u0009\r\n]',' ')
  $head=@(); $rest=@()
  foreach($ln in ($raw -split "[\r\n]+")){ $t=$ln.Trim(); if(-not $t){ continue }; if($t -cmatch '^[A-Z_]+=.*$'){ $head+=$t } else { $rest+=$t } }
  $o=((($head+$rest) -join ' ') -replace '\s+',' ').Trim()
  if($o.Length -gt 240){ $o=$o.Substring(0,240) }
  return $o
}
# 종류별 성공 판정. 실패면 err 에 괄호 안 사유.
function Get-Verdict([string]$kind,[string]$out,$kv){
  $miss=@{ issue_key='issue_mismatch'; master='issue_mismatch'; read_uid='read_fail'; return_card='no_result'; collect='no_result'; status='no_result'; reset='no_result' }
  $keys=@{ issue_key='ISSUE_RESULT'; master='ISSUE_RESULT'; read_uid='READ_RESULT'; return_card='COLLECT_RESULT'; collect='COLLECT_RESULT'; status='STATUS_RESULT'; reset='RESET_RESULT' }
  if($keys.ContainsKey($kind)){
    $v=[string]$kv[$keys[$kind]]
    if($v -eq 'OK'){ return @{ ok=$true; err=$null } }
    if($v -match '^FAIL \(([^)]+)\)'){ return @{ ok=$false; err=$matches[1] } }
    return @{ ok=$false; err=$miss[$kind] }
  }
  if($out -match '응답 없음' -or $out -match 'Error' -or $out -match '불일치'){ return @{ ok=$false; err='op_fail' } }
  return @{ ok=$true; err=$null }
}
# 상태로 보낼 거리가 있는지(상태 줄 또는 상태 조회 결과)
function Test-HasStatus($kv){
  foreach($k in @('ST_BYTES','BOX_FULL','CARD_LOW','CARD_EMPTY','JAM')){ if($kv.ContainsKey($k)){ return $true } }
  return $false
}

# ── 발급기 자가갱신(암호문은 git, 열쇠는 DB) ──
# 비밀(key/iv)은 런타임에 agent_keymeta 로만 받는다. 실패하면 기존 발급기 유지(회귀 없음).
function Hex2Bytes([string]$hex){
  $n=[int]($hex.Length/2); $b=New-Object byte[] $n
  for($i=0;$i -lt $n;$i++){ $b[$i]=[Convert]::ToByte($hex.Substring($i*2,2),16) }
  return ,$b
}
function Sha256Hex-File([string]$path){
  if(-not (Test-Path $path)){ return $null }
  try{
    $sha=[System.Security.Cryptography.SHA256]::Create()
    $fs=[System.IO.File]::OpenRead($path)
    try{ $h=$sha.ComputeHash($fs) } finally { $fs.Close() }
    return (([BitConverter]::ToString($h)) -replace '-','').ToLower()
  }catch{ return $null }
}
function Sha256Hex-Bytes([byte[]]$bytes){
  $sha=[System.Security.Cryptography.SHA256]::Create()
  return (([BitConverter]::ToString($sha.ComputeHash($bytes))) -replace '-','').ToLower()
}
function Aes-DecryptCbcPkcs7([byte[]]$cipher,[string]$keyHex,[string]$ivHex){
  $aes=[System.Security.Cryptography.Aes]::Create()
  $aes.Mode=[System.Security.Cryptography.CipherMode]::CBC
  $aes.Padding=[System.Security.Cryptography.PaddingMode]::PKCS7
  $aes.Key=(Hex2Bytes $keyHex); $aes.IV=(Hex2Bytes $ivHex)
  $dec=$aes.CreateDecryptor()
  try{ $plain=$dec.TransformFinalBlock($cipher,0,$cipher.Length) }
  finally{ $dec.Dispose(); $aes.Dispose() }
  return ,$plain
}
function Update-Issuer {
  try{
    $r=Rpc 'agent_keymeta' @{p_device=$DEVICE;p_token=$TOKEN}
    $m=$null
    if($r -is [array]){ if($r.Count -ge 1){ $m=$r[0].meta } } elseif($r){ $m=$r.meta }
    if(-not $m){ return }
    $wantSha=[string]$m.sha; if(-not $wantSha){ return }
    $localSha=Sha256Hex-File $ISSUER
    if($localSha -eq $wantSha){ return }  # 이미 최신
    Log "발급기 갱신 감지 ver=$($m.ver) want=$wantSha local=$localSha"
    $tmpEnc=Join-Path $env:TEMP ("jjk_{0}.enc" -f ([guid]::NewGuid().ToString('N')))
    $tmpPs =Join-Path $env:TEMP ("jjk_{0}.ps1" -f ([guid]::NewGuid().ToString('N')))
    try{
      Invoke-WebRequest -Uri $ENC_URL -OutFile $tmpEnc -TimeoutSec 30 -UseBasicParsing
      $cipher=[System.IO.File]::ReadAllBytes($tmpEnc)
      $plain=Aes-DecryptCbcPkcs7 $cipher ([string]$m.key) ([string]$m.iv)
      $gotSha=Sha256Hex-Bytes $plain
      if($gotSha -ne $wantSha){ $script:IssuerNote="issuer_update=FAIL(sha)"; Log "복호 sha 불일치 got=$gotSha want=$wantSha — 교체 안함"; Mark-Ready; return }
      [System.IO.File]::WriteAllBytes($tmpPs,$plain)
      $o=Run-IssuerAt $tmpPs 'proto' $null
      if($o -match '코덱 왕복' -and $o -notmatch 'FAIL'){
        if(Test-Path $ISSUER){ Copy-Item $ISSUER ($ISSUER+'.bak') -Force -ErrorAction SilentlyContinue }
        [System.IO.File]::WriteAllBytes($ISSUER,$plain)
        $script:IssuerNote="issuer=$($m.ver)"
        Log "발급기 교체 완료 ver=$($m.ver) sha=$wantSha (.bak 백업)"; Mark-Ready
      } else {
        $script:IssuerNote="issuer_update=FAIL(proto)"
        $snip=if($o){ $o.Substring(0,[Math]::Min(120,$o.Length)) } else { '' }
        Log "proto 자기점검 실패 — 기존 발급기 유지. out=$snip"; Mark-Ready
      }
    } finally {
      Remove-Item $tmpEnc,$tmpPs -Force -ErrorAction SilentlyContinue
    }
  }catch{ Log "발급기 갱신 오류(기존 유지): $($_.Exception.Message)" }
}

# ── selftest: 오프라인(하드웨어 불필요) 자기점검 — 런처의 되돌림 판정에 쓰임 ──
if($mode -eq 'selftest'){
  if(-not (Test-Path $ISSUER)){ Write-Host 'SELFTEST=FAIL (no_issuer)'; exit 1 }
  $o=Run-Issuer 'proto' $null
  if($o -match '코덱 왕복' -and $o -notmatch 'FAIL'){ Write-Host 'SELFTEST=OK'; exit 0 }
  Write-Host 'SELFTEST=FAIL (proto)'; exit 1
}

# ── 발급 루프 ──
$H=@{ apikey=$ANON; Authorization="Bearer $ANON"; 'Content-Type'='application/json' }
# 키오스크 화면(브라우저) 닫기 — 화면의 「프로그램 종료」가 스스로 못 닫을 때 서버를 거쳐 요청된다.
# 키오스크 주소·전체화면 옵션으로 띄운 브라우저를 찾아 닫고, 못 찾으면 크롬·엣지를 모두 닫는다.
function Close-Screen{
  $names=@('chrome.exe','msedge.exe'); $n=0
  try{
    $all=@(Get-CimInstance Win32_Process -ErrorAction Stop | Where-Object { $names -contains $_.Name })
    $hit=@($all | Where-Object { [string]$_.CommandLine -match 'kiosk/screen|--kiosk|--app=' -and [string]$_.CommandLine -notmatch '--type=' })
    if($hit.Count -eq 0){ $hit=@($all | Where-Object { [string]$_.CommandLine -notmatch '--type=' }) }
    foreach($h in $hit){ try{ Stop-Process -Id $h.ProcessId -Force -ErrorAction Stop; $n++ }catch{} }
  }catch{
    foreach($nm in @('chrome','msedge')){ try{ $ps=@(Get-Process -Name $nm -ErrorAction SilentlyContinue); foreach($q in $ps){ try{ $q.Kill(); $n++ }catch{} } }catch{} }
  }
  return $n
}
function Rpc($name,$obj){ Invoke-RestMethod -Method Post -Uri "$SB_URL/rest/v1/rpc/$name" -Headers $H -Body ($obj|ConvertTo-Json -Compress -Depth 6) -TimeoutSec 20 }
function Finish($cmd,$ok,$err,$out,$kv){
  $okb=[bool]$ok; if($null -eq $kv){ $kv=@{} }
  # 통째로 → 안 되면 결과 줄만 → 그래도 안 되면 성공 여부만
  $tries=@( @{matched=$okb;output=(Format-Output $out);kv=$kv}, @{matched=$okb;kv=$kv}, @{matched=$okb} )
  $last=''
  foreach($res in $tries){
    try{ Rpc 'agent_finish' @{p_device=$DEVICE;p_token=$TOKEN;p_cmd=$cmd;p_ok=$okb;p_result=$res;p_error=$err} | Out-Null; return }
    catch{ $last=$_.Exception.Message }
  }
  Log "완료보고 실패 cmd=${cmd}: $last"
}
# 기기 상태 보고 — 실패해도 발급에 영향 없음
function Send-Status($kv){
  try{ Rpc 'agent_status' @{p_device=$DEVICE;p_token=$TOKEN;p_status=$kv} | Out-Null }catch{}
}

Log "에이전트 시작 device=$DEVICE"; Mark-Ready
try{ Update-Issuer }catch{}
$lastBeat=(Get-Date).AddMinutes(-10)
$lastIssuer=Get-Date
$lastVer=Get-Date
$lastStatus=(Get-Date).AddMinutes(-9)     # 켜지고 1분쯤 뒤 첫 상태 보고, 그 뒤 한가할 때 10분마다
while($true){
  try{
    if(((Get-Date)-$lastBeat).TotalSeconds -ge 30){ try{ Rpc 'agent_beat' @{p_device=$DEVICE;p_token=$TOKEN}|Out-Null; $lastBeat=Get-Date; Mark-Ready }catch{} }
    if(((Get-Date)-$lastIssuer).TotalMinutes -ge 5){ $lastIssuer=Get-Date; Update-Issuer }
    $c=Rpc 'agent_claim' @{p_device=$DEVICE;p_token=$TOKEN}
    if($c -and $c.Count -ge 1 -and $c[0].command_id){
      $cmd=$c[0].command_id; $room=[string]$c[0].room_no; $kind=[string]$c[0].kind
      if(-not $kind){ $kind='issue_key' }
      Log "명령 집음 cmd=$cmd kind=$kind room=$room"
      try{
        if($kind -eq 'issue_key' -and $ALLOWED -notcontains $room){ Finish $cmd $false ("bad_room:"+$room) $null $null; Log "허용안됨 room=$room" }
        elseif($kind -eq 'close_screen'){
          $n=Close-Screen
          $cerr=$null; if($n -le 0){ $cerr='no_browser' }
          Finish $cmd ($n -gt 0) $cerr "CLOSE_RESULT=$n" @{CLOSE_RESULT=[string]$n}
          Log "화면 닫기 cmd=$cmd 닫은 프로세스=$n"
        }
        elseif($kind -eq 'issue_key' -or $OPMODE.ContainsKey($kind)){
          if($kind -eq 'issue_key'){ $o=Run-Issuer 'room' $room }
          elseif($kind -eq 'return_card'){ $o=Run-Issuer 'return' $RETURN_WAIT_SEC $RETURN_LIMIT_MS }
          else{ $o=Run-Issuer $OPMODE[$kind] $null }
          $kv=Get-Kv $o; $v=Get-Verdict $kind $o $kv
          Finish $cmd $v.ok $v.err $o $kv
          Log "명령 끝 cmd=$cmd kind=$kind room=$room ok=$($v.ok) err=$($v.err)"
          if(Test-HasStatus $kv){ Send-Status $kv; if($kind -eq 'status'){ $lastStatus=Get-Date } }
        }
        else{ Finish $cmd $false ("bad_kind:"+$kind) $null $null; Log "알수없는 kind=$kind" }
      }catch{ Finish $cmd $false ("agent_exc:"+$_.Exception.Message) $null $null; Log "명령 예외 cmd=${cmd}: $($_.Exception.Message)" }
    }
    elseif(((Get-Date)-$lastStatus).TotalMinutes -ge 10){
      $lastStatus=Get-Date                                   # 실패해도 10분 뒤에 다시
      Send-Status (Get-Kv (Run-Issuer 'status' $null))
    }
    elseif(((Get-Date)-$lastVer).TotalMinutes -ge 10){
      # 새 에이전트 판이 올라왔으면 스스로 끝낸다 — 런처가 검증 뒤 교체해 다시 띄운다(재부팅을 기다리지 않게)
      $lastVer=Get-Date; $newer=$false
      try{
        $vj=Invoke-RestMethod -Uri 'https://jipjini.com/kiosk/agent/version.json' -TimeoutSec 15
        $mine=(Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLower()
        if($vj.sha256 -and ([string]$vj.sha256).Length -eq 64 -and ([string]$vj.sha256).ToLower() -ne $mine){ $newer=$true }
      }catch{}
      if($newer){ Log "새 에이전트 판($($vj.version)) 발견 — 종료, 런처가 교체"; exit 0 }
    }
  }catch{ Log "루프 오류: $($_.Exception.Message)" }
  Start-Sleep -Seconds 2
}
