<#
TekGrab Windows build - the same steps as .github/workflows/build-windows.yml, for running on your own PC.

Run from the repo folder in PowerShell:
    powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
Options:
    -SkipTests     build without running the test suite (faster; not what CI does)
    -Python <cmd>  Python 3.12 to use: a full path to python.exe, or a launcher command (default: "py -3.12",
                   the same Python version as CI)

Needs: Python 3.12 from python.org (or the Microsoft Store), and internet for the downloads below.
Downloads (all checksum-checked or pinned):
    * Python packages from PyPI into .venv-build\ (PySide6-Essentials, yt-dlp, PyInstaller, pytest, ...)
    * LGPL ffmpeg, pinned BtbN build (~83 MB zip)   -> vendor\ffmpeg\
    * Deno, pinned release with SHA-256 (~44 MB zip) -> vendor\deno\
Makes: dist\TekGrab\TekGrab.exe, and in release\ the Windows Installer (TekGrab-<version>-win64-setup.exe), the
portable zip (TekGrab-<version>-win64-portable.zip) and SHA256SUMS.txt. The installer needs Inno Setup 6 (free,
open source); -SkipInstaller makes only the zip.
Touches nothing outside this folder except pip's download cache.
#>
param(
    [switch]$SkipTests,
    [switch]$SkipInstaller,
    [string]$Python = "py -3.12"
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
function Step($t) { Write-Host "`n== $t ==" -ForegroundColor DarkYellow }
function Run($cmd) {
    # Windows PowerShell 5.1 treats any text a program writes to stderr (pip warnings, pytest) as an error
    # when ErrorActionPreference is Stop, so relax it for the program and judge by its exit code instead.
    Write-Host "> $cmd"
    $prev = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { Invoke-Expression $cmd } finally { $ErrorActionPreference = $prev }
    if ($LASTEXITCODE -ne 0) { throw "Failed (exit $LASTEXITCODE): $cmd" }
}
function PythonCmd($spec) {
    if (Test-Path -LiteralPath $spec) { return "& '$((Resolve-Path -LiteralPath $spec).Path)'" }
    return $spec
}

Step "1/7  Python virtual environment (.venv-build)"
if (!(Test-Path .venv-build\Scripts\python.exe)) { Run "$(PythonCmd $Python) -m venv .venv-build" }
$ver = & .venv-build\Scripts\python.exe -c "import sys; print('%d.%d' % sys.version_info[:2])"
if ($ver -ne "3.12") { throw "Need Python 3.12 (found $ver). Delete .venv-build and run again with -Python <path to python 3.12>." }
$py = (Resolve-Path .venv-build\Scripts\python.exe).Path
Run "& '$py' -m pip install --upgrade pip"
Run "& '$py' -m pip install -e "".[dev]"""

Step "2/7  Fetch pinned LGPL ffmpeg + Deno (checksum-verified)"
Run "& '$py' scripts\fetch_deps.py"

if (-not $SkipTests) {
    Step "3/7  Tests (unit + real local end-to-end download through the UI, offscreen)"
    $env:QT_QPA_PLATFORM = "offscreen"
    $env:TEKGRAB_TEST_FFMPEG = (Resolve-Path vendor\ffmpeg\bin\ffmpeg.exe).Path
    Run "& '$py' -m pytest -q"
    Remove-Item Env:QT_QPA_PLATFORM, Env:TEKGRAB_TEST_FFMPEG
} else { Step "3/7  Tests skipped (-SkipTests)" }

Step "4/7  PyInstaller one-folder build"
Run "& '$py' -m PyInstaller packaging\tekgrab.spec --noconfirm"

Step "5/7  Smoke test the built program"
Run "dist\TekGrab\tekgrab-cli.exe --version"
if (!(Test-Path dist\TekGrab\_internal\ffmpeg\bin\ffmpeg.exe)) { throw "ffmpeg not bundled" }
if (!(Test-Path dist\TekGrab\_internal\deno\deno.exe)) { throw "Deno not bundled" }
if (Get-ChildItem -Recurse dist\TekGrab -Directory -Filter "mutagen*") { throw "mutagen (GPL) must not be bundled" }
if (!(Test-Path dist\TekGrab\_internal\licenses\LGPL-3.0.txt)) { throw "license texts not bundled" }
$p = Start-Process -FilePath dist\TekGrab\TekGrab.exe -ArgumentList "--smoke-gui" -Wait -PassThru
if ($p.ExitCode -ne 0) { throw "GUI smoke test failed (exit $($p.ExitCode))" }
Write-Host "GUI smoke test passed"

Step "6/7  Installer, portable zip and SHA256SUMS.txt"
$v = (& $py -c "import sys; sys.path.insert(0,'src'); from tekgrab.branding import APP_VERSION; print(APP_VERSION)").Trim()
Copy-Item README.md, LICENSE, THIRD_PARTY_NOTICES.md dist\TekGrab\ -Force
if (Test-Path dist\TekGrab\licenses) { Remove-Item -Recurse -Force dist\TekGrab\licenses }
Copy-Item -Recurse licenses dist\TekGrab\licenses
& "$PSScriptRoot\make_release.ps1" -AppDir dist\TekGrab -Version $v -OutDir release -SkipInstaller:$SkipInstaller

Step "7/7  Done"
Write-Host "`nDone: release\  (installer, portable zip, SHA256SUMS.txt)" -ForegroundColor Green
