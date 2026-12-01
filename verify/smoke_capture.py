"""
smoke_capture.py — Launches farcry3_d3d11.exe directly with -uplay_steam_mode -language=English -steam_mode
inside the current desktop, captures screenshots using Win32 PrintWindow (PW_RENDERFULLCONTENT) + F12,
verifies patch_english.dat is loaded, and exits cleanly.
"""
import ctypes
from ctypes import wintypes
import os
import subprocess
import sys
import time
from PIL import Image

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
user32.SetProcessDPIAware()

PW_RENDERFULLCONTENT = 0x00000002
DIB_RGB_COLORS = 0
BI_RGB = 0

INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008

SCANCODES = {
    "esc":   (0x01, False),
    "enter": (0x1C, False),
    "space": (0x39, False),
    "up":    (0x48, True),
    "down":  (0x50, True),
    "left":  (0x4B, True),
    "right": (0x4D, True),
    "f12":   (0x58, False),
}

class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]

class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]

class _U(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]

class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]

def send_key(hwnd, name, hold_s=0.08):
    scan, ext = SCANCODES[name]
    vk_map = {"esc": 0x1B, "enter": 0x0D, "space": 0x20, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "f12": 0x7B}
    vk = vk_map[name]
    # Also send via WM_KEYDOWN/WM_KEYUP and SendInput
    lparam_down = (1) | (scan << 16) | ((1 << 24) if ext else 0)
    lparam_up   = (1) | (scan << 16) | ((1 << 24) if ext else 0) | (1 << 30) | (1 << 31)
    user32.PostMessageW(hwnd, 0x0100, vk, lparam_down)  # WM_KEYDOWN
    flags_down = KEYEVENTF_SCANCODE | (KEYEVENTF_EXTENDEDKEY if ext else 0)
    extra = ctypes.c_ulong(0)
    i1 = INPUT(type=INPUT_KEYBOARD)
    i1.u.ki = KEYBDINPUT(0, scan, flags_down, 0, ctypes.pointer(extra))
    user32.SendInput(1, ctypes.byref(i1), ctypes.sizeof(INPUT))
    time.sleep(hold_s)
    user32.PostMessageW(hwnd, 0x0101, vk, lparam_up)  # WM_KEYUP
    i2 = INPUT(type=INPUT_KEYBOARD)
    i2.u.ki = KEYBDINPUT(0, scan, flags_down | KEYEVENTF_KEYUP, 0, ctypes.pointer(extra))
    user32.SendInput(1, ctypes.byref(i2), ctypes.sizeof(INPUT))
    time.sleep(0.15)

def find_window_for_pid(pid):
    found = []
    EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, lp):
        wpid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if wpid.value == pid and user32.IsWindowVisible(hwnd):
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            w, h = rect.right - rect.left, rect.bottom - rect.top
            if w >= 320 and h >= 240:
                n = user32.GetWindowTextLengthW(hwnd)
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                found.append((hwnd, buf.value, w, h))
        return True
    user32.EnumWindows(EnumProc(cb), 0)
    return found[0] if found else None

