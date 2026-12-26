# Operator entry point. No equipment commands, output tasks or MAX resets.
[CmdletBinding()]
param([switch]$DryRun)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$tools = Join-Path $root 'tools'
$ni = Join-Path ([Environment]::GetEnvironmentVariable('ProgramFiles(x86)')) 'National Instruments'
$maxExe = Join-Path $ni 'MAX\NIMax.exe'
$lvExe = Join-Path $ni 'LabVIEW 2026\LabVIEW.exe'
$driverCheck = Join-Path $tools 'check_startup_device.py'
$monitor = Join-Path $tools 'start_monitor.py'
$publisher = Join-Path $tools 'mfc_feedback_acquire.py'
$sessionId = [Diagnostics.Process]::GetCurrentProcess().SessionId

function Get-CvdPython {
    $portable = Join-Path (Split-Path -Parent $root) 'labview-automation\runtime\python\python.exe'
    if ($env:CVD_PYTHON) {
        $exe = (Get-Command -Name $env:CVD_PYTHON -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
    } elseif (Test-Path -LiteralPath $portable -PathType Leaf) {
        $exe = $portable
    } else {
        $exe = Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue |
            Where-Object { $_.Source -notlike '*\WindowsApps\*' } | Select-Object -First 1 -ExpandProperty Source
        if (!$exe) {
            $launcher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($launcher) { $exe = & $launcher.Source -3 -I -B -c 'import sys;print(sys.executable)' }
        }
    }
    if (!$exe -or !(Test-Path -LiteralPath $exe -PathType Leaf)) {
        throw 'Set CVD_PYTHON to the Python 3 executable with pywin32 installed.'
    }
    return $exe
}

function Show-CvdExistingWindow($instance) {
    if ($instance.MainWindowHandle -eq [IntPtr]::Zero) { return }
    if (-not ('CvdStartupWindow' -as [type])) {
        Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class CvdStartupWindow {
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] public static extern bool ShowWindowAsync(IntPtr h, int action);
}
'@
    }
    $handle = $instance.MainWindowHandle
    if ([CvdStartupWindow]::IsIconic($handle)) { [void][CvdStartupWindow]::ShowWindowAsync($handle,9) }
}

function Open-CvdMax {
    if (!(Test-Path -LiteralPath $maxExe -PathType Leaf)) { throw "NI MAX missing at $maxExe" }
    if ($DryRun) { Write-Host "Found $maxExe"; return }
    $window = Get-Process -Name NIMax -ErrorAction SilentlyContinue |
        Where-Object { $_.SessionId -eq $sessionId -and $_.Path -eq $maxExe -and $_.MainWindowHandle -ne 0 } |
        Select-Object -First 1
    if ($window) {
        Show-CvdExistingWindow $window
        Write-Host 'NI MAX is already open.'
    } else {
        Start-Process -FilePath $maxExe -WorkingDirectory (Split-Path -Parent $maxExe) -WindowStyle Normal
        Write-Host 'Opening NI MAX. Device discovery uses the existing DAQmx configuration.'
    }
}

function Find-CvdReader {
    $readers = @(Get-CimInstance -ClassName Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
        Where-Object { $_.CommandLine -match '(^|[\\/\s"])mfc_feedback_acquire\.py(?=\s|"|$)' })
    if (!$readers.Count) { return }
    if ($readers.Count -ne 1 -or $readers[0].CommandLine.IndexOf($publisher,[StringComparison]::OrdinalIgnoreCase) -lt 0) {
        throw 'Another MFC publisher was found. Check its folder. No new reader started.'
    }
    return $readers[0].ProcessId
}

function Test-CvdFeedback {
    if ($DryRun) { Write-Host 'Reader files found. Skipping DAQmx, device access and data acquisition.'; return }
    & $python -I -B -X utf8 $driverCheck
    if ($LASTEXITCODE -ne 0) { throw 'Check Dev1 in NI MAX. No new acquisition started.' }
    $readerId = Find-CvdReader
    if (!$readerId) {
        & (Join-Path $root 'Start-MFC-Feedback.ps1') -PythonPath $python
        for ($i=0; $i -lt 10 -and !$readerId; $i++) {
            Start-Sleep -Milliseconds 300
            $readerId = Find-CvdReader
        }
    } else { Write-Host "Reusing the existing Next reader (PID $readerId)." }
    if (!$readerId) { throw 'The Next input publisher did not start. Check the NI driver and the reader status.' }
    & $python -I -B -X utf8 $driverCheck --feedback --pid $readerId
    if ($LASTEXITCODE -ne 0) { throw 'No confirmed MFC data. Check the USB cable, selected device and other input tasks.' }
}

function Open-CvdPanel {
    if (!(Test-Path -LiteralPath $lvExe -PathType Leaf) -or ![type]::GetTypeFromProgID('LabVIEW.Application')) {
        throw 'LabVIEW 2026 or its ActiveX registration is missing.'
    }
    if ($DryRun) { & $python -I -B -X utf8 $monitor --dry-run }
    else { & $python -I -B -X utf8 $monitor }
    if ($LASTEXITCODE -ne 0) { throw 'Review the LabVIEW status above. Do not start a second panel.' }
}

$lock = [Threading.Mutex]::new($false, 'Local\CvdOperatorStartup')
$locked = $false
$result = 0
try {
    try { $locked = $lock.WaitOne(0) } catch [Threading.AbandonedMutexException] { $locked = $true }
    if (!$locked) { throw 'CVD startup is already in progress.' }
    Write-Host 'CVD Control v2.0  |  Monitor startup  |  No automatic equipment commands'
    if ($DryRun) { Write-Host 'DRY RUN - installation checks only.' }
    $python = Get-CvdPython
    foreach ($path in @($driverCheck,$publisher,$monitor,"$root\Start-MFC-Feedback.ps1","$tools\Start-iTools.ps1","$root\project\CVD_Control.vi")) {
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing file $path" }
    }
    Write-Host '[1/4] NI MAX'
    try { Open-CvdMax } catch { Write-Warning $_.Exception.Message; $result = 1 }
    Write-Host '[2/4] Eurotherm iTools'
    try {
        $info = & "$tools\Start-iTools.ps1" -DryRun:$DryRun
        if (!$info.Success) { throw $info.Message }
        Write-Host $info.Message
        if (!$DryRun) {
            $existing = Get-Process -Name iTools -ErrorAction SilentlyContinue | Where-Object { $_.SessionId -eq $sessionId } | Select-Object -First 1
            if ($existing) { Show-CvdExistingWindow $existing }
        }
    } catch { Write-Warning $_.Exception.Message; $result = 1 }
    Write-Host '[3/4] USB-6008 and read-only feedback'
    try { Test-CvdFeedback } catch { Write-Warning $_.Exception.Message; $result = 1 }
    Write-Host '[4/4] CVD_Control.vi'
    try { Open-CvdPanel } catch { Write-Warning $_.Exception.Message; $result = 1 }
    if ($result) { Write-Warning 'Startup checks incomplete. Review the messages above.' }
    else { Write-Host 'Startup checks complete.' }
} catch { Write-Warning $_.Exception.Message; $result = 1 }
finally {
    if ($locked) { $lock.ReleaseMutex() }
    $lock.Dispose()
}
exit $result
