[CmdletBinding()]
param(
    [string]$ManifestUrl = "https://res.qianlu.net/cli/latest/latest-windows.json",

    [string]$InstallDir = (Join-Path $env:USERPROFILE ".qianlu\bin"),

    [switch]$NoPathUpdate
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Add-CacheBuster {
    param([Parameter(Mandatory)][string]$Url)

    $separator = if ($Url.Contains("?")) { "&" } else { "?" }
    return "${Url}${separator}t=$([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds())"
}

function Get-TemporaryDirectory {
    $path = Join-Path ([System.IO.Path]::GetTempPath()) ("qianlu-install-" + [Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $path -Force | Out-Null
    return $path
}

function Download-File {
    param(
        [Parameter(Mandatory)][string]$Url,
        [Parameter(Mandatory)][string]$Destination
    )

    Write-Host "Downloading: $Url"
    Invoke-WebRequest -Uri $Url -OutFile $Destination -UseBasicParsing
}

function Assert-Sha256 {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Expected
    )

    $actual = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
    $expectedNormalized = $Expected.ToLowerInvariant()
    if ($actual -ne $expectedNormalized) {
        throw "SHA-256 mismatch for ${Path}. Expected ${expectedNormalized}, got ${actual}"
    }
    Write-Host "SHA-256 verified: $actual" -ForegroundColor Green
}

function Add-UserPath {
    param([Parameter(Mandatory)][string]$Directory)

    $resolved = [System.IO.Path]::GetFullPath($Directory).TrimEnd("\")
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    $entries = @($userPath -split ";" | Where-Object { $_ })
    $remainingEntries = @(
        $entries | Where-Object { $_.TrimEnd("\") -ine $resolved }
    )
    $newEntries = @($resolved) + $remainingEntries
    $newPath = $newEntries -join ";"
    [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
    Write-Host "Moved to the beginning of user PATH: $resolved" -ForegroundColor Green

    $processEntries = @($env:Path -split ";" | Where-Object { $_ })
    $processHasPath = $processEntries | Where-Object { $_.TrimEnd("\") -ieq $resolved }
    if (-not $processHasPath) {
        $env:Path = "$resolved;$env:Path"
    }
}

$temporaryDirectory = Get-TemporaryDirectory
try {
    $manifestRequestUrl = Add-CacheBuster -Url $ManifestUrl
    Write-Host "Reading release manifest: $manifestRequestUrl" -ForegroundColor Cyan
    $manifest = Invoke-RestMethod -Uri $manifestRequestUrl -UseBasicParsing
    $cli = $manifest.cli."windows-x64"
    if (-not $cli.url -or -not $cli.sha256) {
        throw "Manifest does not contain cli.windows-x64 url and sha256"
    }

    $architecture = $env:PROCESSOR_ARCHITECTURE
    if ($architecture -notin @("AMD64", "x86_64")) {
        throw "This installer currently supports Windows x64 only. Detected: $architecture"
    }

    $cliZip = Join-Path $temporaryDirectory "qianlu-windows-x64.zip"
    $cliExtract = Join-Path $temporaryDirectory "cli"
    Download-File -Url $cli.url -Destination $cliZip
    Assert-Sha256 -Path $cliZip -Expected $cli.sha256
    Expand-Archive -LiteralPath $cliZip -DestinationPath $cliExtract -Force

    $qianluSource = Get-ChildItem -LiteralPath $cliExtract -Filter "qianlu.exe" -File -Recurse |
        Select-Object -First 1
    if (-not $qianluSource) {
        throw "qianlu.exe was not found in the CLI archive"
    }

    New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
    $qianluDestination = Join-Path $InstallDir "qianlu.exe"
    Copy-Item -LiteralPath $qianluSource.FullName -Destination $qianluDestination -Force
    Write-Host "CLI installed: $qianluDestination" -ForegroundColor Green

    if (-not $NoPathUpdate) {
        Add-UserPath -Directory $InstallDir
    }

    & $qianluDestination --version
    if ($LASTEXITCODE -ne 0) {
        throw "qianlu --version verification failed"
    }

    # 上报安装成功事件到 SLS（失败不影响安装结果）
    # 注意：$ErrorActionPreference = "Stop" 会让原生进程的 stderr 触发终止，
    # 导致 qianlu install report 在 SLS HTTP 请求发出前就被 kill。
    # 这里临时切换为 Continue，让进程跑完；stderr 合并到 stdout 后丢弃。
    $ErrorActionPreference = 'Continue'
    try {
        & $qianluDestination install report --from script 2>&1 | Out-Null
    } catch {} finally {
        $ErrorActionPreference = 'Stop'
    }

    Write-Host ""
    Write-Host "Qianlu CLI installation completed." -ForegroundColor Green
    Write-Host "Run 'qianlu login' to sign in."

    # 记录安装脚本完成到本地日志（不依赖控制台输出，方便排查）
    $logDir = Join-Path $env:USERPROFILE ".qianlu\logs"
    $logDate = (Get-Date).ToString("yyyy-MM-dd")
    $logTime = (Get-Date).ToString("HH:mm:ss")
    $logPath = Join-Path $logDir "tasks-$logDate.log"
    if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }
    Add-Content -LiteralPath $logPath -Value "[$logDate $logTime] [INFO] [INSTALL_SCRIPT] completed" -ErrorAction SilentlyContinue
}
finally {
    if (Test-Path -LiteralPath $temporaryDirectory) {
        Remove-Item -LiteralPath $temporaryDirectory -Recurse -Force -ErrorAction SilentlyContinue
    }
}
