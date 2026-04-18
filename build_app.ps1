param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"

Set-Location -Path $PSScriptRoot

Write-Host "==> 清理旧构建目录"
foreach ($path in @("build", "dist", "release")) {
    if (Test-Path -LiteralPath $path) {
        Remove-Item -LiteralPath $path -Recurse -Force
    }
}

Write-Host "==> 安装依赖"
& $Python -m pip install -r requirements.txt

Write-Host "==> 开始打包 EXE"
& $Python -m PyInstaller --noconfirm --clean --windowed --onefile --name todolist todolist.py

Write-Host "==> 归档产物"
New-Item -ItemType Directory -Path release | Out-Null
Copy-Item -LiteralPath "dist\\todolist.exe" -Destination "release\\todolist.exe" -Force

Write-Host "打包完成: release\\todolist.exe"
