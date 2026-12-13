<#
.SYNOPSIS
  Send a task to OpenAI Codex (ChatGPT Plus login) from inside the PPE project.

.EXAMPLE
  ./tools/ask-codex.ps1 -Prompt "Review src/app.py for bugs" -Mode review
  ./tools/ask-codex.ps1 -Prompt "Implement the parser in src/parser.py" -Mode write -Name parser
#>
param(
  [Parameter(Mandatory = $true)][string]$Prompt,
  # read  = Codex may read files only (reviews, second opinions, research)
  # write = Codex may edit files inside the PPE folder (workspace-write sandbox)
  [ValidateSet("read", "write", "review")][string]$Mode = "read",
  [string]$Name = "task",
  [string]$Model = "",
  # Text files to paste into the prompt (Codex sees them even if its shell is blocked)
  [string[]]$Files = @(),
  # Save Codex's final message to this project file instead of collab/codex (e.g. generated data)
  [string]$OutFile = "",
  # Don't print the answer (used for held-out test data Claude must not see before the freeze)
  [switch]$Quiet
)
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $root "collab\codex"
New-Item -ItemType Directory -Force $logDir | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$out = Join-Path $logDir "$stamp-$Name.md"
if ($OutFile) {
  $out = if ([IO.Path]::IsPathRooted($OutFile)) { $OutFile } else { Join-Path $root $OutFile }
  New-Item -ItemType Directory -Force (Split-Path -Parent $out) | Out-Null
  if (Test-Path $out) { Remove-Item $out }
}

$sandbox = if ($Mode -eq "write") { "workspace-write" } else { "read-only" }
$cargs = @("exec", "--skip-git-repo-check", "-C", $root, "-s", $sandbox, "-o", $out)
if ($Model) { $cargs += @("-m", $Model) }

$full = @"
You are Codex, collaborating with Claude (Anthropic) on the PPE project. Follow AGENTS.md.
Mode: $Mode.
Task:
$Prompt
"@
foreach ($f in $Files) {
  $p = if ([IO.Path]::IsPathRooted($f)) { $f } else { Join-Path $root $f }
  $full += "`n`n----- FILE: $f -----`n" + (Get-Content -Raw -Encoding utf8 $p) + "`n----- END FILE: $f -----"
}

# Send the prompt through stdin as UTF-8: passing it as an argument breaks on quotes in PowerShell 5.1
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$full | & codex @cargs - 2>$null | Out-Null
if (-not (Test-Path $out)) { Write-Error "Codex returned no answer (exit $LASTEXITCODE). Run 'codex login status' to check the login."; exit 1 }
if ($Quiet) {
  $n = (Get-Content $out -Encoding utf8 | Measure-Object -Line).Lines
  Write-Output "=== Codex answer saved to $out ($n lines, not shown) ==="
} else {
  Write-Output "=== Codex answer (saved to $out) ==="
  Get-Content $out -Raw -Encoding utf8
}

