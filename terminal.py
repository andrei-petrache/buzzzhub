"""Opens a Claude session in a visible terminal window.

Windows: Git Bash (mintty), then Windows Terminal, then cmd.
macOS: Terminal.app. Linux: x-terminal-emulator / gnome-terminal / konsole / xterm.
The command and the header with details go into a small script in relay/, so no quoted text has to
travel through the terminal's own command line.
"""
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE / "relay"


# ---------------------------------------------------------------- which terminal
def git_bash():
    """The Git for Windows folder (the one with usr/bin/mintty.exe), or None."""
    bases = [os.environ.get("ProgramFiles"), os.environ.get("ProgramW6432"), os.environ.get("ProgramFiles(x86)")]
    if os.environ.get("LOCALAPPDATA"):
        bases.append(str(Path(os.environ["LOCALAPPDATA"]) / "Programs"))
    candidates = [Path(b) / "Git" for b in bases if b]
    g = shutil.which("git")
    if g:
        candidates.append(Path(g).resolve().parent.parent)        # ...\Git\cmd\git.exe -> ...\Git
    for c in candidates:
        if (c / "usr" / "bin" / "mintty.exe").exists():
            return c
    return None


def available():
    if sys.platform == "darwin":
        return ["terminal"]
    if os.name != "nt":
        return ["linux"]
    out = []
    if git_bash():
        out.append("gitbash")
    if shutil.which("wt"):
        out.append("wt")
    out.append("cmd")
    return out


def pick(preferred):
    found = available()
    return preferred if preferred in found else found[0]


# ---------------------------------------------------------------- scripts
def _clean(s, n=120):
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def _script_path(sid, ext):
    SCRIPTS.mkdir(exist_ok=True)
    return SCRIPTS / f"open-{sid[:8]}.{ext}"


def _bash_script(sid, title, header, command, cwd, bye, env=None):
    """command = list of arguments, quoted for bash."""
    p = _script_path(sid, "sh")
    lines = ["#!/usr/bin/env bash",
             f"printf '\\033]0;%s\\007' {shlex.quote(title)}",
             f"cd {shlex.quote(cwd)} 2>/dev/null",
             "printf '\\n'"]
    for i, line in enumerate(header):
        colour = "1;33" if i == 0 else "0;37"
        lines.append(f"printf '\\033[{colour}m%s\\033[0m\\n' {shlex.quote(line)}")
    if env:                                          # only for this command, not for the shell that stays after it
        command = ["env"] + [f"{k}={v}" for k, v in env.items()] + list(command)
    lines += ["printf '\\n'",
              " ".join(shlex.quote(x) for x in command),
              # Claude turns on mouse reporting; when it is killed (😴 sleep) it can't turn it off, and every
              # mouse move then lands at the bash prompt as text like "35;130;16M". Reset the terminal modes.
              "printf '\\033[?1000l\\033[?1002l\\033[?1003l\\033[?1005l\\033[?1006l\\033[?1015l"
              "\\033[?1004l\\033[?2004l\\033[?25h\\033[0m'; stty sane 2>/dev/null",
              f"printf '\\n\\033[0;37m%s\\033[0m\\n' {shlex.quote(bye)}",
              "exec bash -i"]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return p


def _cmd_script(sid, title, header, command, cwd, bye, env=None):
    p = _script_path(sid, "cmd")
    esc = lambda s: re.sub(r'([&|<>^%"])', "", s)       # echo cannot easily print these
    q = lambda a: a if re.fullmatch(r"[\w.:\\/-]+", a) else '"' + a.replace('"', "") + '"'
    lines = ["@echo off", "chcp 65001 >nul", f"title {esc(title)}", f'cd /d "{cwd}" 2>nul', "echo."]
    lines += [f"echo {esc(line)}" if line else "echo." for line in header]
    lines += ["echo.", "setlocal"] + [f'set "{k}={v}"' for k, v in (env or {}).items()]
    lines += [" ".join(q(x) for x in command), "endlocal", "echo.", f"echo {esc(bye)}"]
    p.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
    return p


