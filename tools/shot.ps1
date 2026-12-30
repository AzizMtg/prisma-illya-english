# Screenshot the Azahar window: shot.ps1 <out.png>. Keys go only to that window: shot.ps1 <out.png> -Keys "A,A,M"
param([string]$Out, [string]$Keys = "", [int]$Hold = 80, [int]$Gap = 400)
Add-Type -ReferencedAssemblies System.Drawing @'
using System; using System.Runtime.InteropServices;
public class W { [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr d, uint f);
[DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out R r);
[DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
[DllImport("user32.dll")] public static extern uint MapVirtualKey(uint c, uint t);
[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
public struct R { public int L, T, Rt, B; } }
'@
[void][W]::SetProcessDPIAware()
$p = Get-Process azahar -ErrorAction Stop | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
$h = $p.MainWindowHandle
foreach ($k in ($Keys -split ',' | Where-Object { $_ })) {
  $vk = if ($k.Length -eq 1) { [int][char]$k } else { [int]$k }
  $sc = [W]::MapVirtualKey($vk, 0)
  [void][W]::PostMessage($h, 0x100, [IntPtr]$vk, [IntPtr](1 -bor ($sc -shl 16))); Start-Sleep -Milliseconds $Hold
  [void][W]::PostMessage($h, 0x101, [IntPtr]$vk, [IntPtr]([int64]0xC0000001 -bor ($sc -shl 16))); Start-Sleep -Milliseconds $Gap
}
$r = New-Object W+R; [void][W]::GetWindowRect($h, [ref]$r)
$b = New-Object Drawing.Bitmap ($r.Rt - $r.L), ($r.B - $r.T); $g = [Drawing.Graphics]::FromImage($b); $d = $g.GetHdc()
[void][W]::PrintWindow($h, $d, 2); $g.ReleaseHdc($d); $b.Save($Out); "$($p.MainWindowTitle) $($b.Width)x$($b.Height)"
