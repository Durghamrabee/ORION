# Build on Windows x64 after Flutter release build. Python 3.14.11 is used only
# for this embedded distribution; source CLI compatibility remains 3.10+.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$stage = Join-Path $PSScriptRoot 'stage'
$output = Join-Path $PSScriptRoot 'output'
$release = Join-Path $root 'flutter_app\build\windows\x64\runner\Release'
$version = '3.14.11'
$sha256 = '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'
if (!(Test-Path (Join-Path $release 'orion_desktop.exe'))) {
    throw 'Build Flutter Windows release first.'
}
$actual = & python -c "import platform; print(platform.python_version())"
if ($LASTEXITCODE -ne 0 -or $actual -ne $version) { throw "Build requires Python $version." }
foreach ($dir in @($stage,$output)) {
    if (Test-Path $dir) { Remove-Item $dir -Recurse -Force }
    New-Item -ItemType Directory $dir | Out-Null
}
Copy-Item (Join-Path $release '*') $stage -Recurse -Force
$runtime = Join-Path $stage 'runtime'
New-Item -ItemType Directory $runtime | Out-Null
$zip = Join-Path $env:TEMP "orion-python-$version-embed-amd64.zip"
try {
    Invoke-WebRequest -Uri "https://www.python.org/ftp/python/$version/python-$version-embed-amd64.zip" -OutFile $zip
    if ((Get-FileHash $zip -Algorithm SHA256).Hash.ToLowerInvariant() -ne $sha256) {
        throw 'Embedded Python SHA-256 mismatch.'
    }
    Expand-Archive $zip -DestinationPath $runtime -Force
} finally { if (Test-Path $zip) { Remove-Item $zip -Force } }

# Vendored dependencies are installed by the build interpreter, not by the
# embedded runtime or on the owner's computer.
$packages = Join-Path $runtime 'Lib\site-packages'
New-Item -ItemType Directory $packages -Force | Out-Null
& python -m pip install --disable-pip-version-check --target $packages "$root[system,vision,vault,voice,documents,semantic,encryption,gpu]"
if ($LASTEXITCODE -ne 0) { throw 'Vendoring dependencies failed.' }
@('python314.zip','.','Lib\site-packages','import site') |
    Set-Content (Join-Path $runtime 'python314._pth') -Encoding ascii

# Flutter's desktop executable needs the app-local MSVC redistributable DLLs.
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$vs = & $vswhere -latest -products '*' -version '[17.0,18.0)' -property installationPath
if (!$vs) { throw 'Visual Studio 2022 not found.' }
$redist = Get-ChildItem (Join-Path $vs 'VC\Redist\MSVC') -Directory |
    Where-Object { $_.Name -match '^\d+\.\d+\.\d+$' } |
    Sort-Object { [version]$_.Name } -Descending |
    ForEach-Object { Join-Path $_.FullName 'x64\Microsoft.VC143.CRT' } |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (!$redist) { throw 'MSVC x64 app-local CRT missing.' }
Copy-Item (Join-Path $redist '*.dll') $stage -Force
$py = Join-Path $runtime 'python.exe'
& $py -B -c "import orion,psutil,PIL,cryptography,vosk,sounddevice,pyttsx3,pytesseract,sqlcipher3,faiss,pypdf,docx,openpyxl,reportlab,pynvml; print(orion.__version__)"
if ($LASTEXITCODE -ne 0) { throw 'Embedded dependency import failed.' }
& python (Join-Path $PSScriptRoot 'smoke.py') $py
if ($LASTEXITCODE -ne 0) { throw 'Embedded RPC smoke test failed.' }

# Keep package metadata/licenses; write the dependency inventory beside the app.
& $py -B -c "import importlib.metadata as m; print('\n'.join(sorted(d.metadata['Name']+'=='+d.version for d in m.distributions() if d.metadata['Name'])))" |
    Set-Content (Join-Path $stage 'DEPENDENCIES.txt') -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw 'Dependency inventory failed.' }
Copy-Item (Join-Path $root 'docs\01-getting-started\INSTALLER.md') $stage
Copy-Item (Join-Path $root 'docs\01-getting-started\INTELLIGENCE_AR.md') $stage
Copy-Item (Join-Path $PSScriptRoot 'THIRD_PARTY.md') $stage
$iscc = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($iscc) { $compiler = $iscc.Source }
else { $compiler = Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe' }
if (!(Test-Path $compiler)) { throw 'Install Inno Setup 6.3 or later.' }
& $compiler (Join-Path $PSScriptRoot 'ORION.iss')
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup build failed.' }
$setup = Join-Path $output 'ORION-Setup-1.1.0-alpha1-x64.exe'
if (!(Test-Path $setup)) { throw 'Installer was not produced.' }
(Get-FileHash $setup -Algorithm SHA256).Hash.ToLowerInvariant() + '  ' + (Split-Path $setup -Leaf) |
    Set-Content (Join-Path $output 'SHA256SUMS.txt') -Encoding ascii
