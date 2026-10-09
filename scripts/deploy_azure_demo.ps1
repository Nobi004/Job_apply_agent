$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$taskOutput = Join-Path $taskRoot '.azure-deploy'
$taskAz = 'C:/Program Files/Microsoft SDKs/Azure/CLI2/wbin/az.cmd'
$taskGroup = 'careeros-free-demo'
$taskPlan = 'ASP-careerosfreedemo-bd87'
$taskFrontend = 'careeros-demo-ui-nobi'

function Invoke-DemoAzure {
    & $taskAz @args
    if ($LASTEXITCODE -ne 0) { throw "Azure CLI operation failed: $($args[0..2] -join ' ')" }
}

$taskSku = Invoke-DemoAzure appservice plan show -g $taskGroup -n $taskPlan --query sku.name -o tsv
if ($taskSku.Trim() -ne 'F1') { throw 'Deployment requires the Free F1 plan; refusing paid plan.' }
foreach ($taskName in @('careeros', $taskFrontend)) {
    $taskSettings = Invoke-DemoAzure webapp config appsettings list -g $taskGroup -n $taskName -o json
    $taskSettings | Set-Content -LiteralPath (Join-Path $taskOutput "$taskName-previous-settings.json")
}
$taskBytes = [byte[]]::new(48)
[System.Security.Cryptography.RandomNumberGenerator]::Fill($taskBytes)
$taskPreviousBackend = Get-Content -LiteralPath (Join-Path $taskOutput 'careeros-previous-settings.json') -Raw | ConvertFrom-Json
$taskExistingJwt = ($taskPreviousBackend | Where-Object { $_.name -eq 'JWT_SECRET_KEY' } | Select-Object -First 1).value
if ([string]::IsNullOrWhiteSpace($taskExistingJwt)) {
    $taskExistingJwt = [Convert]::ToBase64String($taskBytes)
}
$taskBackendSettings = @{
    FREE_DEMO='true'; ENVIRONMENT='production'; DATABASE_URL='sqlite:////home/careeros-demo/demo.db'
    JWT_SECRET_KEY=$taskExistingJwt
    SCM_DO_BUILD_DURING_DEPLOYMENT='true'; BILLING_ENABLED='false'
    SMTP_USER=''; SMTP_PASSWORD=''; SENTRY_DSN=''; LOG_JSON='true'
    CORS_ORIGINS='https://careeros-demo-ui-nobi.azurewebsites.net'
    FRONTEND_URL='https://careeros-demo-ui-nobi.azurewebsites.net'
}
$taskSettingsPath = Join-Path $taskOutput 'backend-settings.json'
$taskBackendSettings | ConvertTo-Json | Set-Content -LiteralPath $taskSettingsPath
Invoke-DemoAzure webapp config appsettings set -g $taskGroup -n careeros --settings "@$taskSettingsPath" -o none
Invoke-DemoAzure webapp config set -g $taskGroup -n careeros --startup-file 'python -m uvicorn src.api.free_demo:app --host 0.0.0.0 --port 8000 --workers 1 --proxy-headers' -o none
Invoke-DemoAzure webapp update -g $taskGroup -n careeros --https-only true -o none
Invoke-DemoAzure webapp config appsettings set -g $taskGroup -n $taskFrontend --settings SCM_DO_BUILD_DURING_DEPLOYMENT=false NODE_ENV=production HOSTNAME=0.0.0.0 -o none
Invoke-DemoAzure webapp config set -g $taskGroup -n $taskFrontend --startup-file 'node server.js' -o none
Invoke-DemoAzure webapp deploy -g $taskGroup -n careeros --src-path (Join-Path $taskOutput 'backend.zip') --type zip --async true --track-status false -o json
Invoke-DemoAzure webapp deploy -g $taskGroup -n $taskFrontend --src-path (Join-Path $taskOutput 'frontend.zip') --type zip --async true --track-status false -o json
