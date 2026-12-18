# 집지니 독립 키오스크 에이전트
# 벤디트 없이: 집지니 슈퍼베이스를 2초마다 들여다보고, 발급 명령이 있으면
# 웅진 인코더(로컬 TCP)로 바로 카드를 발급한다. 10초마다 "살아있음" 신호를 올린다.
# 창 없이 백그라운드로 돈다(install.bat 가 숨김 예약 작업으로 등록).

$ErrorActionPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$cfg   = Get-Content "$PSScriptRoot\agent.config.json" -Raw | ConvertFrom-Json
$base  = $cfg.supabaseUrl.TrimEnd('/')
$anon  = $cfg.anonKey
$kiosk = $cfg.kioskId
$wjHost= $cfg.woongjinHost
$wjPort= [int]$cfg.woongjinPort
$logf  = "$PSScriptRoot\agent.log"

$H = @{ apikey = $anon; Authorization = "Bearer $anon"; 'Content-Type' = 'application/json' }

function Log($m){ try{ "$("{0:yyyy-MM-dd HH:mm:ss}" -f (Get-Date))  $m" | Out-File -Append -Encoding utf8 $logf }catch{} }

# 자동 업데이트 — 켜질 때와 몇 시간마다 최신 에이전트를 받아 바뀌었으면 교체 후 재시작
function Update-Self(){
  if([string]::IsNullOrWhiteSpace($cfg.updateUrl)){ return }
  try{
    $me  = Join-Path $PSScriptRoot 'jjkiosk-agent.ps1'
    $cur = Get-Content $me -Raw
    $new = (Invoke-WebRequest -UseBasicParsing -Uri ($cfg.updateUrl + '?t=' + [DateTimeOffset]::Now.ToUnixTimeSeconds())).Content
    if($new -and $new.Length -gt 300 -and $new -ne $cur){
      Set-Content -Path $me -Value $new -Encoding UTF8
      Log "자동 업데이트 적용 -> 재시작"
      Start-Process powershell -ArgumentList "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$me`""
      exit
    }
  }catch{ Log "업데이트 확인 실패: $($_.Exception.Message)" }
}

# 웅진 인코더로 발급 프레임 전송 (STX + ASCII(payload) + ETX, 4회)
function Issue-Key($room, $checkout){
  $now = Get-Date -Format 'yyyyMMddHHmm'
  if([string]::IsNullOrWhiteSpace($checkout)){ $checkout = (Get-Date).AddDays(7).ToString('yyyyMMddHHmm') }
  $payload = "0203I|R$room|P00|Nduck|D$now|O$checkout"
  $body = New-Object System.Collections.Generic.List[byte]
  $body.Add([byte]0x02)
  foreach($b in [Text.Encoding]::ASCII.GetBytes($payload)){ $body.Add($b) }
  $body.Add([byte]0x03)
  $buf = $body.ToArray()
  $cli = New-Object Net.Sockets.TcpClient
  $cli.Connect($wjHost, $wjPort)
  $ns = $cli.GetStream()
  for($i=0;$i -lt 4;$i++){ $ns.Write($buf,0,$buf.Length); $ns.Flush(); Start-Sleep -Milliseconds 120 }
  Start-Sleep -Milliseconds 300
  $ns.Close(); $cli.Close()
  Log "ISSUE room=$room checkout=$checkout 전송완료"
}

function Beat(){
  $info = @{ wjPort=$wjPort; ver='1' } | ConvertTo-Json -Compress
  $b = "{""kiosk"":""$kiosk"",""last_seen"":""$((Get-Date).ToUniversalTime().ToString('o'))"",""info"":$info}"
  $hh = $H.Clone(); $hh['Prefer']='resolution=merge-duplicates'
  Invoke-RestMethod -Method Post -Uri "$base/rest/v1/kiosk_beat?on_conflict=kiosk" -Headers $hh -Body $b | Out-Null
}

Log "에이전트 시작 kiosk=$kiosk 웅진=$wjHost`:$wjPort"
Update-Self
$lastBeat = (Get-Date).AddMinutes(-1)
$lastUpd  = Get-Date

while($true){
  if(((Get-Date) - $lastUpd).TotalHours -ge 3){ Update-Self; $lastUpd = Get-Date }
  try{
    $url  = "$base/rest/v1/kiosk_cmd?kiosk=eq.$kiosk&status=eq.pending&order=created_at.asc&limit=5"
    $cmds = Invoke-RestMethod -Method Get -Uri $url -Headers $H
    foreach($c in $cmds){
      $status='done'; $err=$null
      try{ Issue-Key $c.room $c.checkout }catch{ $status='error'; $err=($_.Exception.Message); Log "오류 room=$($c.room): $err" }
      $patch = @{ status=$status; result=$err; updated_at=((Get-Date).ToUniversalTime().ToString('o')) } | ConvertTo-Json -Compress
      $pu = $H.Clone(); $pu['Prefer']='return=minimal'
      Invoke-RestMethod -Method Patch -Uri "$base/rest/v1/kiosk_cmd?id=eq.$($c.id)" -Headers $pu -Body $patch | Out-Null
    }
  }catch{ Log "폴링 오류: $($_.Exception.Message)" }

  if(((Get-Date) - $lastBeat).TotalSeconds -ge 10){ try{ Beat }catch{ Log "beat 오류: $($_.Exception.Message)" }; $lastBeat = Get-Date }
  Start-Sleep -Seconds 2
}
