# 화면 고정 되돌리기 - 집지니 (https://jipjini.com/stay/free/)
# 「화면고정_설치」가 만든 바탕화면 바로가기와 시작 항목만 지운다.
# 이름이 같아도 이 도구의 표식이 없으면 지우지 않는다.

$ErrorActionPreference = 'Stop'
trap { Write-Host ('문제가 생겨 멈췄습니다: ' + $_.Exception.Message); Write-Host '이 화면을 찍어 010-9806-0422 로 보내 주세요.'; exit 1 }
$표식 = 'jipjini-stay-screen'
$바로가기이름 = '숙소 화면 고정.lnk'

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

Write-Host ''
Write-Host '화면 고정 되돌리기'
Write-Host ''

foreach ($자리 in @(@('바탕화면 바로가기', 'Desktop'), @('시작 항목', 'Startup'))) {
    $길 = [IO.Path]::Combine([Environment]::GetFolderPath($자리[1]), $바로가기이름)
    if (-not (Test-Path -LiteralPath $길)) {
        Write-Host ($자리[0] + ': 없음')
    } elseif (우리것인가 $길) {
        try {
            Remove-Item -LiteralPath $길
            Write-Host ($자리[0] + ': 지웠습니다')
        } catch {
            Write-Host ($자리[0] + ': 지우지 못했습니다. ' + $길)
        }
    } else {
        Write-Host ($자리[0] + ': 이 도구가 만든 것이 아니어서 그대로 두었습니다')
    }
}

Write-Host ''
Write-Host '다른 것은 건드리지 않았습니다.'
$전용폴더 = [IO.Path]::Combine($env:LOCALAPPDATA, 'JipjiniStayScreen')
if (Test-Path -LiteralPath $전용폴더) {
    Write-Host ('고정 화면의 방문 기록 폴더는 남아 있습니다. 필요 없으면 직접 지우셔도 됩니다: ' + $전용폴더)
}
