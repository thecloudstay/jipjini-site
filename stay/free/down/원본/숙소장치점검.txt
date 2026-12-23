# 숙소 장치 점검 도구 - 집지니 (https://jipjini.com/stay/free/)
# 이 컴퓨터의 장치 정보 9가지를 읽어 바탕화면에 글 파일 하나로 저장한다.
# 설정을 바꾸지 않는다. 점검 내용을 어디로도 보내지 않는다.
# 인터넷 응답 시간을 재려고 jipjini.com 첫 화면에 3번 접속한다(점검 내용은 싣지 않는다).

$ErrorActionPreference = 'Stop'
$시작 = [DateTime]::Now
$줄들 = New-Object System.Collections.ArrayList

function 적기([string]$글) { [void]$줄들.Add($글) }

# 장치 이름에 섞인 사용자 이름, 컴퓨터 이름, 공유 컴퓨터 이름을 가린다.
$가릴말 = @($env:USERNAME, $env:COMPUTERNAME)
if ($env:USERPROFILE) { $가릴말 += [IO.Path]::GetFileName($env:USERPROFILE) }
$가릴말 = @($가릴말 | Where-Object { $_ -and $_.Length -ge 2 } | Select-Object -Unique | Sort-Object -Property Length -Descending)

function 가리기([string]$글) {
    if (-not $글) { return '(이름 없음)' }
    $글 = [regex]::Replace($글, '\\\\[^\\\s]+', '\\(가림)')
    foreach ($말 in $가릴말) {
        $글 = [regex]::Replace($글, [regex]::Escape($말), '(가림)', 'IgnoreCase')
    }
    return $글.Trim()
}

# 한 항목이 실패해도 나머지는 계속 읽는다.
function 항목([string]$제목, [scriptblock]$할일) {
    Write-Host ('  ' + $제목)
    적기 ''
    적기 $제목
    try {
        $결과 = @(& $할일 | Where-Object { $_ })
        if ($결과.Count -eq 0) { 적기 '  없음' }
        foreach ($한줄 in $결과) { 적기 ('  ' + $한줄) }
    } catch {
        적기 '  읽지 못했습니다'
    }
}

$장치목록 = @()
$장치읽음 = $false
try {
    $장치목록 = @(Get-CimInstance -ClassName Win32_PnPEntity)
    $장치읽음 = $true
} catch { }

function 장치이름([string[]]$종류) {
    if (-not $장치읽음) { throw '장치 목록을 읽지 못함' }
    $장치목록 | Where-Object { $종류 -contains $_.PNPClass -and $_.Present -ne $false } |
        ForEach-Object { 가리기 $_.Name } | Sort-Object -Unique
}

Write-Host ''
Write-Host '숙소 장치 점검을 시작합니다. 읽기만 하고, 아무것도 바꾸지 않습니다.'
Write-Host ''

적기 '숙소 장치 점검 결과'
적기 ('점검한 때: ' + $시작.ToString('yyyy-MM-dd HH:mm'))
적기 '사용자 이름과 컴퓨터 이름은 (가림)으로 바꿔 적습니다.'

항목 '[1] 윈도우' {
    $윈도우 = Get-CimInstance -ClassName Win32_OperatingSystem
    $윈도우.Caption + ' / 빌드 ' + $윈도우.BuildNumber + ' / ' + $윈도우.OSArchitecture
    '파워셸 ' + $PSVersionTable.PSVersion.ToString()
}

항목 '[2] 화면 해상도' {
    Get-CimInstance -ClassName Win32_VideoController |
        Where-Object { $_.CurrentHorizontalResolution } |
        ForEach-Object { '' + $_.CurrentHorizontalResolution + ' x ' + $_.CurrentVerticalResolution + ' (' + (가리기 $_.Name) + ')' }
}

항목 '[3] 직렬 포트' {
    $포트들 = @([System.IO.Ports.SerialPort]::GetPortNames() | Sort-Object -Unique)
    foreach ($포트 in $포트들) {
        $맞는것 = @($장치목록 | Where-Object { $_.Name -and $_.Name.Contains('(' + $포트 + ')') })
        if ($맞는것.Count -gt 0) { $포트 + ' : ' + (가리기 $맞는것[0].Name) } else { $포트 + ' : 이름을 찾지 못함' }
    }
}

