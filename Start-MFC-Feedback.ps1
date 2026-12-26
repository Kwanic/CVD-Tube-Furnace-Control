param([string]$PythonPath = $env:CVD_PYTHON)
$ErrorActionPreference = 'Stop'
$runtimePath = Join-Path $PSScriptRoot 'runtime'
$readerScript = Join-Path $PSScriptRoot 'tools\mfc_feedback_acquire.py'
$statusPath = Join-Path $runtimePath 'mfc-feedback-status.json'

# Dev1 permits only one input reader. Keep any existing publisher intact.
$publisher = Get-CimInstance -ClassName Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -match '(^|[\\/\s"])mfc_feedback_acquire\.py(?=\s|"|$)' } |
    Select-Object -First 1
if ($publisher) {
    throw ('An input publisher is already running (PID ' + $publisher.ProcessId + '). Keep only one active publisher for Dev1.')
}

if (Test-Path -LiteralPath $statusPath) {
    $readerStatus = Get-Content -LiteralPath $statusPath -Raw | ConvertFrom-Json
    if ($readerStatus.pid -and (Get-Process -Id $readerStatus.pid -ErrorAction SilentlyContinue)) {
        throw 'A feedback reader may already be running. Use Stop-MFC-Feedback.ps1 and verify shutdown before starting another.'
    }
}
if (-not (Test-Path -LiteralPath $readerScript)) { throw 'The MFC feedback reader script is missing.' }

$pythonPrefix = ''
if ($PythonPath) {
    if (Test-Path -LiteralPath $PythonPath -PathType Leaf) {
        $pythonExecutable = (Resolve-Path -LiteralPath $PythonPath).Path
    } else {
        $pythonCommand = Get-Command -Name $PythonPath -CommandType Application -ErrorAction SilentlyContinue
        if (-not $pythonCommand) { throw 'CVD_PYTHON / PythonPath must name an existing Python executable.' }
        $pythonExecutable = $pythonCommand.Source
    }
} else {
    $bundledPython = Join-Path (Split-Path $PSScriptRoot -Parent) 'labview-automation\runtime\python\python.exe'
    $pyLauncher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue
    $pathPython = Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $bundledPython -PathType Leaf) {
        $pythonExecutable = (Resolve-Path -LiteralPath $bundledPython).Path
    } elseif ($pyLauncher) {
        $pythonExecutable = $pyLauncher.Source
        $pythonPrefix = '-3 '
    } elseif ($pathPython) {
        $pythonExecutable = $pathPython.Source
    } else {
        throw 'Python 3 was not found. Install it or set CVD_PYTHON to its executable path.'
    }
}

New-Item -ItemType Directory -Path $runtimePath -Force | Out-Null
$arguments = $pythonPrefix + '-I -B -X utf8 "' + $readerScript + '"'
Start-Process -FilePath $pythonExecutable -ArgumentList $arguments -WorkingDirectory $PSScriptRoot -WindowStyle Hidden
Write-Output 'Started the read-only MFC publisher. A commissioned pressure channel shares the same input task.'
Write-Output ('MFC feedback snapshot at ' + (Join-Path $runtimePath 'mfc-feedback.tsv'))
Write-Output ('Pressure feedback snapshot at ' + (Join-Path $runtimePath 'pressure-feedback.tsv'))
