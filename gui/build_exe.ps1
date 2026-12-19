# Builds gui\dist\ffpro-plus.exe: the Windows app (gui\ffpro_plus_gui.py) and the runtime library in one file.
#     powershell -ExecutionPolicy Bypass -File gui\build_exe.ps1
# Uses Python 3.13 (its Tk 8.6 packs cleanly; PyInstaller 6.19 can't yet pack the Tk 9 of Python 3.14) in a private
# environment, gui\build\venv, with PyInstaller and the Sun Valley theme (sv-ttk, MIT) pinned. The first run downloads
# them from PyPI.
$ErrorActionPreference = "Stop"
$gui = $PSScriptRoot
$root = Split-Path $gui -Parent
$payload = Join-Path $root "payload"
$venv = Join-Path $gui "build\venv"
$py = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path $py)) {
    py -3.13 -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "Python 3.13 is needed (py -3.13): install it from python.org" }
}
& $py -m pip install --disable-pip-version-check --quiet "pyinstaller==6.19.0" "sv-ttk==2.6.1"
if ($LASTEXITCODE -ne 0) { throw "could not install PyInstaller and sv-ttk" }
& $py -m PyInstaller --noconfirm --clean --onefile --windowed --name ffpro-plus `
    --paths (Join-Path $root "patcher") --paths $gui --collect-data sv_ttk `
    --add-data "$(Join-Path $payload 'ffpro-plus.so');payload" `
    --add-data "$(Join-Path $payload 'manifest.json');payload" `
    --distpath (Join-Path $gui "dist") --workpath (Join-Path $gui "build\work") --specpath (Join-Path $gui "build") `
    (Join-Path $gui "ffpro_plus_gui.py")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed ($LASTEXITCODE)" }
$exe = Join-Path $gui "dist\ffpro-plus.exe"

# The build's own check: the exe starts, and carries the library the patcher would install.
$report = Join-Path $gui "build\self-check.json"
Remove-Item $report -ErrorAction SilentlyContinue
$p = Start-Process $exe -ArgumentList "--self-check", "`"$report`"" -PassThru
if (-not $p.WaitForExit(60000)) { $p.Kill(); throw "the exe did not finish its self-check" }
$check = Get-Content $report -Raw | ConvertFrom-Json
$want = (Get-Content (Join-Path $payload "manifest.json") -Raw | ConvertFrom-Json).sha256
if (-not $check.ok -or $check.library_sha256 -ne $want -or $check.theme -ne "sun-valley") {
    throw "self-check failed: $(Get-Content $report -Raw)"
}

$sha = [System.Security.Cryptography.SHA256]::Create()
$stream = [System.IO.File]::OpenRead($exe)
try { $hex = -join ($sha.ComputeHash($stream) | ForEach-Object { $_.ToString("x2") }) } finally { $stream.Close() }
"built $exe  sha256 $hex"
"self-check: ffpro-plus $($check.version), library $($check.library_sha256), theme $($check.theme)"