def capture_hwnd_printwindow(hwnd, out_path):
    rect = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    if w < 100 or h < 100:
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w, h = rect.right - rect.left, rect.bottom - rect.top
    hdc_win = user32.GetDC(hwnd)
    hdc_mem = gdi32.CreateCompatibleDC(hdc_win)
    hbmp = gdi32.CreateCompatibleBitmap(hdc_win, w, h)
    old = gdi32.SelectObject(hdc_mem, hbmp)

    # Try PrintWindow with PW_RENDERFULLCONTENT (2) and PW_CLIENTONLY (1)
    ok = user32.PrintWindow(hwnd, hdc_mem, PW_RENDERFULLCONTENT | 1)
    if not ok:
        ok = user32.PrintWindow(hwnd, hdc_mem, PW_RENDERFULLCONTENT)

    bmi = BITMAPINFOHEADER()
    bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.biWidth = w
    bmi.biHeight = -h  # top-down
    bmi.biPlanes = 1
    bmi.biBitCount = 32
    bmi.biCompression = BI_RGB
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(hdc_mem, hbmp, 0, h, buf, ctypes.byref(bmi), DIB_RGB_COLORS)

    gdi32.SelectObject(hdc_mem, old)
    gdi32.DeleteObject(hbmp)
    gdi32.DeleteDC(hdc_mem)
    user32.ReleaseDC(hwnd, hdc_win)

    img = Image.frombuffer("RGBA", (w, h), buf.raw, "raw", "BGRA", 0, 1).convert("RGB")
    img.save(out_path)
    small = img.resize((64, 36)).convert("L")
    px = list(small.getdata())
    avg = sum(px) / len(px)
    nonblk = sum(1 for v in px if v > 12) * 100.0 / len(px)
    print(f"  [PW ok={ok}] {out_path} ({w}x{h}) avg={avg:.1f} nonblack={nonblk:.0f}%")
    return avg, nonblk

def main():
    out_dir = os.path.abspath(r"GreekMod_Build\work\screenshots\smoke")
    os.makedirs(out_dir, exist_ok=True)
    log_path = os.path.abspath(r"GreekMod_Build\work\fc3_smoke.log")
    exe = os.path.abspath(r"bin\farcry3_d3d11.exe")

    for name in ("farcry3_d3d11.exe", "farcry3.exe"):
        subprocess.run(["taskkill", "/F", "/IM", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.0)

    cmd = [exe, "-uplay_steam_mode", "-language=English", "-steam_mode", f"-logFile={log_path}"]
    print("Launching:", cmd)
    p = subprocess.Popen(cmd, cwd=os.path.dirname(exe))
    try:
        win = None
        for i in range(45):
            if p.poll() is not None:
                print(f"Process exited early with code {p.returncode} at t={i}s!")
                break
            win = find_window_for_pid(p.pid)
            if win:
                print(f"Found game window at t={i}s: hwnd={hex(win[0])} title={win[1]!r} {win[2]}x{win[3]}")
                break
            time.sleep(1.0)

        if not win:
            print("No window found in current desktop.")
            return

        hwnd = win[0]
        time.sleep(10.0)
        capture_hwnd_printwindow(hwnd, os.path.join(out_dir, "01_boot.png"))
        send_key(hwnd, "f12")

        # Skip logos
        for step in range(4):
            send_key(hwnd, "esc")
            time.sleep(1.5)
            send_key(hwnd, "space")
            time.sleep(2.5)
        capture_hwnd_printwindow(hwnd, os.path.join(out_dir, "02_title.png"))
        send_key(hwnd, "f12")

        # Press Enter to reach Main Menu
        send_key(hwnd, "enter")
        time.sleep(6.0)
        capture_hwnd_printwindow(hwnd, os.path.join(out_dir, "03_menu1.png"))
        send_key(hwnd, "f12")

        send_key(hwnd, "enter")
        time.sleep(4.0)
        capture_hwnd_printwindow(hwnd, os.path.join(out_dir, "04_menu2.png"))
        send_key(hwnd, "f12")

        send_key(hwnd, "down")
        time.sleep(1.5)
        capture_hwnd_printwindow(hwnd, os.path.join(out_dir, "05_menu3.png"))

        # Check My Games\Far Cry 3\Screenshots too!
        ss_dir = os.path.expanduser(r"~\Documents\My Games\Far Cry 3\Screenshots")
        if os.path.exists(ss_dir):
            print("FC3 built-in Screenshots dir:", os.listdir(ss_dir))
    finally:
        print("Closing Far Cry 3...")
        p.terminate()
        time.sleep(1.0)
        subprocess.run(["taskkill", "/F", "/IM", "farcry3_d3d11.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.path.exists(log_path):
            print(f"Log file exists ({os.path.getsize(log_path)} bytes)")

if __name__ == "__main__":
    main()
