# Installs Python 3 for the current Windows user, with no admin rights.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File install_python.ps1 [-Check] [-Source auto|winget|python.org]
#
# Run it only after the user said yes in /setup. It never runs from a hook.
#   1. winget:      winget install --id Python.Python.3.13 -e --scope user
#   2. python.org:  the newest 3.13 installer from python.org, checked for the
#                   Python Software Foundation's signature, installed per user
#                   (InstallAllUsers=0 PrependPath=1 Include_launcher=1)
# Then it checks that Python really runs and prints one line:
#   PYTHON_OK <path to python.exe>      or      PYTHON_FAILED <reason>
# Exit code 0 when Python runs, 1 when it doesn't.
# -Check only reports whether a working Python is already there.

param(
    [switch]$Check,
    [ValidateSet('auto', 'winget', 'python.org')][string]$Source = 'auto',
    [string]$Minor = '3.13'
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

function Test-Exe([string]$exe, [string[]]$pre = @()) {
    try {
        & $exe @pre -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' *> $null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false }
}

function Find-Python {
    foreach ($name in @('py', 'python', 'python3')) {
        $cmd = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if (-not $cmd) { continue }
        $pre = @(); if ($name -eq 'py') { $pre = @('-3') }
        if (Test-Exe $cmd.Source $pre) {
            $path = "$(& $cmd.Source @pre -c 'import sys; print(sys.executable)')".Trim()
            # Python bundled inside another tool (Azure CLI and the like) isn't for general use.
            if ($path -match '\\Microsoft SDKs\\|\\Azure\\CLI') { continue }
            return $path
        }
    }
    # A Python installed in this session isn't on this window's PATH yet.
    # Resolve the folders first: a wildcard path that matches nothing makes a recursive
    # Get-ChildItem search its parent folder instead, which finds other tools' Python.
    $roots = @("$env:LOCALAPPDATA\Programs\Python", "$env:ProgramFiles\Python*", "$env:LOCALAPPDATA\Python\pythoncore-*") |
        ForEach-Object { Get-Item -Path $_ -ErrorAction SilentlyContinue } |
        Where-Object { $_.PSIsContainer } | ForEach-Object { $_.FullName }
    if (-not $roots) { return $null }
    $found = Get-ChildItem -LiteralPath $roots -Filter python.exe -Recurse -Depth 2 -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch '\\(venv|\.venv|Lib)\\' -and $_.FullName -notmatch '\\Microsoft SDKs\\|\\Azure\\CLI' } |
        Sort-Object { $_.VersionInfo.FileVersionRaw } -Descending
    foreach ($f in $found) { if (Test-Exe $f.FullName) { return $f.FullName } }
    return $null
}

function Done([string]$path) {
    Write-Output "PYTHON_OK $path"
    exit 0
}

$have = Find-Python
if ($have) { Done $have }
if ($Check) { Write-Output 'PYTHON_FAILED not installed'; exit 1 }

$notes = @()

if ($Source -in @('auto', 'winget')) {
    $winget = Get-Command winget -ErrorAction SilentlyContinue
    if (-not $winget) {
        # winget is an app alias in WindowsApps, which isn't always on a hook's PATH.
        $alias = Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps\winget.exe'
        if (Test-Path $alias) { $winget = Get-Command $alias -ErrorAction SilentlyContinue }
    }
    if ($winget) {
        Write-Output "Installing Python $Minor with winget (for this user only)..."
        & $winget.Source install --id "Python.Python.$Minor" -e --scope user --silent `
            --accept-package-agreements --accept-source-agreements --disable-interactivity
        $have = Find-Python
        if ($have) { Done $have }
        $notes += "winget exit code $LASTEXITCODE"
    } else {
        $notes += 'winget not available'
    }
}

if ($Source -in @('auto', 'python.org')) {
    try {
        $arch = 'amd64'
        if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { $arch = 'arm64' }
        $index = (Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/').Content
        $versions = [regex]::Matches($index, "href=""($([regex]::Escape($Minor))\.\d+)/""") |
            ForEach-Object { [version]$_.Groups[1].Value } | Sort-Object -Descending
        $url = $null
        foreach ($v in $versions) {
            $try = "https://www.python.org/ftp/python/$v/python-$v-$arch.exe"
            try {
                Invoke-WebRequest -UseBasicParsing -Method Head -Uri $try | Out-Null
                $url = $try; break
            } catch { continue }
        }
        if (-not $url) { throw "no $Minor installer found on python.org" }
        $file = Join-Path $env:TEMP ([IO.Path]::GetFileName($url))
        Write-Output "Downloading $url ..."
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $file
        $sig = Get-AuthenticodeSignature $file
        if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') {
            Remove-Item $file -Force -ErrorAction SilentlyContinue
            throw "the installer's signature didn't check out ($($sig.Status)), so it was not run"
        }
        Write-Output 'Installing for this user only...'
        $p = Start-Process -FilePath $file -Wait -PassThru -ArgumentList @(
            '/quiet', 'InstallAllUsers=0', 'PrependPath=1', 'Include_launcher=1',
            'InstallLauncherAllUsers=0', 'Include_test=0', 'Shortcuts=0')
        Remove-Item $file -Force -ErrorAction SilentlyContinue
        $have = Find-Python
        if ($have) { Done $have }
        $notes += "python.org installer exit code $($p.ExitCode)"
    } catch {
        $notes += "python.org: $($_.Exception.Message)"
    }
}

Write-Output ("PYTHON_FAILED " + ($notes -join '; '))
exit 1
