param(
    [string]$LabVIEWPath = 'C:\Program Files (x86)\National Instruments\LabVIEW 2026\LabVIEW.exe',
    [string]$CLIPath = 'C:\Program Files (x86)\National Instruments\Shared\LabVIEW CLI\LabVIEWCLI.exe',
    [int]$Port = 58321
)
$ErrorActionPreference = 'Stop'
foreach ($requiredPath in @($LabVIEWPath, $CLIPath, (Join-Path $PSScriptRoot 'project\CVD_Control.lvproj'))) {
    if (-not (Test-Path -LiteralPath $requiredPath)) { throw ('Missing: ' + $requiredPath) }
}
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    throw 'The compile-only port is already in use. Choose another port.'
}
$validationDirectory = Join-Path $env:TEMP ('CVD-Compile-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $validationDirectory | Out-Null
$preferences = Join-Path $validationDirectory 'compile.ini'
@"
[LabVIEW]
allowmultipleinstances=True
server.tcp.enabled=True
server.tcp.port=$Port
server.tcp.access="+127.0.0.1"
IsFirstLaunch=False
NI_GSWShowOnLaunch=False
"@ | Set-Content -LiteralPath $preferences -Encoding ASCII
$compileLog = Join-Path $validationDirectory 'mass-compile.log'
$cliLog = Join-Path $validationDirectory 'cli.log'
$compileProcess = Start-Process -FilePath $LabVIEWPath -ArgumentList ('-pref "' + $preferences + '"') -WindowStyle Hidden -PassThru
try {
    Start-Sleep -Seconds 4
    & $CLIPath -OperationName MassCompile -DirectoryToCompile (Join-Path $PSScriptRoot 'project') -MassCompileLogFile $compileLog -PortNumber $Port -LabVIEWPath $LabVIEWPath -LogFilePath $cliLog
    if ($LASTEXITCODE -ne 0) { throw 'LabVIEW CLI compilation failed.' }
    $compileText = Get-Content -LiteralPath $compileLog -Raw
    if ($compileText -match 'CompileFile:\s*error|\bfailed\b|\bInsane\b|\binsanities\b|Could not load') {
        throw ('Compiler findings: ' + $compileLog)
    }
    Write-Output 'PASS: separate-process LabVIEW CLI check. No application VI executed.'
    Write-Output ('Validation log: ' + $compileLog)
} finally {
    $ownedProcess = Get-CimInstance Win32_Process -Filter ('ProcessId = ' + $compileProcess.Id) -ErrorAction SilentlyContinue
    if ($ownedProcess -and $ownedProcess.CommandLine.Contains($preferences)) {
        Stop-Process -Id $compileProcess.Id
    }
}
