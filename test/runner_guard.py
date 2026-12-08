#!/usr/bin/env python3
"""Keeps the test machine's own prompts off the screen while real input
runs (GitHub's windows-11-arm image).

On that image a Windows Terminal window running wsl.exe ("Windows Subsystem
for Linux must be updated... Press any key to install") comes up in front of
Oriel in the middle of a job: keys and clicks meant for Oriel went to it,
Win+Left snapped it instead (shots/thick/6-win-left.png of run 47134758698).
This guard's own log (run 48012757485) showed who: the runner's agent,
hosted-compute-agent < provjobd.exe, runs wsl.exe every 30 seconds; on x64
it answers quietly, on ARM the stub asks to install WSL in a new window.
Closing that window as it showed (0.25 s) still let it take the keys.

So on ARM, --install points wsl.exe at this script (Image File Execution
Options, as a debugger): the agent's call ends at once, with no window, and
is written down (--stopped). The guard itself runs for the whole job: it
closes any wsl.exe window that still shows, and writes down who started it
and every change of the window in front, with the time, to
out/runner-guard.log (printed by the job's last step), so a check that fails
can be put next to what was in front then.

    python test/runner_guard.py --install  # ARM only: wsl.exe calls end quietly
    python test/runner_guard.py            # runs until the job ends
    python test/runner_guard.py --print    # the log so far
"""
import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes as wt
from pathlib import Path

LOG = Path(__file__).resolve().parent.parent / "out" / "runner-guard.log"

if "--print" in sys.argv:
    print(LOG.read_text(encoding="utf-8", errors="replace") if LOG.exists() else "(the guard wrote nothing)")
    sys.exit(0)
if sys.platform != "win32":
    sys.exit(0)

LOG.parent.mkdir(parents=True, exist_ok=True)
ARM = os.environ.get("PROCESSOR_ARCHITECTURE", "").upper() == "ARM64"
IFEO = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\wsl.exe"


def stamp(what):
    line = f"{time.strftime('%H:%M:%S', time.gmtime())}.{int(time.time() * 1000) % 1000:03d}Z {what}"
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


if "--stopped" in sys.argv:
    # Started by Windows in place of wsl.exe: the call is said, and ends.
    stamp("a wsl.exe call ended quietly: " + " ".join(sys.argv[sys.argv.index("--stopped") + 1:]))
    sys.exit(0)

if "--install" in sys.argv:
    if not ARM:
        print("x64: wsl.exe answers the runner's agent without a window, left as it is")
        sys.exit(0)
    import winreg
    pyw = Path(sys.executable).with_name("pythonw.exe")  # no console, so no window
    command = f'"{pyw}" "{Path(__file__).resolve()}" --stopped'
    for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, IFEO, 0, winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE | view) as k:
            winreg.SetValueEx(k, "Debugger", 0, winreg.REG_SZ, command)
            got = winreg.QueryValueEx(k, "Debugger")[0]
    stamp(f"wsl.exe calls end quietly from now: {got}")
    print(f"wsl.exe -> {got}")
    sys.exit(0)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32 = ctypes.WinDLL("user32", use_last_error=True)


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


kernel32.CreateToolhelp32Snapshot.restype = wt.HANDLE
kernel32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
kernel32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
kernel32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
kernel32.CloseHandle.argtypes = [wt.HANDLE]
user32.GetForegroundWindow.restype = wt.HWND
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.IsWindowVisible.argtypes = [wt.HWND]
EnumProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
user32.EnumWindows.argtypes = [EnumProc, wt.LPARAM]


def processes():
    """pid -> (parent pid, exe)."""
    out = {}
    snap = kernel32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if not snap or snap == wt.HANDLE(-1).value:
        return out
    e = PROCESSENTRY32W()
    e.dwSize = ctypes.sizeof(PROCESSENTRY32W)
    ok = kernel32.Process32FirstW(snap, ctypes.byref(e))
    while ok:
        out[e.th32ProcessID] = (e.th32ParentProcessID, e.szExeFile)
        ok = kernel32.Process32NextW(snap, ctypes.byref(e))
    kernel32.CloseHandle(snap)
    return out


def title(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value


def pid_of(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


say = stamp


def chain(pid, procs, depth=8):
    """The process and its ancestors: name (pid) < parent < ..."""
    seen, parts = set(), []
    while pid and pid not in seen and len(parts) < depth:
        seen.add(pid)
        if pid not in procs:
            parts.append(f"? ({pid}, gone)")
            break
        parent, exe = procs[pid]
        parts.append(f"{exe} ({pid})")
        pid = parent
    return " < ".join(parts)


def command_lines(pids):
    """Each process's command line, asked of Windows once (slow: only when something is found)."""
    if not pids:
        return {}
    ids = ",".join(str(p) for p in pids)
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"Get-CimInstance Win32_Process | Where-Object {{ @({ids}) -contains $_.ProcessId }} | ForEach-Object {{ \"$($_.ProcessId)`t$($_.CommandLine)\" }}"],
                           capture_output=True, text=True, timeout=30)
        return dict(l.split("\t", 1) for l in r.stdout.splitlines() if "\t" in l)
    except Exception as e:
        return {"?": str(e)}


def wsl_windows(procs):
    """Visible top-level windows showing wsl.exe (Windows Terminal's tab title)."""
    found = []

    def each(hwnd, _):
        if user32.IsWindowVisible(hwnd) and "wsl" in title(hwnd).lower():
            found.append((hwnd, pid_of(hwnd)))
        return True
    user32.EnumWindows(EnumProc(each), 0)
    return found


say(f"guard up (pid {os.getpid()})")
handled = set()
last_front = None
while True:
    try:
        procs = processes()
        # The prompt: wsl.exe itself (on ARM, where it asks; on x64 it
        # answers the agent and goes), and the window it shows in.
        wsl = [pid for pid, (_, exe) in procs.items() if ARM and exe.lower() in ("wsl.exe", "wslhost.exe") and pid not in handled]
        wins = [(h, p) for h, p in wsl_windows(procs) if p not in handled]
        if wsl or wins:
            for pid in wsl:
                say(f"wsl: {chain(pid, procs)}")
            for h, p in wins:
                say(f"window '{title(h)}': {chain(p, procs)}")
            ancestors = set()
            for pid in wsl + [p for _, p in wins]:
                q, n = pid, 0
                while q in procs and n < 6:
                    ancestors.add(q)
                    q, n = procs[q][0], n + 1
            # Closed first (it is in front now), asked about after.
            for pid in wsl + [p for _, p in wins]:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
                handled.add(pid)
            say("closed")
            for pid, line in sorted(command_lines(sorted(ancestors)).items()):
                say(f"  {pid}: {line}")
        hwnd = user32.GetForegroundWindow()
        front = (hwnd, title(hwnd)) if hwnd else (None, "")
        if front != last_front:
            last_front = front
            p = pid_of(hwnd) if hwnd else 0
            say(f"in front: '{front[1]}' {chain(p, procs, 3) if p else '(nothing)'}")
    except Exception as e:
        say(f"guard error: {e}")
    time.sleep(0.25)
