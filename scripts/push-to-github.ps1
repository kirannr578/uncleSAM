# One-shot: init local repo, first commit, push to existing GitHub repo.
# Usage:
#   cd C:\Users\rnuduru1\.cursor\projects\empty-window\sam-estimator-data
#   powershell -ExecutionPolicy Bypass -File scripts/push-to-github.ps1
# Or just double-click scripts\push-to-github.bat

$RemoteUrl     = "https://github.com/kirannr578/uncleSAM.git"
$DefaultBranch = "main"
$CommitMessage = "Initial commit: USAspending comparables agent (CLI + optional MCP)"
# ---------------------------------------------------------------

$ErrorActionPreference = "Stop"

Set-Location (Resolve-Path (Join-Path $PSScriptRoot ".."))

git --version | Out-Host

if (-not (Test-Path ".git")) {
    git init -b $DefaultBranch | Out-Host
} else {
    git symbolic-ref HEAD "refs/heads/$DefaultBranch" 2>$null | Out-Null
}

git add . | Out-Host
git status --short | Out-Host

$staged = git diff --cached --name-only
if ($staged) {
    git commit -m $CommitMessage | Out-Host
} else {
    Write-Host "Nothing new to commit."
}

# Add or update the 'origin' remote to point at the public repo
$remotes = (git remote 2>$null)
if ($remotes -and ($remotes -split "`n" -contains "origin")) {
    git remote set-url origin $RemoteUrl | Out-Host
} else {
    git remote add origin $RemoteUrl | Out-Host
}
git remote -v | Out-Host

# First push. If GitHub already has a README/.gitignore in the repo, pull --rebase first.
try {
    git push -u origin $DefaultBranch | Out-Host
} catch {
    Write-Host "Push rejected; rebasing on remote and retrying..."
    git pull --rebase origin $DefaultBranch | Out-Host
    git push -u origin $DefaultBranch | Out-Host
}

Write-Host ""
Write-Host "Done. Repo: $RemoteUrl"
