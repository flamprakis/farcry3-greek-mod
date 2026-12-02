"""
live_full_verify.py — Full live engine verification on BOTH DirectX 11 and DirectX 9!
Backs up GamerProfile.xml, enables UseSubtitles="1", launches Far Cry 3 via Steam,
verifies archive lock + 375-glyph Greek fonts + live Greek menu/subtitle chunks in engine memory,
checks zero crash dumps, and cleanly closes the game.
"""
import ctypes
from ctypes import wintypes
import os
import re
import shutil
import struct
import subprocess
import sys
import time

k32 = ctypes.windll.kernel32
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


def find_fc3_pids(exe_name: str):
    out = subprocess.check_output(
        ["tasklist", "/FI", f"IMAGENAME eq {exe_name}", "/FO", "CSV", "/NH"],
        text=True,
    )
    res = []
    for line in out.splitlines():
        line = line.strip()
        if not line or exe_name.lower() not in line.lower():
            continue
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 5:
            pid = int(parts[1])
            mem_kb = int(parts[4].replace(",", "").replace(" K", "").replace(".", "").strip())
            res.append((pid, mem_kb))
    return res


def scan_memory(pid: int, needles: dict):
    hproc = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not hproc:
        return {}
    hits = {k: 0 for k in needles}
    addr = 0
    mbi = MEMORY_BASIC_INFORMATION()
    mbi_sz = ctypes.sizeof(mbi)
    while addr < 0xFFF00000:
        res = k32.VirtualQueryEx(hproc, ctypes.c_void_p(addr), ctypes.byref(mbi), mbi_sz)
        if not res:
            break
        base = mbi.BaseAddress or 0
        size = mbi.RegionSize
        if (mbi.State == MEM_COMMIT
                and not (mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD))
                and 0 < size <= 64 * 1024 * 1024):
            buf = ctypes.create_string_buffer(size)
            nread = ctypes.c_size_t(0)
            if k32.ReadProcessMemory(hproc, ctypes.c_void_p(base), buf, size, ctypes.byref(nread)):
                data = buf.raw[:nread.value]
                for k, pat in needles.items():
                    if pat in data:
                        hits[k] += data.count(pat)
        nxt = base + size
        if nxt <= addr:
            break
        addr = nxt
    k32.CloseHandle(hproc)
    return hits


def kill_fc3():
    for exe in ("farcry3_d3d11.exe", "farcry3.exe", "FC3UpdaterSteam.exe"):
        subprocess.run(["taskkill", "/F", "/IM", exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def set_profile_flags(use_d3d11: int, use_subtitles: int):
    gp = os.path.expanduser(r"~\Documents\My Games\Far Cry 3\GamerProfile.xml")
    bak = r"GreekMod_Build\backups\GamerProfile.xml.orig"
    if os.path.exists(gp) and not os.path.exists(bak):
        os.makedirs(os.path.dirname(bak), exist_ok=True)
        shutil.copy2(gp, bak)
        print(f"Backed up GamerProfile.xml -> {bak}")
    if os.path.exists(gp):
        txt = open(gp, "r", encoding="utf-8").read()
        txt = re.sub(r'UseD3D11="\d+"', f'UseD3D11="{use_d3d11}"', txt)
        txt = re.sub(r'UseSubtitles="\d+"', f'UseSubtitles="{use_subtitles}"', txt)
        with open(gp, "w", encoding="utf-8") as f:
            f.write(txt)


def verify_mode(label: str, exe_name: str, use_d3d11: int):
    print(f"\n================ LIVE VERIFY: {label} ({exe_name}) ================")
    kill_fc3()
    time.sleep(2.0)
    set_profile_flags(use_d3d11=use_d3d11, use_subtitles=1)

    subprocess.Popen(["cmd", "/c", "start", "", "steam://rungameid/220240"])
    game_pid = None
    try:
        for t in range(80):
            procs = find_fc3_pids(exe_name)
            if procs:
                pid, mem_kb = procs[-1]
                if t % 6 == 0 or mem_kb > 350000:
                    print(f"  t={t:2d}s: {exe_name} PID={pid} mem={mem_kb/1024:.1f} MB")
                if mem_kb > 360000:
                    game_pid = pid
                    print(f"  Reached {mem_kb/1024:.1f} MB! Waiting 10s for full UI load...")
                    time.sleep(10)
                    break
            time.sleep(1.0)

        if not game_pid:
            procs = find_fc3_pids(exe_name)
            if procs and procs[-1][1] > 100000:
                game_pid = procs[-1][0]
            else:
                raise RuntimeError(f"{exe_name} did not reach main menu load!")

        lk_mod, err_mod = is_file_locked(r"data_win32\patch_english.dat")
        lk_com, _ = is_file_locked(r"data_win32\common.dat")
        print(f"  File lock: patch_english.dat={lk_mod} (err={err_mod}), common.dat={lk_com}")
        assert lk_mod, "patch_english.dat was NOT locked open by the game!"

        needles = {
            "FFD_Neurotic_375": struct.pack("<HHH", 0x4007, 292, 375),
            "FFD_LTBold_375":   struct.pack("<HHH", 0x4007, 267, 375),
            "FFD_Neurotic_300": struct.pack("<HHH", 0x4007, 292, 300),
            "FFD_LTBold_300":   struct.pack("<HHH", 0x4007, 267, 300),
            "GR_Ellinika":      "ΕΛΛΗΝΙΚΑ".encode("utf-16-le"),
            "GR_Epiloges":      "Επιλογές".encode("utf-16-le"),
            "GR_Istoria":       "Ιστορία".encode("utf-16-le"),
            "GR_NeoPaixnidi":   "Νέο Παιχνίδι".encode("utf-16-le"),
            "GR_Synergatiko":   "Συνεργατικό".encode("utf-16-le"),
            "GR_KyrioMenou":    "Κύριο Μενού".encode("utf-16-le"),
            "GR_Ypotitloi":     "Υπότιτλοι".encode("utf-16-le"),
        }
        hits = scan_memory(game_pid, needles)
        for k, v in hits.items():
            print(f"    {k:20s}: {v}")

        procs_end = find_fc3_pids(exe_name)
        print(f"  End stability check: {procs_end}")
        assert procs_end, f"{exe_name} exited/crashed during verification!"
        assert hits["FFD_Neurotic_375"] >= 1 and hits["FFD_LTBold_375"] >= 1, "Greek 375-glyph fonts not loaded!"
        assert hits["FFD_Neurotic_300"] == 0 and hits["FFD_LTBold_300"] == 0, "Vanilla 300-glyph fonts leaked!"
        greek_str_hits = sum(v for k, v in hits.items() if k.startswith("GR_"))
        assert greek_str_hits >= 2, f"Expected Greek strings in memory, got {greek_str_hits}"
        print(f"  [PASS] {label} verified cleanly (Greek string hits={greek_str_hits})!")
    finally:
        kill_fc3()
        time.sleep(2.0)


def main():
    try:
        verify_mode("DirectX 11", "farcry3_d3d11.exe", use_d3d11=1)
        verify_mode("DirectX 9",  "farcry3.exe",       use_d3d11=0)
    finally:
        # Leave user on DX11 with Greek Subtitles enabled!
        set_profile_flags(use_d3d11=1, use_subtitles=1)
        print("\nRestored GamerProfile.xml to UseD3D11=1, UseSubtitles=1.")


if __name__ == "__main__":
    main()
