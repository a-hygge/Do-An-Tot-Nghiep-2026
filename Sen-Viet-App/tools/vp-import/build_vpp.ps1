# Nhập các sơ đồ PlantUML (docs/report/src/uml/*.puml) vào một project Visual Paradigm (.vpp) bằng dòng lệnh.
# Cần: Visual Paradigm 18 + PlantUML-VP-Plugin (plugins.plantUML), và đã đóng project trong giao diện VP.
# Dùng: powershell -File build_vpp.ps1 -Base blank.vpp -Out sen-viet.vpp
param(
  [Parameter(Mandatory = $true)][string]$Base,
  [Parameter(Mandatory = $true)][string]$Out,
  [string]$PumlDir = (Join-Path $PSScriptRoot "..\..\docs\report\src\uml"),
  [string]$VpHome = "C:\Program Files\Visual Paradigm 18.0"
)
$ErrorActionPreference = "Continue"
$env:HEADLESS = "true"
$stage = Join-Path ([IO.Path]::GetTempPath()) "vp_stage"
Copy-Item $Base $Out -Force
$files = Get-ChildItem $PumlDir -Filter *.puml | Sort-Object Name
$k = 0
foreach ($f in $files) {
  $k++
  # Tên phần tử trùng nhau giữa các sơ đồ làm VP hỏi đổi tên (lỗi ở chế độ không giao diện), nên thêm k ký tự rộng-bằng-0
  # vào cuối tên các phần tử có khai báo; nhìn không khác nhưng là tên riêng của từng sơ đồ.
  $zw = [string]([char]0x200B) * $k
  Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
  New-Item -ItemType Directory $stage | Out-Null
  $text = [IO.File]::ReadAllText($f.FullName, [Text.Encoding]::UTF8)
  $text = [regex]::Replace($text, '(?m)^(\s*(?:actor|participant|usecase|component|class|node|artifact|rectangle)\s+"[^"]+?)"', ('$1' + $zw + '"'))
  [IO.File]::WriteAllText((Join-Path $stage $f.Name), $text, (New-Object Text.UTF8Encoding($false)))
  Copy-Item $Out "$Out.prev" -Force
  Push-Location "$VpHome\scripts"
  $o = & ".\Plugin.bat" -project $Out -pluginid "plugins.plantUML" -pluginargs -action import -path $stage 2>&1 | Out-String
  $n = & ".\Plugin.bat" -project $Out -pluginid "plugins.plantUML" -pluginargs -action export -list 2>&1 | Select-String "Diagram Count: (\d+)" | ForEach-Object { $_.Matches[0].Groups[1].Value }
  Pop-Location
  if ([int]$n -lt $k) { Write-Host "FAIL  $($f.Name) (diagram count $n)"; Copy-Item "$Out.prev" $Out -Force; $k-- } else { Write-Host "OK    $($f.Name) (diagram count $n)" }
}
Remove-Item "$Out.prev" -Force -ErrorAction SilentlyContinue
Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
