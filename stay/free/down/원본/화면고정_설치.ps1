# 숙소 화면 고정 도구 - 집지니 (https://jipjini.com/stay/free/)
# 주소 하나를 전체 화면으로 여는 바로가기를 바탕화면에 만든다.
# 원하면 컴퓨터를 켤 때 저절로 열리게 한다. 관리자 권한 없이 지금 사용자에게만 적용된다.
# 되돌리려면 「화면고정_되돌리기」를 실행한다.

$ErrorActionPreference = 'Stop'
trap { Write-Host ('문제가 생겨 멈췄습니다: ' + $_.Exception.Message); Write-Host '이 화면을 찍어 010-9806-0422 로 보내 주세요.'; exit 1 }
$표식 = 'jipjini-stay-screen'
$바로가기이름 = '숙소 화면 고정.lnk'
$기본주소 = 'https://jipjini.com/stay/'

# 바로가기에 이 도구의 표식이 있는지 본다. 한글 이름을 못 읽는 경우를 피해 임시 사본으로 읽는다.
function 우리것인가([string]$길) {
    $사본 = [IO.Path]::Combine([IO.Path]::GetTempPath(), 'jipjini_' + [Guid]::NewGuid().ToString('N') + '.lnk')
    try {
        Copy-Item -LiteralPath $길 -Destination $사본
        return ((New-Object -ComObject WScript.Shell).CreateShortcut($사본).Description -eq $표식)
    } catch {
        return $false
    } finally {
        if (Test-Path -LiteralPath $사본) { Remove-Item -LiteralPath $사본 }
    }
}

function 브라우저찾기 {
    foreach ($파일 in @('chrome.exe', 'msedge.exe')) {
        $후보 = @()
        foreach ($뿌리 in @('HKCU:', 'HKLM:')) {
            $칸 = Get-Item -Path ($뿌리 + '\Software\Microsoft\Windows\CurrentVersion\App Paths\' + $파일) -ErrorAction SilentlyContinue
            if ($칸) { $후보 += [string]$칸.GetValue('') }
        }
        $아래 = 'Google\Chrome\Application\chrome.exe'
        if ($파일 -eq 'msedge.exe') { $아래 = 'Microsoft\Edge\Application\msedge.exe' }
        foreach ($폴더 in @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:LOCALAPPDATA)) {
            if ($폴더) { $후보 += [IO.Path]::Combine($폴더, $아래) }
        }
        foreach ($길 in $후보) {
            $길 = $길.Trim('"')
            if ($길 -and (Test-Path -LiteralPath $길)) { return $길 }
        }
    }
    return $null
}

function 주소묻기 {
    foreach ($번 in 1..3) {
        $적은것 = [string](Read-Host ('띄울 주소를 적고 엔터를 누르세요. 그냥 엔터를 누르면 ' + $기본주소))
        $적은것 = $적은것.Trim()
        if (-not $적은것) { return $기본주소 }
        if ($적은것 -notmatch '^[A-Za-z][A-Za-z0-9+.\-]*://') { $적은것 = 'https://' + $적은것 }
        $주소 = $null
        if ([Uri]::TryCreate($적은것, [UriKind]::Absolute, [ref]$주소) -and
            (@('http', 'https') -contains $주소.Scheme) -and $주소.Host -and
            ($주소.AbsoluteUri -notmatch '["\s]')) {
            return $주소.AbsoluteUri
        }
        Write-Host '주소를 알아볼 수 없습니다. 예: https://jipjini.com/stay/'
    }
    return $null
}

Write-Host ''
Write-Host '숙소 화면 고정 도구'
Write-Host '주소 하나를 전체 화면으로 여는 바로가기를 만듭니다.'
Write-Host ''

$브라우저 = 브라우저찾기
if (-not $브라우저) {
    Write-Host '크롬이나 엣지를 찾지 못했습니다. 둘 중 하나를 설치한 뒤 다시 실행해 주세요.'
    return
}

$주소 = 주소묻기
if (-not $주소) {
    Write-Host '아무것도 만들지 않고 끝냅니다.'
    return
}

$바탕화면 = [IO.Path]::Combine([Environment]::GetFolderPath('Desktop'), $바로가기이름)
$시작폴더 = [IO.Path]::Combine([Environment]::GetFolderPath('Startup'), $바로가기이름)
foreach ($길 in @($바탕화면, $시작폴더)) {
    if ((Test-Path -LiteralPath $길) -and -not (우리것인가 $길)) {
        Write-Host ('같은 이름의 다른 바로가기가 있어 멈춥니다: ' + $길)
        return
    }
}

$자동 = ([string](Read-Host '컴퓨터를 켤 때 저절로 열까요? 네는 Y, 아니오는 엔터')).Trim()

# 이미 열린 브라우저가 있어도 전체 화면으로 뜨도록 전용 기록 폴더를 따로 쓴다.
$전용폴더 = [IO.Path]::Combine($env:LOCALAPPDATA, 'JipjiniStayScreen')
$인자 = '--kiosk "' + $주소 + '" --user-data-dir="' + $전용폴더 + '" --no-first-run --no-default-browser-check'
if ($브라우저 -like '*msedge.exe') { $인자 += ' --edge-kiosk-type=fullscreen' }

# 영문 이름으로 만든 뒤 한글 이름으로 옮긴다(윈도우 언어에 따라 한글 이름 저장이 막히는 것을 피한다).
$임시 = [IO.Path]::Combine([IO.Path]::GetTempPath(), 'jipjini_' + [Guid]::NewGuid().ToString('N') + '.lnk')
try {
    $바로가기 = (New-Object -ComObject WScript.Shell).CreateShortcut($임시)
    $바로가기.TargetPath = $브라우저
    $바로가기.Arguments = $인자
    $바로가기.Description = $표식
    $바로가기.Save()
    Copy-Item -LiteralPath $임시 -Destination $바탕화면 -Force
    if ($자동 -match '^(y|Y|네|예|ㅛ)$') {
        Copy-Item -LiteralPath $임시 -Destination $시작폴더 -Force
    } elseif (Test-Path -LiteralPath $시작폴더) {
        Remove-Item -LiteralPath $시작폴더
    }
} finally {
    if (Test-Path -LiteralPath $임시) { Remove-Item -LiteralPath $임시 }
}

Write-Host ''
Write-Host '바탕화면에 「숙소 화면 고정」 바로가기를 만들었습니다.'
Write-Host ('여는 주소: ' + $주소)
if (Test-Path -LiteralPath $시작폴더) { Write-Host '컴퓨터를 켜고 로그인하면 저절로 열립니다.' } else { Write-Host '저절로 열리지는 않습니다. 바로가기를 두 번 누르면 열립니다.' }
Write-Host '전체 화면을 닫을 때는 자판에서 Alt 와 F4 를 함께 누릅니다. 자판을 꽂아 두고 먼저 시험해 보세요.'
Write-Host '되돌리려면 「화면고정_되돌리기」를 실행하세요.'
