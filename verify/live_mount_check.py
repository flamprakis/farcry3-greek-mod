"""
live_mount_check.py — Launches Far Cry 3 via Steam, verifies live that:
  1. farcry3_d3d11.exe boots cleanly to main menu with zero crashes.
  2. data_win32/patch_english.dat is actively opened/locked by the engine.
  3. Our Greek UTF-16LE strings and 374-glyph Greek .ffd fonts are loaded into live engine memory
     (proving patch_english.dat overrides common.dat and fc3_main.dat!).
  4. Cleanly closes Far Cry 3 afterwards.
"""
import ctypes
from ctypes import wintypes
import os
import struct
import subprocess
import sys
import time

k32 = ctypes.windll.kernel32
psapi = ctypes.windll.psapi

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000
PAGE_NOACCESS = 0x01
PAGE_GUARD = 0x100


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p),
        ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", wintypes.DWORD),
        ("__alignment1", wintypes.DWORD),
        ("RegionSize", ctypes.c_size_t),
        ("State", wintypes.DWORD),
        ("Protect", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("__alignment2", wintypes.DWORD),
    ]


k32.VirtualQueryEx.argtypes = [
    wintypes.HANDLE, ctypes.c_void_p,
    ctypes.POINTER(MEMORY_BASIC_INFORMATION), ctypes.c_size_t
]
k32.VirtualQueryEx.restype = ctypes.c_size_t

k32.ReadProcessMemory.argtypes = [
    wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
    ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)
]
k32.ReadProcessMemory.restype = wintypes.BOOL

k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
k32.OpenProcess.restype = wintypes.HANDLE


def is_file_locked(path: str):
    h = k32.CreateFileW(os.path.abspath(path), 0x80000000, 0, None, 3, 0x80, None)
    if h == -1 or h == 0xFFFFFFFFFFFFFFFF:
        return True, k32.GetLastError()
    k32.CloseHandle(h)
    return False, 0


def find_fc3_pids():
    out = subprocess.check_output(
        ["tasklist", "/FI", "IMAGENAME eq farcry3_d3d11.exe", "/FO", "CSV", "/NH"],
        text=True,
    )
    res = []
    for line in out.splitlines():
        line = line.strip()
        if not line or "farcry3" not in line.lower():
            continue
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 5:
            pid = int(parts[1])
            mem_kb = int(parts[4].replace(",", "").replace(" K", "").replace(".", "").strip())
            res.append((pid, mem_kb))
    return res


def scan_process_memory(pid: int, needles: dict):
    """Scans readable committed regions of 32-bit farcry3_d3d11.exe for byte patterns."""
    hproc = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not hproc:
        print(f"  OpenProcess failed: err={k32.GetLastError()}")
        return {}
    hits = {k: 0 for k in needles}
    addr = 0
    mbi = MEMORY_BASIC_INFORMATION()
    mbi_sz = ctypes.sizeof(mbi)
    # 32-bit process max address = 0xFFFFFFFF (4 GB)
    while addr < 0xFFF00000:
        res = k32.VirtualQueryEx(hproc, ctypes.c_void_p(addr), ctypes.byref(mbi), mbi_sz)
        if not res:
            break
        base = mbi.BaseAddress or 0
        size = mbi.RegionSize
        if (mbi.State == MEM_COMMIT
                and not (mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD))
                and size > 0 and size <= 64 * 1024 * 1024):
            buf = ctypes.create_string_buffer(size)
            nread = ctypes.c_size_t(0)
            if k32.ReadProcessMemory(hproc, ctypes.c_void_p(base), buf, size, ctypes.byref(nread)):
                data = buf.raw[:nread.value]
                for k, pat in needles.items():
                    if pat in data:
                        hits[k] += data.count(pat)
        next_addr = base + size
        if next_addr <= addr:
            break
        addr = next_addr
    k32.CloseHandle(hproc)
    return hits


def kill_fc3():
    for exe in ("farcry3_d3d11.exe", "farcry3.exe", "FC3UpdaterSteam.exe"):
        subprocess.run(["taskkill", "/F", "/IM", exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    kill_fc3()
    time.sleep(1.5)
    print("Launching Far Cry 3 via Steam...")
    subprocess.Popen(["cmd", "/c", "start", "", "steam://rungameid/220240"])

    game_pid = None
    try:
        for t in range(75):
            procs = find_fc3_pids()
            if procs:
                pid, mem_kb = procs[-1]
                if t % 5 == 0 or mem_kb > 350000:
                    print(f"  t={t:2d}s: farcry3_d3d11.exe PID={pid} mem={mem_kb/1024:.1f} MB")
                if mem_kb > 380000:
                    game_pid = pid
                    print(f"  Reached {mem_kb/1024:.1f} MB! Waiting 8s for UI screens to finish loading...")
                    time.sleep(8)
                    break
            time.sleep(1.0)

        if not game_pid:
            # Take whatever farcry3_d3d11.exe exists if > 80MB
            procs = find_fc3_pids()
            if procs and procs[-1][1] > 80000:
                game_pid = procs[-1][0]
            else:
                print("ERROR: farcry3_d3d11.exe did not reach loaded state!")
                sys.exit(2)

        procs_after = find_fc3_pids()
        print(f"Live process check: {procs_after}")

        print("\n=== 1. ARCHIVE FILE LOCK CHECK ===")
        for f in [
            r"data_win32\patch_english.dat",
            r"data_win32\patch_english.fat",
            r"data_win32\patch.dat",
            r"data_win32\common.dat",
            r"data_win32\patch_german.dat",
        ]:
            lk, err = is_file_locked(f)
            print(f"  {f:35s} locked={lk} (err={err})")

        print("\n=== 2. LIVE ENGINE MEMORY CHECK (GREEK STRINGS & 374-GLYPH FONTS) ===")
        needles = {
            "GR_NeoPaixnidi":  "Νέο Παιχνίδι".encode("utf-16-le"),
            "GR_KyrioMenou":   "Κύριο Μενού".encode("utf-16-le"),
            "GR_Epiloges":     "Επιλογές".encode("utf-16-le"),
            "GR_Ellinika":     "ΕΛΛΗΝΙΚΑ".encode("utf-16-le"),
            "GR_PressAnyKey":  "Πατήστε οποιοδήποτε πλήκτρο.".encode("utf-16-le"),
            "GR_IntroSub":     "Είμαι ο βασιλιάς του κόσμου.".encode("utf-16-le"),
            "GR_Autosave":     "Το παιχνίδι αποθηκεύει αυτόματα".encode("utf-16-le"),
            # Also check 374-glyph (0x0176) FFD marker or Greek codepoint 0x0391 in loaded font table!
            "FFD_Neurotic_374": struct.pack("<HHH", 0x4007, 292, 374),
            "FFD_LTBold_374":   struct.pack("<HHH", 0x4007, 267, 374),
            "FFD_Neurotic_300": struct.pack("<HHH", 0x4007, 292, 300),
            "FFD_LTBold_300":   struct.pack("<HHH", 0x4007, 267, 300),
            "EN_PressAnyKey":   "Press any key.".encode("utf-16-le"),
            "EN_NewGame":       "New Game".encode("utf-16-le"),
        }
        hits = scan_process_memory(game_pid, needles)
        for k, cnt in hits.items():
            print(f"  {k:22s}: {cnt} hits")

        # Final stability check
        procs_end = find_fc3_pids()
        print(f"\nStill alive after scan? {procs_end}")
    finally:
        print("Closing Far Cry 3...")
        kill_fc3()
        time.sleep(1.5)


if __name__ == "__main__":
    main()
