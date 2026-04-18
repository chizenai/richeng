param(
    [string]$IsccPath = ""
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

if (-not (Test-Path -LiteralPath "release\\todolist.exe")) {
    throw "请先执行 .\\build_app.ps1 生成 release\\todolist.exe"
}

if ([string]::IsNullOrWhiteSpace($IsccPath)) {
    $defaultPaths = @(
        "${env:ProgramFiles(x86)}\\Inno Setup 6\\ISCC.exe",
        "${env:ProgramFiles}\\Inno Setup 6\\ISCC.exe"
    )
    $found = $defaultPaths | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if ($found) {
        $IsccPath = $found
    }
}

if ([string]::IsNullOrWhiteSpace($IsccPath) -or -not (Test-Path -LiteralPath $IsccPath)) {
    throw "未找到 Inno Setup 编译器 ISCC.exe。请安装 Inno Setup 6 或通过 -IsccPath 指定路径。"
}

& $IsccPath "installer.iss"
Write-Host "安装包构建完成: release\\TodoSetup.exe"
