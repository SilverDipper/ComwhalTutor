# Run from PowerShell 7. All paths are relative to this project or to the user's tool cache.
$ErrorActionPreference = 'Stop'
$cache = Join-Path $env:LOCALAPPDATA 'ComwhalBuild'
if (-not $env:JAVA_HOME) { $env:JAVA_HOME = Join-Path $cache 'jdk17.0.21_1' }
if (-not $env:ANDROID_HOME) { $env:ANDROID_HOME = Join-Path $cache 'sdk' }
$env:GRADLE_USER_HOME = Join-Path $cache 'cache'
$env:COMWHAL_OUT = Join-Path $cache 'out'
$env:PYTHONUTF8 = '1'
$gradle = Join-Path $cache 'gradle-8.10.2/bin/gradle.bat'
if (-not (Test-Path $gradle)) { $gradle = Join-Path $PSScriptRoot 'gradlew.bat' }
Push-Location (Split-Path $PSScriptRoot)
try {
    & .venv/Scripts/python.exe -B -m tools.mobile
    if ($LASTEXITCODE) { throw 'Base conversion failed' }
    & $gradle -p $PSScriptRoot --console plain assembleDebug testDebugUnitTest lintDebug
    if ($LASTEXITCODE) { throw 'Build or test failed' }
    $apk = Join-Path $env:COMWHAL_OUT 'outputs/apk/debug/app-debug.apk'
    & .venv/Scripts/python.exe -B -m tools.mobile_verify $apk
    if ($LASTEXITCODE) { throw 'Package audit failed' }
    & "$env:ANDROID_HOME/build-tools/35.0.0/apksigner.bat" verify --verbose $apk
    if ($LASTEXITCODE) { throw 'Signature verification failed' }
    $meta = Get-Content (Join-Path $env:COMWHAL_OUT 'outputs/apk/debug/output-metadata.json') -Raw | ConvertFrom-Json
    $version = $meta.elements[0].versionName
    $folder = Join-Path $PSScriptRoot 'dist'
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    Copy-Item -LiteralPath $apk -Destination "$folder/ComwhalTutor-Mobile-$version-debug.apk" -PassThru
} finally { Pop-Location }
