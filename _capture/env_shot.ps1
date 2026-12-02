$ErrorActionPreference = 'SilentlyContinue'
$OutputEncoding = [Console]::OutputEncoding = [Text.Encoding]::UTF8
$host.UI.RawUI.WindowTitle = 'UV-ENV-CONFIG'
try {
  $b = $host.UI.RawUI.BufferSize; $b.Width = 150; $b.Height = 400; $host.UI.RawUI.BufferSize = $b
  $w = $host.UI.RawUI.WindowSize; $w.Width = 150; $w.Height = 32; $host.UI.RawUI.WindowSize = $w
} catch {}
Clear-Host
$env:Path = "C:\Users\27096\.local\bin;$env:Path"
$H = $env:USERPROFILE

Write-Host '  uv 安装 + 环境变量配置验证   (Windows 11 / PowerShell 5.1)' -ForegroundColor Cyan
Write-Host 'PS> uv --version' -ForegroundColor Yellow
uv --version
Write-Host 'PS> [Environment]::GetEnvironmentVariables("User")   # UV_* 永久用户变量' -ForegroundColor Yellow
[Environment]::GetEnvironmentVariables('User').GetEnumerator() |
  Where-Object { $_.Name -like 'UV_*' } | Sort-Object Name |
  Format-Table @{n='Name';e={$_.Name}}, @{n='Value';e={$_.Value -replace [regex]::Escape($H),'~'}} -AutoSize |
  Out-String -Width 200 | Write-Host
Write-Host 'PS> uv python list --only-installed   # 仅 uv 托管的 3.11 / 3.12 / 3.13' -ForegroundColor Yellow
uv python list --only-installed |
  Where-Object { $_ -match '\.local\\share\\uv\\python' -or $_ -match '\.local\\bin\\python3' } |
  ForEach-Object { $_ -replace [regex]::Escape($H), '~' } | Write-Host
