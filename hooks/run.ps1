# Sealquill hook launcher for Windows PowerShell 5.1 and PowerShell 7.
# Claude Code uses it on Windows when Git Bash isn't installed; it does the same
# job as run.sh:
#
#   & run.ps1 <script.py> [args...]      (hook JSON on stdin)
#
# Finds a real Python 3.9+ by running it, so the "python" and "python3"
# shortcuts that only open the Microsoft Store are never used. With no Python,
# safety guards block only the calls they guard, other hooks do nothing, and the
# session start hook shows one notice. This launcher never installs anything.

$ErrorActionPreference = 'SilentlyContinue'
$utf8 = New-Object System.Text.UTF8Encoding($false)
[Console]::InputEncoding = $utf8
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8

$name = $args[0]
$rest = @()
if ($args.Count -gt 1) { $rest = $args[1..($args.Count - 1)] }
$scripts = Join-Path $PSScriptRoot '..\skills\workflow-core\scripts'
$data = [Console]::In.ReadToEnd()

function Test-Python([string]$exe, [string[]]$pre) {
    $cmd = Get-Command $exe -CommandType Application | Select-Object -First 1
    if (-not $cmd) { return $false }
    & $cmd.Source @pre -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' *> $null
    return ($LASTEXITCODE -eq 0)
}

$py = $null; $pre = @()
if ($env:SEALQUILL_PYTHON -and (Test-Python $env:SEALQUILL_PYTHON @())) { $py = $env:SEALQUILL_PYTHON }
elseif (Test-Python 'py' @('-3')) { $py = 'py'; $pre = @('-3') }
elseif (Test-Python 'python' @()) { $py = 'python' }
elseif (Test-Python 'python3' @()) { $py = 'python3' }
else {
    # Python that /setup just installed for this user: not on this session's PATH yet.
    $found = Get-ChildItem -Path "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending
    foreach ($f in $found) { if (Test-Python $f.FullName @()) { $py = $f.FullName; break } }
}

if ($py) {
    $env:PYTHONUTF8 = '1'
    $script = Join-Path $scripts $name
    # Guards decide allow or deny themselves and block on any error of their own.
    if ($name -like 'guard_*') {
        $data | & $py @pre -I $script @rest
        exit $LASTEXITCODE
    }
    # Any other hook: an unexpected crash shows one plain line, not a Python traceback.
    $ErrorActionPreference = 'Continue'
    $err = New-Object System.Collections.Generic.List[string]
    $data | & $py @pre -I $script @rest 2>&1 | ForEach-Object {
        if ($_ -is [System.Management.Automation.ErrorRecord]) { $err.Add($_.ToString()) }
        else { [Console]::Out.WriteLine($_) }
    }
    $rc = $LASTEXITCODE
    $text = $err -join "`n"
    if ($rc -ne 0 -and $text -match 'Traceback \(most recent call last\)') {
        $log = Join-Path ([IO.Path]::GetTempPath()) 'sealquill-hook-error.txt'
        try { [IO.File]::WriteAllText($log, $text, $utf8) } catch { $log = '' }
        $where = ''
        if ($log) { $where = " Details: $log" }
        [Console]::Error.WriteLine("Sealquill skipped its $($name -replace '\.py$', '') step after an unexpected error. Nothing was posted or lost. Run /setup health to check.$where")
        exit 1
    }
    if ($text) { [Console]::Error.WriteLine($text) }
    exit $rc
}

# ---- no Python --------------------------------------------------------------
$nopy = "Python isn't installed, so Sealquill can't run its safety check for this step and has blocked it. Run /setup and say yes to install Python, then try again."
function Deny([string]$reason) {
    $out = @{ hookSpecificOutput = @{ hookEventName = 'PreToolUse'; permissionDecision = 'deny'; permissionDecisionReason = $reason } }
    [Console]::Out.WriteLine(($out | ConvertTo-Json -Compress -Depth 4))
    exit 0
}

$tool = ''
if ($data -match '"tool_name"\s*:\s*"([^"]*)"') { $tool = $Matches[1] }

switch ($name) {
    'state_cli.py' {
        if ($rest -contains '--hook') {
            $msg = "Sealquill needs Python 3.9 or later, and this computer doesn't have it yet. Run /setup and say yes, and it installs Python for you (on Windows through winget, for your user only, no admin). Until then, posting, paid pictures and LinkedIn scraping stay blocked."
            $out = @{ systemMessage = $msg; hookSpecificOutput = @{ hookEventName = 'SessionStart'; additionalContext = "$msg Offer to run /setup now." } }
            [Console]::Out.WriteLine(($out | ConvertTo-Json -Compress -Depth 4))
        }
    }
    'guard_publish.py' {
        if ($tool -eq 'Bash' -or $tool -eq 'PowerShell') {
            if ($data -match 'schedule_post\.py|post_comment\.py|api\.publora\.|api\.linkedin\.com|publora\.com/api') { Deny $nopy }
        } elseif ($tool -like 'mcp__*') {
            # The connector, however Claude prefixes it (mcp__claude_ai_Publora__ too).
            $parts = $tool -split '__'
            $srv = ''; if ($parts.Count -ge 3) { $srv = $parts[1] }
            $short = $parts[-1]
            if ($srv -match 'publora') {
                if ($tool -notmatch '(^|__)(list_|get_|account_context|post_stats|profile_stats|linkedin_company_lookup|linkedin_list_mentionables|company_get_|company_list_)') { Deny $nopy }
            } elseif ($short -match '(^|[-_.])(create|publish|schedule|reschedule|unschedule|post|repost|share|reshare|comment|react|reaction|reply|send|delete|remove|update|edit|upload|complete|attach|like|follow|connect|invite|message)([-_.]|$)') {
                # Another connector that only mentions LinkedIn (an Apify actor): reads pass, writes don't.
                Deny $nopy
            }
        }
    }
    'guard_images.py' { if ($tool -like 'mcp__*') { Deny $nopy } }
    'guard_scraper.py' {
        if ($tool -notmatch 'fetch-actor-details|search-actors|apify-docs|get-dataset|get-key-value|get-actor-run') {
            if ($data -match 'linkedin') { Deny $nopy }
        }
    }
    'guard_ledger.py' {
        if ($data -match 'approvals\.jsonl|profile\.json|denylist\.txt|hooks[/\\]+hooks\.json|config[/\\]+rules\.json|design-skill[/\\]|skill-overrides[/\\]') { Deny $nopy }
    }
    'guard_chrome.py' {
        $state = $env:LINKEDIN_STATE_DIR
        if (-not $state) { $state = Join-Path (Get-Location) 'linkedin-state' }
        if (Test-Path (Join-Path $state 'reach\current.json')) { Deny $nopy }
    }
}
exit 0