항목 '[4] 프린터' {
    Get-CimInstance -ClassName Win32_Printer | ForEach-Object {
        $표시 = ''
        if ($_.Default) { $표시 = ' (기본 프린터)' }
        (가리기 $_.Name) + $표시
    }
}

항목 '[5] 카드 리더' { 장치이름 @('SmartCardReader') }

항목 '[6] 카메라·스캐너' { 장치이름 @('Camera', 'Image') }

항목 '[7] 인터넷' {
    if (-not [System.Net.NetworkInformation.NetworkInterface]::GetIsNetworkAvailable()) {
        '연결 안 됨'
        return
    }
    '연결된 통신망 있음'
    [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.ServicePointManager]::SecurityProtocol -bor [System.Net.SecurityProtocolType]::Tls12
    foreach ($번 in 1..3) {
        $시계 = [System.Diagnostics.Stopwatch]::StartNew()
        try {
            $요청 = [System.Net.WebRequest]::Create('https://jipjini.com/')
            $요청.Method = 'HEAD'
            $요청.Timeout = 10000
            $응답 = $요청.GetResponse()
            $응답.Close()
            'jipjini.com 응답 ' + $번 + '번째: ' + $시계.ElapsedMilliseconds + '밀리초'
        } catch {
            'jipjini.com 응답 ' + $번 + '번째: 실패'
            break
        }
    }
}

항목 '[8] 디스크 남은 용량' {
    Get-CimInstance -ClassName Win32_LogicalDisk -Filter 'DriveType=3' | Where-Object { $_.Size } | ForEach-Object {
        $_.DeviceID + ' 남음 ' + [math]::Round($_.FreeSpace / 1GB, 1) + '기가 / 전체 ' + [math]::Round($_.Size / 1GB, 1) + '기가'
    }
}

항목 '[9] 시작프로그램 (이름만)' {
    $이름들 = @()
    foreach ($자리 in @(
        'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run',
        'HKLM:\Software\Microsoft\Windows\CurrentVersion\Run',
        'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run')) {
        $칸 = Get-Item -Path $자리 -ErrorAction SilentlyContinue
        if ($칸) { $이름들 += @($칸.Property) }
    }
    foreach ($폴더 in @([Environment]::GetFolderPath('Startup'), [Environment]::GetFolderPath('CommonStartup'))) {
        if ($폴더 -and (Test-Path -LiteralPath $폴더)) {
            $이름들 += @(Get-ChildItem -LiteralPath $폴더 | Where-Object { $_.Name -ne 'desktop.ini' } | ForEach-Object { $_.BaseName })
        }
    }
    $이름들 | Where-Object { $_ } | ForEach-Object { 가리기 $_ } | Sort-Object -Unique
}

적기 ''
적기 ('점검에 걸린 시간: ' + [math]::Round(([DateTime]::Now - $시작).TotalSeconds, 1) + '초')
적기 ''
적기 '----------------------------------------'
적기 '이 파일을 010-9806-0422 로 보내 주시면 무료로 진단해 드립니다.'
적기 '파일을 붙이기 어려우면 이 화면을 휴대폰으로 찍어 문자로 보내셔도 됩니다.'
적기 '숙소 이름과 객실 수를 함께 적어 주세요.'

$파일이름 = '숙소장치점검_' + $시작.ToString('yyyy-MM-dd_HHmm') + '.txt'
$내용 = ($줄들 -join "`r`n") + "`r`n"
$저장됨 = $null
foreach ($폴더 in @([Environment]::GetFolderPath('Desktop'), [IO.Path]::GetTempPath())) {
    if (-not $폴더) { continue }
    try {
        $길 = [IO.Path]::Combine($폴더, $파일이름)
        [IO.File]::WriteAllText($길, $내용, (New-Object System.Text.UTF8Encoding($true)))
        $저장됨 = $길
        break
    } catch { }
}

Write-Host ''
if ($저장됨) {
    Write-Host ('저장했습니다: ' + $저장됨)
    Write-Host '이 파일을 010-9806-0422 로 보내 주시면 무료로 진단해 드립니다.'
    try { Start-Process -FilePath 'notepad.exe' -ArgumentList ('"' + $저장됨 + '"') } catch { }
} else {
    Write-Host '파일을 저장하지 못했습니다. 아래 내용을 휴대폰으로 찍어 010-9806-0422 로 보내 주세요.'
    Write-Host $내용
}