# ---------------------------------------------------------------- opening
def open_window(sid, title, header, command, cwd, preferred="auto", bye="", env=None):
    """Opens a new terminal window; env = extra variables for the command. Returns (True, terminal name) or (False, error)."""
    cwd = cwd if cwd and Path(cwd).is_dir() else str(Path.home())
    kind = pick(preferred)
    full_title = _clean(title, 60) + " · BuzzzHub"
    try:
        if kind == "gitbash":
            g = git_bash()
            s = _bash_script(sid, full_title, header, command, cwd, bye, env)
            env = dict(os.environ, MSYSTEM="MINGW64", CHERE_INVOKING="1")
            icon = g / "mingw64" / "share" / "git" / "git-for-windows.ico"
            cmd = [str(g / "usr" / "bin" / "mintty.exe"), "-t", full_title, "-s", "120,34"]
            if icon.exists():
                cmd += ["-i", str(icon)]
            cmd += ["--dir", cwd, "/usr/bin/bash", "-l", s.as_posix()]
            subprocess.Popen(cmd, cwd=cwd, env=env, close_fds=True)
            return True, "Git Bash"
        if kind == "wt":
            s = _cmd_script(sid, full_title, header, command, cwd, bye, env)
            subprocess.Popen(["wt", "-w", "new", "new-tab", "--title", full_title, "--suppressApplicationTitle",
                              "-d", cwd, "cmd", "/k", str(s)], cwd=cwd, close_fds=True)
            return True, "Windows Terminal"
        if kind == "cmd":
            s = _cmd_script(sid, full_title, header, command, cwd, bye, env)
            subprocess.Popen(["cmd", "/k", str(s)], cwd=cwd, close_fds=True,
                             creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
            return True, "cmd"
        s = _bash_script(sid, full_title, header, command, cwd, bye, env)
        s.chmod(0o755)
        if kind == "terminal":
            script = f'tell application "Terminal" to do script "bash {s.as_posix()}"'
            subprocess.Popen(["osascript", "-e", script, "-e", 'tell application "Terminal" to activate'])
            return True, "Terminal"
        for t in (["x-terminal-emulator", "-e"], ["gnome-terminal", "--"], ["konsole", "-e"], ["xterm", "-e"]):
            if shutil.which(t[0]):
                subprocess.Popen(t + ["bash", str(s)], cwd=cwd, close_fds=True)
                return True, t[0]
        return False, "no terminal found"
    except OSError as e:
        return False, f"{kind}: {e}"


# ---------------------------------------------------------------- an existing window
def bring_to_front(pid, name=None):
    """Tries to bring forward the terminal window running process pid (Windows only).
    First by the parent-process chain; if that is broken (Git Bash's launcher exits), by the window
    title: Claude puts the session name in it (e.g. "◑ backend")."""
    if os.name != "nt" or not (pid or name):
        return False
    import ctypes
    from ctypes import wintypes as w

    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32

    class PE(ctypes.Structure):
        _fields_ = [("dwSize", w.DWORD), ("cntUsage", w.DWORD), ("th32ProcessID", w.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", w.DWORD),
                    ("cntThreads", w.DWORD), ("th32ParentProcessID", w.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", w.DWORD), ("szExeFile", ctypes.c_char * 260)]

    k32.CreateToolhelp32Snapshot.restype = w.HANDLE
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    parent = {}
    e = PE()
    e.dwSize = ctypes.sizeof(PE)
    ok = k32.Process32First(snap, ctypes.byref(e))
    while ok:
        parent[e.th32ProcessID] = e.th32ParentProcessID
        ok = k32.Process32Next(snap, ctypes.byref(e))
    k32.CloseHandle(snap)

    chain, p = [], int(pid or 0)
    while p and p not in chain and len(chain) < 12:
        chain.append(p)
        p = parent.get(p)

    windows, titles = {}, []
    CB = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

    def cb(hwnd, _):
        n = u32.GetWindowTextLengthW(hwnd)
        if u32.IsWindowVisible(hwnd) and n > 0:
            wp = w.DWORD()
            u32.GetWindowThreadProcessId(hwnd, ctypes.byref(wp))
            if wp.value in chain and wp.value not in windows:
                windows[wp.value] = hwnd
            buf = ctypes.create_unicode_buffer(n + 1)
            u32.GetWindowTextW(hwnd, buf, n + 1)
            titles.append((hwnd, buf.value))
        return True

    u32.EnumWindows(CB(cb), 0)

    def show(h):
        if u32.IsIconic(h):
            u32.ShowWindow(h, 9)                    # SW_RESTORE
        u32.keybd_event(0x12, 0, 0, 0)              # Alt down: Windows then allows the focus change
        u32.SetForegroundWindow(h)
        u32.keybd_event(0x12, 0, 2, 0)
        return True

    for p in chain:                     # closest ancestor that owns a window
        if p in windows:
            return show(windows[p])
    if name:
        target = name.strip().lower()
        clean = lambda t: re.sub(r"^[^\w]+", "", t, flags=re.U).strip().lower()   # "◑ backend" -> "backend"
        exact = [h for h, t in titles if clean(t) == target]
        if len(exact) == 1:
            return show(exact[0])
    return False


# ---------------------------------------------------------------- a clean exit (😴 sleep)
# Killing Claude leaves its terminal with mouse reporting on, and every mouse move then types text like
# "35;130;16M" at the prompt, also in windows BuzzzHub did not open. So first we ask Claude to quit by
# itself: Ctrl+C typed into its console (1st stops the work, 2nd and 3rd quit), and it tidies the terminal.
def soft_exit(pid, wait=8):
    """Windows only. True if the process quit by itself within `wait` seconds."""
    if os.name != "nt":
        return False
    import ctypes
    k = ctypes.WinDLL("kernel32")
    h = k.OpenProcess(0x00100000, False, int(pid))                 # SYNCHRONIZE
    if not h:
        return False
    try:
        subprocess.run([sys.executable, str(Path(__file__).resolve()), "--ctrl-c", str(int(pid))],
                       timeout=15, capture_output=True, creationflags=0x08000000)   # CREATE_NO_WINDOW
        return k.WaitForSingleObject(h, int(wait * 1000)) == 0
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        k.CloseHandle(h)


def _type_ctrl_c(pid):
    """Runs in its own small process: joins the console of pid and types Ctrl+C three times."""
    import ctypes
    import time
    from ctypes import wintypes

    class Key(ctypes.Structure):
        _fields_ = [("down", wintypes.BOOL), ("repeat", wintypes.WORD), ("vk", wintypes.WORD),
                    ("scan", wintypes.WORD), ("char", wintypes.WCHAR), ("state", wintypes.DWORD)]

    class Event(ctypes.Union):
        _fields_ = [("key", Key), ("pad", ctypes.c_byte * 16)]

    class Record(ctypes.Structure):
        _fields_ = [("type", wintypes.WORD), ("event", Event)]

    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = wintypes.HANDLE
    k.FreeConsole()
    if not k.AttachConsole(pid):
        sys.exit(1)
    k.SetConsoleCtrlHandler(None, True)                            # the Ctrl+C is not for us
    con = k.CreateFileW("CONIN$", 0xC0000000, 3, None, 3, 0, None)
    for pause in (1.0, 0.4, 0):
        recs = (Record * 2)()
        for i, down in enumerate((1, 0)):
            recs[i].type = 1                                       # KEY_EVENT
            recs[i].event.key = Key(down, 1, 0x43, 0x2E, "\x03", 0x08)   # C, with left Ctrl
        k.WriteConsoleInputW(con, recs, 2, ctypes.byref(wintypes.DWORD()))
        time.sleep(pause)


if __name__ == "__main__" and sys.argv[1:2] == ["--ctrl-c"]:
    _type_ctrl_c(int(sys.argv[2]))
