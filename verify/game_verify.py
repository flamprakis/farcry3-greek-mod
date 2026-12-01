"""
game_verify.py — Autonomous Far Cry 3 launcher, input driver, and screenshot verifier.
Uses Win32 hardware scancodes (KEYEVENTF_SCANCODE) so DirectInput/Dunia 2 responds reliably.
"""
import argparse
import ctypes
from ctypes import wintypes
import os
import subprocess
import sys
import time
from PIL import ImageGrab

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()

INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008

# DirectInput / PC AT hardware scancodes
SCANCODES = {
    "esc":    (0x01, False),
    "enter":  (0x1C, False),
    "space":  (0x39, False),
    "up":     (0x48, True),
    "down":   (0x50, True),
    "left":   (0x4B, True),
    "right":  (0x4D, True),
    "tab":    (0x0F, False),
    "e":      (0x12, False),
    "m":      (0x32, False),
    "w":      (0x11, False),
}


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", _INPUT_UNION)]


def send_key(name: str, hold_s: float = 0.08):
    scan, ext = SCANCODES[name]
    flags_down = KEYEVENTF_SCANCODE | (KEYEVENTF_EXTENDEDKEY if ext else 0)
    flags_up = flags_down | KEYEVENTF_KEYUP
    extra = ctypes.c_ulong(0)

    inp_down = INPUT(type=INPUT_KEYBOARD)
    inp_down.union.ki = KEYBDINPUT(0, scan, flags_down, 0, ctypes.pointer(extra))
    user32.SendInput(1, ctypes.byref(inp_down), ctypes.sizeof(INPUT))
    time.sleep(hold_s)

    inp_up = INPUT(type=INPUT_KEYBOARD)
    inp_up.union.ki = KEYBDINPUT(0, scan, flags_up, 0, ctypes.pointer(extra))
    user32.SendInput(1, ctypes.byref(inp_up), ctypes.sizeof(INPUT))
    time.sleep(0.15)


def find_fc3_window():
    found = []
    EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, lparam):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n > 0:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                title = buf.value
                if "far cry 3" in title.lower():
                    rect = wintypes.RECT()
                    user32.GetWindowRect(hwnd, ctypes.byref(rect))
                    w = rect.right - rect.left
                    h = rect.bottom - rect.top
                    if w >= 640 and h >= 480:
                        found.append((hwnd, title, (rect.left, rect.top, rect.right, rect.bottom)))
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return found[0] if found else None


def grab_screen(out_path: str, hwnd_info=None):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    if hwnd_info:
        hwnd, _, rect = hwnd_info
        try:
            user32.SetForegroundWindow(hwnd)
        except Exception:
            pass
        # Use full screen if fullscreen/borderless or crop to window rect
        img = ImageGrab.grab(all_screens=False)
        sw, sh = img.size
        l, t, r, b = rect
        l = max(0, l); t = max(0, t); r = min(sw, r); b = min(sh, b)
        if r - l >= 640 and b - t >= 480:
            img = img.crop((l, t, r, b))
    else:
        img = ImageGrab.grab(all_screens=False)
    img.save(out_path)
    # Check non-black pixel ratio to confirm we captured real rendered frames
    small = img.resize((64, 36)).convert("L")
    px = list(small.getdata())
    avg = sum(px) / len(px)
    bright = sum(1 for v in px if v > 15) / len(px)
    print(f"  [SHOT] {out_path} ({img.size[0]}x{img.size[1]}, avg_luma={avg:.1f}, nonblack={bright*100:.0f}%)")
    return avg, bright


def kill_fc3():
    for exe in ("farcry3_d3d11.exe", "farcry3.exe"):
        subprocess.run(["taskkill", "/F", "/IM", exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def wait_for_window(timeout_s: int = 90):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        win = find_fc3_window()
        if win:
            print(f"  Found FC3 window: {win[1]!r} rect={win[2]} after {time.time()-t0:.1f}s")
            return win
        time.sleep(1.0)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["smoke", "menu_subtitles", "dx9"], default="smoke")
    ap.add_argument("--out", default=r"GreekMod_Build\work\screenshots\smoke")
    ap.add_argument("--launch", choices=["exe", "steam"], default="exe")
    ap.add_argument("--timeout", type=int, default=90)
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    kill_fc3()
    time.sleep(1.0)

    exe_path = os.path.abspath(r"bin\farcry3.exe" if args.mode == "dx9" else r"bin\farcry3_d3d11.exe")
    print(f"Launching Far Cry 3 ({args.mode}, via {args.launch}): {exe_path}")

    if args.launch == "steam":
        subprocess.Popen(["cmd", "/c", "start", "", "steam://rungameid/220240"])
    else:
        subprocess.Popen([exe_path], cwd=os.path.dirname(exe_path))

    try:
        win = wait_for_window(args.timeout)
        if not win:
            print("ERROR: Far Cry 3 window did not appear in time!")
            grab_screen(os.path.join(args.out, "00_timeout_desktop.png"))
            sys.exit(2)

        # Give engine time to initialize past splash/logos
        time.sleep(8.0)
        win = find_fc3_window() or win
        grab_screen(os.path.join(args.out, "01_boot.png"), win)

        # Skip intro videos / Ubisoft logos (several spaced Enter/Esc presses)
        for step in range(4):
            send_key("esc")
            time.sleep(2.0)
            send_key("space")
            time.sleep(2.5)
            win = find_fc3_window() or win
            if step == 1:
                grab_screen(os.path.join(args.out, "02_title_or_autosave.png"), win)

        # Wait a moment for Press Any Key screen and capture it
        time.sleep(3.0)
        win = find_fc3_window() or win
        grab_screen(os.path.join(args.out, "03_press_any_key.png"), win)

        # Press Enter to enter Main Menu
        send_key("enter")
        time.sleep(5.0)
        win = find_fc3_window() or win
        grab_screen(os.path.join(args.out, "04_main_menu.png"), win)

        # Press Enter again in case there was a second prompt (e.g. Uplay/connection notice)
        send_key("enter")
        time.sleep(4.0)
        win = find_fc3_window() or win
        grab_screen(os.path.join(args.out, "05_after_enter.png"), win)

        if args.mode in ("smoke", "menu_subtitles"):
            # Navigate down to Options or Story submenu and capture
            send_key("down")
            time.sleep(1.5)
            win = find_fc3_window() or win
            grab_screen(os.path.join(args.out, "06_menu_down1.png"), win)

            send_key("down")
            time.sleep(1.5)
            win = find_fc3_window() or win
            grab_screen(os.path.join(args.out, "07_menu_down2.png"), win)

            send_key("down")
            time.sleep(1.5)
            win = find_fc3_window() or win
            grab_screen(os.path.join(args.out, "08_menu_down3.png"), win)

        print("Capture sequence complete!")
    finally:
        print("Closing Far Cry 3...")
        kill_fc3()
        time.sleep(1.5)


if __name__ == "__main__":
    main()
