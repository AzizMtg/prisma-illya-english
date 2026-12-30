# Drive the Azahar window with one process: play.ps1 <out prefix> "A 500 G 300 * A 2000 *"
# A word is a key, a number is a wait in ms, * takes a screenshot. Keys go only to that window.
param([string]$Out, [string]$Steps)
Add-Type -ReferencedAssemblies System.Drawing @'
using System; using System.Runtime.InteropServices;
public class W { [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr d, uint f);
[DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out R r);
[DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
[DllImport("user32.dll")] public static extern uint MapVirtualKey(uint c, uint t);
[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
[DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
[DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int w, int t, uint f);
public struct R { public int L, T, Rt, B; } }
'@
[void][W]::SetProcessDPIAware()
$p = Get-Process azahar -ErrorAction Stop | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
$h = $p.MainWindowHandle
# A minimized window has no picture: restore it behind the others, without taking the focus.
if ([W]::IsIconic($h)) { [void][W]::ShowWindow($h, 4); [void][W]::SetWindowPos($h, [IntPtr]1, 0, 0, 0, 0, 0x13); Start-Sleep -Milliseconds 1500 }
$n = 0
foreach ($k in ($Steps -split ' ' | Where-Object { $_ })) {
  if ($k -eq '*') {
    $r = New-Object W+R; [void][W]::GetWindowRect($h, [ref]$r)
    $b = New-Object Drawing.Bitmap ($r.Rt - $r.L), ($r.B - $r.T); $g = [Drawing.Graphics]::FromImage($b); $d = $g.GetHdc()
    [void][W]::PrintWindow($h, $d, 2); $g.ReleaseHdc($d); $b.Save("$Out.{0:d2}.png" -f $n); $n++; $g.Dispose(); $b.Dispose()
  } elseif ($k -match '^\d+$') { Start-Sleep -Milliseconds ([int]$k) }
  else {
    $vk = if ($k.Length -eq 1) { [int][char]$k } else { [int]$k.Substring(1) }
    $sc = [W]::MapVirtualKey($vk, 0)
    [void][W]::PostMessage($h, 0x100, [IntPtr]$vk, [IntPtr](1 -bor ($sc -shl 16))); Start-Sleep -Milliseconds 80
    [void][W]::PostMessage($h, 0x101, [IntPtr]$vk, [IntPtr]([int64]0xC0000001 -bor ($sc -shl 16))); Start-Sleep -Milliseconds 120
  }
}
