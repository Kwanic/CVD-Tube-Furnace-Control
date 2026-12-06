$ErrorActionPreference = 'Stop'
$runtimePath = Join-Path $PSScriptRoot 'runtime'
New-Item -ItemType Directory -Path $runtimePath -Force | Out-Null
Set-Content -LiteralPath (Join-Path $runtimePath 'stop-feedback') -Value 'stop input acquisition'
Write-Output 'Requested input-publisher shutdown. Equipment outputs are unchanged.'
