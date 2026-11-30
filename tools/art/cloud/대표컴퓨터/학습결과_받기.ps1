# 대표 컴퓨터: 새 학습 결과(초안 릴리스 lora-jjprop_*)를 D:\art_train\학습\ 으로 받음 (창 없이: 학습결과_받기.vbs)
# 작업 스케줄러에 30분마다 등록해 두면 끝나는 대로 저절로 들어옴. 이미 받은 것은 건너뜀.
$ErrorActionPreference = "Continue"
$Repo = "thecloudstay/jipjini-site"
$Dest = "D:\art_train\학습"
$Log = Join-Path $Dest "클라우드_기록.txt"
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
$rels = gh api "repos/$Repo/releases?per_page=50" | ConvertFrom-Json
foreach ($r in $rels) {
  if ($r.tag_name -notlike "lora-jjprop_*") { continue }
  $dir = Join-Path $Dest ($r.tag_name -replace '^lora-', '')
  if (Test-Path (Join-Path $dir "train_config.json")) { continue }
  New-Item -ItemType Directory -Force -Path $dir | Out-Null
  foreach ($a in $r.assets) {
    # 초안 릴리스는 내려받기 주소가 막혀 있어 자산 번호로 받는다
    $out = Join-Path $dir $a.name
    Start-Process -FilePath "gh" -ArgumentList @("api", "-H", "Accept: application/octet-stream", "repos/$Repo/releases/assets/$($a.id)") `
      -RedirectStandardOutput $out -NoNewWindow -Wait
  }
  Add-Content -Path $Log -Value ("{0} 결과 받음: {1} ({2}개)" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $dir, $r.assets.Count) -Encoding UTF8
}
