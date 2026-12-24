# Puts a "BuzzzHub" shortcut on the Desktop that opens the app without a console.
# Run:  powershell -ExecutionPolicy Bypass -File create-shortcut.ps1
$ErrorActionPreference = 'Stop'
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $dir ".venv\Scripts\python.exe"            # made by install.bat
if (-not (Test-Path -LiteralPath $python)) { $python = (Get-Command python).Source }
$pythonw = Join-Path (Split-Path $python) "pythonw.exe"
if (-not (Test-Path -LiteralPath $pythonw)) { $pythonw = $python }
$desk = [Environment]::GetFolderPath('Desktop')

# The usual WScript.Shell cannot write paths with letters outside the system code page (a user or folder named with
# "\u0219", for example), so this asks Windows directly.
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices; using System.Runtime.InteropServices.ComTypes; using System.Text;
[ComImport, Guid("000214F9-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IShellLinkW {
  void GetPath([MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int n, IntPtr d, uint f); void GetIDList(out IntPtr p); void SetIDList(IntPtr p);
  void GetDescription([MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int n); void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string s);
  void GetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int n); void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string s);
  void GetArguments([MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int n); void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string s);
  void GetHotkey(out short k); void SetHotkey(short k); void GetShowCmd(out int c); void SetShowCmd(int c);
  void GetIconLocation([MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int n, out int i); void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string s, int i);
  void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string s, uint r); void Resolve(IntPtr w, uint f); void SetPath([MarshalAs(UnmanagedType.LPWStr)] string s);
}
public static class BuzzLink {
  public static void Save(string file, string exe, string args, string dir, string icon, string about) {
    var l = (IShellLinkW)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("00021401-0000-0000-C000-000000000046")));
    l.SetPath(exe); l.SetArguments(args); l.SetWorkingDirectory(dir); l.SetIconLocation(icon, 0); l.SetDescription(about);
    ((IPersistFile)l).Save(file, true);
  }
}
'@
[BuzzLink]::Save((Join-Path $desk "BuzzzHub.lnk"), $pythonw, "`"$dir\app.py`"", $dir, "$dir\buzzzhub.ico", "Every Claude Code agent, by project")
Write-Host "Shortcut created on the Desktop: BuzzzHub"
