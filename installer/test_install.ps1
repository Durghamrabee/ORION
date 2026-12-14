# Install and uninstall in an isolated test directory on CI only.
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:RUNNER_TEMP ('ORION install smoke ' + [guid]::NewGuid().ToString('N'))
$app = Join-Path $root 'app'
New-Item -ItemType Directory $root | Out-Null
$sentinel = Join-Path $root 'external-user-data.txt'
Set-Content $sentinel 'keep'
$setup = Join-Path $PSScriptRoot 'output\ORION-Setup-1.1.0-alpha1-x64.exe'
function Run-Wait($exe,$arguments) {
    $p = Start-Process -FilePath $exe -ArgumentList $arguments -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "$exe exit code $($p.ExitCode)" }
}
try {
    Run-Wait $setup @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/TASKS=""',('/DIR="'+$app+'"'))
    foreach ($file in @('orion_desktop.exe','flutter_windows.dll','runtime\python.exe','unins000.exe')) {
        if (!(Test-Path (Join-Path $app $file))) { throw "Missing installed file $file" }
    }
    & python (Join-Path $PSScriptRoot 'smoke.py') (Join-Path $app 'runtime\python.exe')
    if ($LASTEXITCODE -ne 0) { throw 'Installed RPC failed.' }
    # Confirm repair/reinstall is possible and the separate data path survives.
    Run-Wait $setup @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/TASKS=""',('/DIR="'+$app+'"'))
    & python (Join-Path $PSScriptRoot 'smoke.py') (Join-Path $app 'runtime\python.exe')
    if ($LASTEXITCODE -ne 0) { throw 'Reinstall RPC failed.' }
    Run-Wait (Join-Path $app 'unins000.exe') @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART')
    if (Test-Path (Join-Path $app 'orion_desktop.exe')) { throw 'Uninstall left application executable.' }
    if ((Get-Content $sentinel -Raw).Trim() -ne 'keep') { throw 'External data was changed.' }
    Write-Host 'Install, reinstall, embedded IPC, uninstall and external data preservation: OK'
} finally {
    if (Test-Path (Join-Path $app 'unins000.exe')) {
        Run-Wait (Join-Path $app 'unins000.exe') @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART')
    }
    Remove-Item $root -Recurse -Force
}
