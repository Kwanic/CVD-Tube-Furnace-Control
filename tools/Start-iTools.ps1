<#
.SYNOPSIS
Open Eurotherm iTools once and check whether both CVD controllers are listed.
.DESCRIPTION
Only a new instance receives /Scan /NoSplash. This uses iTools' existing scan
settings, which may include other ports and addresses. The launcher does not
set ports or addresses, write settings or send keystrokes to any window.
The device names are a display check only. LabVIEW must verify live data.
.PARAMETER DryRun
Check installation and describe the launch without opening or querying iTools.
.PARAMETER TimeoutSeconds
Maximum wait for the device names, including the accessibility helper startup.
#>
[CmdletBinding()]
param(
    [switch]$DryRun,
    [ValidateRange(3,60)][int]$TimeoutSeconds = 15
)

$ErrorActionPreference = 'Stop'

function New-CvdIToolsResult([bool]$Success, [string]$Message) {
    [pscustomobject]@{ Success = $Success; Message = $Message }
}

function Get-CvdIToolsNames([int]$OwnerId, [string]$Exe, [int]$Seconds) {
    # Isolate accessibility calls so a hung UI cannot block the launcher.
    $probe = Start-Job -ArgumentList $OwnerId, $Exe, $Seconds -ScriptBlock {
        param($OwnerId, $Exe, $Seconds)
        $ErrorActionPreference = 'Stop'
        $timer = [Diagnostics.Stopwatch]::StartNew()
        # iTools v10 uses a Delphi TApplication proxy, especially when minimized.
        # Read the TFrmMain device list with the Windows list-view accessibility
        # provider. No activation, input, menu commands or hardware access.
        Add-Type -ReferencedAssemblies Accessibility -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
using Accessibility;
public static class CvdIToolsList {
    delegate bool Visit(IntPtr w, IntPtr data);
    [DllImport("user32.dll")] static extern bool EnumWindows(Visit cb, IntPtr data);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr root, Visit cb, IntPtr data);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr w, out int pid);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    static extern int GetClassName(IntPtr w, StringBuilder name, int size);
    [DllImport("oleacc.dll", CharSet=CharSet.Unicode)]
    static extern int CreateStdAccessibleProxy(IntPtr w, string cls, int id, ref Guid iid,
        [MarshalAs(UnmanagedType.Interface)] out IAccessible acc);
    [DllImport("oleacc.dll")]
    static extern int AccessibleChildren(IAccessible acc, int start, int count,
        [Out, MarshalAs(UnmanagedType.LPArray, SizeParamIndex=2)] object[] items, out int obtained);

    static List<IntPtr> Find(int pid, IntPtr parent, string cls) {
        var result = new List<IntPtr>();
        Visit cb = delegate(IntPtr w, IntPtr data) {
            int owner;
            GetWindowThreadProcessId(w, out owner);
            if (owner == pid) {
                var name = new StringBuilder(128);
                GetClassName(w, name, name.Capacity);
                if (name.ToString() == cls) result.Add(w);
            }
            return true;
        };
        if (parent == IntPtr.Zero) EnumWindows(cb, IntPtr.Zero);
        else EnumChildWindows(parent, cb, IntPtr.Zero);
        return result;
    }

    public static string[] Names(int pid) {
        var names = new List<string>();
        var iid = typeof(IAccessible).GUID;
        foreach (var form in Find(pid, IntPtr.Zero, "TFrmMain"))
        foreach (var list in Find(pid, form, "TListView")) {
            IAccessible acc;
            if (CreateStdAccessibleProxy(list, "SysListView32", -4, ref iid, out acc) != 0 || acc == null)
                continue;
            int n = Math.Min(64, acc.accChildCount), count;
            if (n <= 0) continue;
            var items = new object[n];
            if (AccessibleChildren(acc, 0, n, items, out count) < 0) continue;
            for (int i=0; i<count; ++i) {
                var child = items[i] as IAccessible;
                var name = child == null ? acc.get_accName(items[i]) : child.get_accName(0);
                if (!String.IsNullOrEmpty(name)) names.Add(name.Trim());
            }
        }
        return names.ToArray();
    }
}
'@
        do {
            $owner = Get-Process -Id $OwnerId -ErrorAction SilentlyContinue
            if (!$owner -or $owner.Path -ne $Exe) { return }
            try {
                $names = [CvdIToolsList]::Names($OwnerId)
                if ($names -contains 'COM4.ID001-3204' -and $names -contains 'COM4.ID002-3204') { break }
            } catch [Runtime.InteropServices.COMException] {
                # The list may be rebuilt during discovery.
                $names = @()
            }
            Start-Sleep -Milliseconds 350
        } while ($timer.Elapsed.TotalSeconds -lt ($Seconds - 1.5))
        $names
    }
    try {
        if (Wait-Job -Job $probe -Timeout $Seconds) { Receive-Job -Job $probe }
    } finally {
        Remove-Job -Job $probe -Force -ErrorAction SilentlyContinue
    }
}

$lock = $null
$owned = $false
try {
    $exe = Join-Path ([Environment]::GetEnvironmentVariable('ProgramFiles(x86)')) 'Eurotherm\iTools\iTools.exe'
    if (!(Test-Path -LiteralPath $exe -PathType Leaf)) {
        return New-CvdIToolsResult $false "iTools not found at $exe"
    }
    if ($DryRun) {
        return New-CvdIToolsResult $true "Found $exe. A new instance uses /Scan /NoSplash with existing iTools settings, possibly including other ports. No new addresses. Open sessions are checked without toggling Scan. Dry run only."
    }
    $lock = [Threading.Mutex]::new($false, 'Local\CvdStartITools')
    try { $owned = $lock.WaitOne(0) } catch [Threading.AbandonedMutexException] { $owned = $true }
    if (!$owned) { return New-CvdIToolsResult $false 'Another iTools launch is already in progress.' }

    $instances = @(Get-Process -Name iTools -ErrorAction SilentlyContinue)
    if ($instances.Count -gt 1) {
        return New-CvdIToolsResult $false 'Multiple iTools instances found. Check the open windows. No additional instance started.'
    }
    if ($instances.Count -eq 1) {
        $app = $instances[0]
        if ($app.Path -ne $exe -or $app.SessionId -ne [Diagnostics.Process]::GetCurrentProcess().SessionId) {
            return New-CvdIToolsResult $false 'An iTools instance is running in another session or location. No additional instance started.'
        }
        $action = 'iTools already open. Scan unchanged.'
        $TimeoutSeconds = [Math]::Min($TimeoutSeconds, 5)
    } else {
        # Documented in Eurotherm iTools Web Help, Available_command_lines.htm.
        $app = Start-Process -FilePath $exe -WorkingDirectory (Split-Path -Parent $exe) -ArgumentList '/Scan','/NoSplash' -PassThru
        $action = 'iTools launched. Scan requested with existing iTools settings.'
    }
    $names = @(Get-CvdIToolsNames $app.Id $exe $TimeoutSeconds)
    $missing = @('COM4.ID001-3204','COM4.ID002-3204' | Where-Object { $names -notcontains $_ })
    if ($missing.Count -gt 0) {
        return New-CvdIToolsResult $false "$action Could not confirm $($missing -join ', '). Check Device > Enable Background Scan if discovery is not already active."
    }
    return New-CvdIToolsResult $true "$action Both COM4 3204s listed. Verify live readings in LabVIEW."
} catch {
    return New-CvdIToolsResult $false "iTools check failed. $($_.Exception.Message) Check the device list in iTools."
} finally {
    if ($owned) { $lock.ReleaseMutex() }
    if ($lock) { $lock.Dispose() }
}
