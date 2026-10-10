param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9a-f]{40}$')]
    [string]$Release,
    [switch]$VerifyOnly
)
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
# Existing configuration and user data are preserved; the Python deployer
# validates F1, HTTPS, runtime roles and both release packages before uploading.
Push-Location $taskRoot
try {
    $taskArguments = @('scripts/azure_demo_cicd.py', '--release', $Release)
    if ($VerifyOnly) { $taskArguments += '--verify-only' }
    & python @taskArguments
    if ($LASTEXITCODE -ne 0) { throw 'Guarded Azure demo deployment failed.' }
} finally {
    Pop-Location
}
