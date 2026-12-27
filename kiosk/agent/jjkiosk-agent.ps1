# 운휴원 석모점 독립 발급 에이전트 (자가갱신 대상 · 비밀 0줄)
# muin-os device_command 를 2초마다 폴링 → 로컬 발급기(jjkiosk-issuer.ps1) 모드 실행 → 결과 보고.
# ★ 비밀(토큰·키·코덱·UID)은 이 파일에 없다. 전부 로컬 설정(agent.conf)·발급기(issuer.ps1)에만 있다.
# ★ 이 파일만 서버(jipjini.com)에서 자가갱신된다. 런처(jjkiosk-runner.ps1)가 해시검증·되돌림을 맡는다.
param([string]$mode='run')
$ErrorActionPreference='SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12

$AGENT_VERSION='2026.12.25.2'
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
$OPMODE=@{ status='status'; read_uid='read_uid'; selftest='selftest'; eject='eject'; collect='collect'; find='find'; proto='proto'; master='master' }
# 발급기 암호문(.enc) 공개 경로 — 열쇠(key/iv)는 서버 함수 agent_keymeta 로만 받는다(이 파일에 비밀 없음).
$ENC_URL='https://jipjini.com/kiosk/agent/issuer.enc'
$script:IssuerNote=''

function Log($m){ try{ "$("{0:yyyy-MM-dd HH:mm:ss}" -f (Get-Date))  [v$AGENT_VERSION] $m" | Out-File -Append -Encoding utf8 $LOG }catch{} }
function Mark-Ready { try{ Set-Content -Path $READY -Value ("$AGENT_VERSION $("{0:yyyy-MM-dd HH:mm:ss}" -f (Get-Date)) $script:IssuerNote") -Encoding utf8 }catch{} }

function Run-IssuerAt([string]$path,[string]$m,[string]$arg){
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
  $exited=$p.WaitForExit(40000)
  if(-not $exited){ try{ $p.Kill() }catch{} ; Start-Sleep -Milliseconds 400 }
  Start-Sleep -Milliseconds 200
  try{ Unregister-Event -SourceIdentifier $eO.Name }catch{}
  try{ Unregister-Event -SourceIdentifier $eE.Name }catch{}
  $txt=$sbO.ToString()+"`n"+$sbE.ToString()
  if(-not $exited){ $txt=$txt+"`nISSUE_RESULT=FAIL (timeout_killed)" }
  return $txt
}
function Run-Issuer([string]$m,[string]$arg){ return (Run-IssuerAt $ISSUER $m $arg) }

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
function Rpc($name,$obj){ Invoke-RestMethod -Method Post -Uri "$SB_URL/rest/v1/rpc/$name" -Headers $H -Body ($obj|ConvertTo-Json -Compress) -TimeoutSec 20 }
function Finish($cmd,$ok,$err,$out){
  $okb=[bool]$ok; $o=''
  if($out){ $raw=($out -replace '[^\u0020-\u007E\uAC00-\uD7A3\u0009\r\n]',' '); $keys=@(); foreach($ln in ($raw -split "[\r\n]+")){ if($ln -match '(RESULT=|CARD_ROOM=|\[uid\]|\[read\])'){ $keys += $ln.Trim() } }; $o=((($keys -join ' ')+' '+$raw) -replace '\s+',' ').Trim(); if($o.Length -gt 240){ $o=$o.Substring(0,240) } }
  try{ Rpc 'agent_finish' @{p_device=$DEVICE;p_token=$TOKEN;p_cmd=$cmd;p_ok=$okb;p_result=@{matched=$okb;output=$o};p_error=$err}|Out-Null }
  catch{ try{ Rpc 'agent_finish' @{p_device=$DEVICE;p_token=$TOKEN;p_cmd=$cmd;p_ok=$okb;p_result=@{matched=$okb};p_error=$err}|Out-Null }catch{ Log "완료보고 실패 cmd=${cmd}: $($_.Exception.Message)" } }
}

Log "에이전트 시작 device=$DEVICE"; Mark-Ready
try{ Update-Issuer }catch{}
$lastBeat=(Get-Date).AddMinutes(-10)
$lastIssuer=Get-Date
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
        if($kind -eq 'issue_key'){
          if($ALLOWED -notcontains $room){ Finish $cmd $false ("bad_room:"+$room) $null; Log "허용안됨 room=$room" }
          else{
            $o=Run-Issuer 'room' $room
            $ok=($o -match 'ISSUE_RESULT=OK'); $errv=$null
            if(-not $ok){ if($o -match 'ISSUE_RESULT=FAIL \(([^)]+)\)'){ $errv=$matches[1] } else { $errv='issue_mismatch' } }
            Finish $cmd $ok $errv $o; Log "발급 cmd=$cmd room=$room ok=$ok"
          }
        }
        elseif(@('master','clean','multi') -contains $kind){
          $o=Run-Issuer $OPMODE[$kind] $null
          $ok=($o -match 'ISSUE_RESULT=OK'); $errv=$null
          if(-not $ok){ if($o -match 'ISSUE_RESULT=FAIL \(([^)]+)\)'){ $errv=$matches[1] } else { $errv='issue_mismatch' } }
          Finish $cmd $ok $errv $o; Log "카드명령 cmd=$cmd kind=$kind ok=$ok"
        }
        elseif($OPMODE.ContainsKey($kind)){
          $o=Run-Issuer $OPMODE[$kind] $null
          if($kind -eq 'read_uid'){
            $ok=($o -match 'READ_RESULT=OK'); $errv=$null
            if(-not $ok){ if($o -match 'READ_RESULT=FAIL \(([^)]+)\)'){ $errv=$matches[1] } else { $errv='read_fail' } }
            Finish $cmd $ok $errv $o; Log "장치명령 cmd=$cmd kind=read_uid ok=$ok"
          } else {
            $fail=($o -match '응답 없음' -or $o -match 'Error' -or $o -match '불일치'); $errv=$null; if($fail){ $errv='op_fail' }
            Finish $cmd (-not $fail) $errv $o; Log "장치명령 cmd=$cmd kind=$kind ok=$(-not $fail)"
          }
        }
        else{ Finish $cmd $false ("bad_kind:"+$kind) $null; Log "알수없는 kind=$kind" }
      }catch{ Finish $cmd $false ("agent_exc:"+$_.Exception.Message) $null; Log "명령 예외 cmd=${cmd}: $($_.Exception.Message)" }
    }
  }catch{ Log "루프 오류: $($_.Exception.Message)" }
  Start-Sleep -Seconds 2
}
