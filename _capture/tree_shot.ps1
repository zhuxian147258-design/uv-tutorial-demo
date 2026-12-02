$ErrorActionPreference = 'SilentlyContinue'
$OutputEncoding = [Console]::OutputEncoding = [Text.Encoding]::UTF8
$host.UI.RawUI.WindowTitle = 'UV-SYNC-TREE'
try {
  $b = $host.UI.RawUI.BufferSize; $b.Width = 150; $b.Height = 400; $host.UI.RawUI.BufferSize = $b
  $w = $host.UI.RawUI.WindowSize; $w.Width = 150; $w.Height = 38; $host.UI.RawUI.WindowSize = $w
} catch {}
Clear-Host
$env:Path = "C:\Users\27096\.local\bin;$env:Path"
$env:UV_CACHE_DIR = "$env:USERPROFILE\.local\share\uv\cache"
$env:UV_DEFAULT_INDEX = 'https://pypi.tuna.tsinghua.edu.cn/simple'
Set-Location 'C:\deep seek\uv-demo'

Write-Host '======================================================================' -ForegroundColor DarkCyan
Write-Host '  uv sync 同步依赖 + 依赖树        C:\deep seek\uv-demo' -ForegroundColor Cyan
Write-Host '======================================================================' -ForegroundColor DarkCyan
Write-Host ''
Write-Host 'PS> uv sync' -ForegroundColor Yellow
uv sync
Write-Host ''
Write-Host 'PS> uv tree --depth 1' -ForegroundColor Yellow
uv tree --depth 1
Write-Host ''
Write-Host 'PS> .venv\Scripts\python.exe --version ; (uv pip list | Measure-Object -Line).Lines' -ForegroundColor Yellow
& '.venv\Scripts\python.exe' --version
"site-packages 包数: " + ((uv pip list | Measure-Object -Line).Lines - 2)
Write-Host ''
