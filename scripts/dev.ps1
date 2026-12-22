[CmdletBinding()]
param(
    [Parameter(Mandatory, Position = 0)]
    [ValidateSet('setup', 'check', 'run', 'stop', 'backup', 'restore')]
    [string]$Action,
    [Parameter(Position = 1)]
    [ValidateSet('all', 'backend', 'data', 'worker', 'frontend', 'web', 'admin', 'android', 'staging')]
    [string]$Target = 'all',
    [string]$Archive
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$OriginalGradleHome = $env:GRADLE_USER_HOME
$Python = Join-Path $Root '.venv\Scripts\python.exe'

function Invoke-RokanTool([string]$Tool) {
    & $Tool @args
    if ($LASTEXITCODE -ne 0) {
        throw "$Tool failed with exit code $LASTEXITCODE."
    }
}

function Get-RokanFlutterBin {
    if ($env:FLUTTER_ROOT) { return (Join-Path $env:FLUTTER_ROOT 'bin') }
    $flutter = Get-Command flutter.bat -ErrorAction SilentlyContinue
    if ($flutter) { return (Split-Path -Parent $flutter.Source) }
    $local = Join-Path $env:LOCALAPPDATA 'ROKAN\flutter\bin'
    if (Test-Path -LiteralPath "$local\flutter.bat") { return $local }
    throw 'Install Flutter and set FLUTTER_ROOT or add flutter\bin to PATH.'
}

if ($Action -eq 'stop' -and $Target -notin 'data', 'staging') {
    throw 'Only data and staging support stop.'
}
if ($Action -in 'backup', 'restore' -and $Target -ne 'staging') {
    throw 'Backup and restore apply only to staging.'
}
if (($Action -eq 'restore') -ne [bool]$Archive) {
    throw 'Supply -Archive only for restore staging.'
}
if ($Action -eq 'run' -and $Target -in 'all', 'frontend') {
    throw 'Run a single target: staging, data, worker, backend, web, admin or android.'
}
if ($Action -ne 'run' -and $Target -eq 'worker') {
    throw 'Use the data target to set up or check the worker.'
}
if ($Action -ne 'run' -and $Target -in 'web', 'admin') {
    throw 'Use the frontend target to set up or check both React apps.'
}

Push-Location -LiteralPath $Root
try {
    if ($Action -eq 'setup' -and $Target -in 'all', 'backend', 'data', 'staging') {
        if (-not (Test-Path -LiteralPath $Python)) {
            Invoke-RokanTool python.exe -m venv .venv
        }
        Invoke-RokanTool $Python -m pip install -r backend/requirements.txt
    }

    if ($Action -eq 'check' -and $Target -in 'all', 'backend') {
        Invoke-RokanTool $Python backend/manage.py check
        Invoke-RokanTool $Python backend/manage.py makemigrations --check --dry-run
        Invoke-RokanTool $Python backend/manage.py test rokan jobs vault accounts
        Invoke-RokanTool $Python backend/build.py
        Invoke-RokanTool $Python backend/dist/rokan.pyz check
    }

    if ($Target -in 'all', 'data' -or ($Target -eq 'staging' -and $Action -eq 'setup')) {
        switch ($Action) {
            setup { Invoke-RokanTool $Python scripts/install_data_tools.py }
            check { Invoke-RokanTool $Python -u scripts/local_data.py check }
            run { Invoke-RokanTool $Python -u scripts/local_data.py run }
            stop { Invoke-RokanTool $Python -u scripts/local_data.py stop }
        }
    }

    if ($Action -eq 'run' -and $Target -in 'backend', 'worker') {
        [string[]]$command = if ($Target -eq 'worker') { @('runworker') } else {
            @('runserver', '127.0.0.1:8000', '--noreload')
        }
        if (-not $env:ROKAN_DB_NAME -and (Test-Path "$env:LOCALAPPDATA\ROKAN\data\client.json")) {
            Invoke-RokanTool $Python -u scripts/local_data.py manage @command
        } elseif ($Target -eq 'worker' -and -not $env:ROKAN_DB_NAME) {
            throw 'Start scripts/dev.ps1 run data first or set ROKAN_DB_NAME.'
        } else {
            Invoke-RokanTool $Python -u backend/manage.py @command
        }
    }

    if ($Target -in 'all', 'frontend', 'web', 'admin' -or ($Target -eq 'staging' -and $Action -eq 'setup')) {
        switch ($Action) {
            setup { Invoke-RokanTool npm.cmd ci }
            check { Invoke-RokanTool npm.cmd run check }
            run { Invoke-RokanTool npm.cmd run "dev:$Target" }
        }
    }

    if ($Target -eq 'staging' -and $Action -ne 'setup') {
        if ($Action -in 'run', 'check', 'restore') {
            Invoke-RokanTool $Python backend/build.py
            Invoke-RokanTool npm.cmd run build
        }
        if ($Action -eq 'restore') {
            Invoke-RokanTool $Python -u scripts/staging.py restore $Archive
        } else {
            Invoke-RokanTool $Python -u scripts/staging.py $Action
        }
    } elseif ($Target -eq 'all' -and $Action -eq 'check') {
        Invoke-RokanTool $Python -u scripts/staging.py check
    }

    if ($Target -in 'all', 'android') {
        $bin = Get-RokanFlutterBin
        $flutter = Join-Path $bin 'flutter.bat'
        $localGradle = Join-Path $env:LOCALAPPDATA 'ROKAN\gradle'
        if (-not $OriginalGradleHome -and (Test-Path -LiteralPath $localGradle -PathType Container)) {
            $env:GRADLE_USER_HOME = $localGradle
        }
        Set-Location -LiteralPath 'apps/mobile'
        switch ($Action) {
            setup {
                & $flutter --no-version-check pub get --offline
                if ($LASTEXITCODE -ne 0) {
                    Invoke-RokanTool $flutter --no-version-check pub get
                }
            }
            check {
                Invoke-RokanTool "$bin\dart.bat" format --output=none --set-exit-if-changed lib test
                Invoke-RokanTool $flutter --no-version-check analyze --no-pub
                Invoke-RokanTool $flutter --no-version-check test --no-pub
                Invoke-RokanTool $flutter --no-version-check build apk --debug --no-pub
            }
            run {
                $adb = if ($env:ANDROID_HOME) { "$env:ANDROID_HOME\platform-tools\adb.exe" } else { 'adb.exe' }
                $serial = Invoke-RokanTool $adb get-serialno
                Invoke-RokanTool $adb -s $serial reverse tcp:8000 tcp:8000
                Invoke-RokanTool $flutter --no-version-check run -d $serial --no-pub
            }
        }
    }
} finally {
    $env:GRADLE_USER_HOME = $OriginalGradleHome
    Pop-Location
}
