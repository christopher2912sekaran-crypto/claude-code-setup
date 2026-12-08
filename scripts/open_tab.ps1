# Fallback tab opener (method A12): Windows, when handoff_tab.py exits 2 (no bridge).
# Usage (one short command, folder name only):
#   powershell -NoProfile -ExecutionPolicy Bypass -File open_tab.ps1 -Folder <folder-name>
# Finds the VS Code window whose title contains " - <folder> - Visual Studio Code"
# (EnumWindows walks in z-order, so the topmost match wins), forces it forward
# (Alt tap to lift the foreground lock, AttachThreadInput, SetForegroundWindow),
# checks GetForegroundWindow 3 times 300 ms apart, waits 0.5 s, and only then runs
# code.cmd --open-url vscode://anthropic.claude-code/open. If focus never took, it
# refuses to open: the link goes to the last-focused window (Part C1).
# Exit: 0 opened, 1 window not found, 3 focus did not take.
param([Parameter(Mandatory = $true)][string]$Folder)
$ErrorActionPreference = 'Stop'

Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class CcoWin {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc f, IntPtr l);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, IntPtr p);
  [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
  [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint a, uint b, bool f);
  [DllImport("user32.dll")] public static extern void keybd_event(byte k, byte s, uint f, UIntPtr e);
  public static IntPtr Find(string needle) {
    IntPtr hit = IntPtr.Zero;
    EnumWindows((h, l) => {
      if (!IsWindowVisible(h)) return true;
      var sb = new StringBuilder(512);
      GetWindowText(h, sb, 512);
      if (sb.ToString().IndexOf(needle, StringComparison.OrdinalIgnoreCase) >= 0) { hit = h; return false; }
      return true;
    }, IntPtr.Zero);
    return hit;
  }
}
'@

$needle = " - $Folder - Visual Studio Code"
$h = [CcoWin]::Find($needle)
if ($h -eq [IntPtr]::Zero) { Write-Output "no VS Code window titled *$needle*"; exit 1 }

if ([CcoWin]::IsIconic($h)) { [void][CcoWin]::ShowWindow($h, 9) }   # SW_RESTORE
[CcoWin]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero)                    # Alt down
[CcoWin]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)                    # Alt up
$fg = [CcoWin]::GetForegroundWindow()
$me = [CcoWin]::GetCurrentThreadId()
$other = [CcoWin]::GetWindowThreadProcessId($fg, [IntPtr]::Zero)
$attached = $false
if ($other -ne 0 -and $other -ne $me) { $attached = [CcoWin]::AttachThreadInput($me, $other, $true) }
[void][CcoWin]::SetForegroundWindow($h)
if ($attached) { [void][CcoWin]::AttachThreadInput($me, $other, $false) }

for ($i = 0; $i -lt 3; $i++) {
  Start-Sleep -Milliseconds 300
  if ([CcoWin]::GetForegroundWindow() -ne $h) { Write-Output "focus did not take; refusing to open"; exit 3 }
}
Start-Sleep -Milliseconds 500
& code.cmd --open-url 'vscode://anthropic.claude-code/open'
Write-Output "opened a Claude tab in the '$Folder' window"
exit 0
