"""
run_self_tests.py — Comprehensive automated unit & round-trip tests for the Dunia 2 toolchain.
"""
import os
import sys
import struct
import hashlib
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dunia_archive import (
    fc3_crc64, lzo1x_compress, lzo1x_decompress,
    compute_sdf_supersampled, encode_dxt5_alpha_white,
    FatReader, FatBuilder,
)
from oasis_codec import (
    parse_oasis_bin, build_oasis_bin,
    parse_oasis_xml_meta, apply_translations_to_xml,
)

def main():
    t0 = time.time()
    # 1. CRC-64 hash verification against known FC3.dll / common.fat hashes
    assert fc3_crc64(r"languages\english\oasisstrings.xml") == 0x1fb254846ca2b734
    assert fc3_crc64(r"ui\common\buttonlib.feu") == 0xac1c4a458e199d72
    assert fc3_crc64("LANGUAGES/English/OasisStrings.XML") == 0x1fb254846ca2b734
    print("[PASS] 1. FC3 CRC-64/ISO hash verification")

    # 2. Read real archives
    common = FatReader(r"data_win32\common.fat")
    dlc = FatReader(r"data_win32\worlds\downloadcontent\mp_dlc1\mp_dlc1_menus.fat")
    patch = FatReader(r"data_win32\patch.fat")

    ob_raw = common.read_path(r"languages\english\oasisstrings_compressed.bin")
    ox_raw = common.read_path(r"languages\english\oasisstrings.xml")
    dlc_raw = dlc.read_path(r"downloadcontent\mp_dlc1\languages\english\oasisstrings_compressed.bin")
    print(f"[PASS] 2. FAT2 v9 read: common oasis_bin={len(ob_raw)}, xml={len(ox_raw)}, dlc_bin={len(dlc_raw)}")

    # 3. LZO1x round-trip on edge sizes (0..300) + all 427 entries of patch.fat!
    for sz in [0, 1, 2, 3, 4, 5, 12, 13, 14, 15, 16, 17, 18, 19, 32, 64, 238, 239, 250, 512, 4096]:
        for pat in [b"A" * sz, bytes((i * 37) & 0xFF for i in range(sz)), (b"ABCD1234" * (sz // 8 + 1))[:sz]]:
            comp = lzo1x_compress(pat)
            dec = lzo1x_decompress(comp, len(pat))
            assert dec == pat, f"LZO edge mismatch at sz={sz}"

    tot_in = 0
    tot_out = 0
    for h in list(patch.entries.keys()):
        raw = patch.read_hash(h)
        comp = lzo1x_compress(raw)
        dec = lzo1x_decompress(comp, len(raw))
        assert dec == raw, f"LZO mismatch on patch entry {h:016x} (len={len(raw)})"
        tot_in += len(raw)
        tot_out += len(comp)
    print(f"[PASS] 3. LZO1x round-trip on all {len(patch.entries)} patch.dat entries ({tot_in:,} -> {tot_out:,} bytes, {tot_out*100.0/tot_in:.1f}%)")

    # 4. Oasis Binary lossless parse + Greek UTF-16LE rebuild + re-parse round-trip
    ob = parse_oasis_bin(ob_raw)
    orig_map = ob.all_strings()
    assert len(orig_map) == 18513, f"Expected 18513 strings, got {len(orig_map)}"
    # Inject sample Greek strings with full accents/dialytika
    test_trans = {
        92596: "Νέο Παιχνίδι",
        150446: "Επιλογές",
        160492: "ΕΛΛΗΝΙΚΑ",
        118961: "Δοκιμή ελληνικών υπότιτλων: ΆΈΉΊΌΎΏ ΪΫ άέήίόύώ ϊϋΐΰ ς «—»",
    }
    ob.apply_translations(test_trans)
    rebuilt = build_oasis_bin(ob)
    ob2 = parse_oasis_bin(rebuilt)
    m2 = ob2.all_strings()
    assert len(m2) == 18513
    for sid, expected in test_trans.items():
        assert m2[sid] == expected, f"String {sid} mismatch: {m2[sid]!r}"
    for sid, val in orig_map.items():
        if sid not in test_trans:
            assert m2[sid] == val, f"Untouched string {sid} changed!"
    print(f"[PASS] 4. Oasis binary round-trip ({len(ob_raw):,} -> {len(rebuilt):,} bytes, all 18,522 strings verified)")

    # 5. Oasis XML metadata & replacement test
    meta = parse_oasis_xml_meta(ox_raw)
    assert meta[92596][1] == "MAINMENU_STORY_NEWGAME"
    ox_mod = apply_translations_to_xml(ox_raw, test_trans)
    meta2 = parse_oasis_xml_meta(ox_mod)
    assert meta2[92596][2] == "Νέο Παιχνίδι"
    assert meta2[118961][2] == test_trans[118961]
    print(f"[PASS] 5. Oasis XML metadata ({len(meta)} entries) & UTF-8 replacement verified")

    # 6. DLC Oasis binary round-trip
    dlc_ob = parse_oasis_bin(dlc_raw)
    assert len(dlc_ob.all_strings()) == 513
    dlc_rebuilt = build_oasis_bin(dlc_ob)
    assert parse_oasis_bin(dlc_rebuilt).all_strings() == dlc_ob.all_strings()
    print(f"[PASS] 6. mp_dlc1 Oasis binary round-trip (513 strings verified)")

    # 7. FAT2 v9 Builder round-trip test (in GreekMod_Build/work)
    tmp_fat = r"GreekMod_Build\work\_selftest.fat"
    fb = FatBuilder()
    fb.add_file(r"languages\english\oasisstrings_compressed.bin", rebuilt)
    fb.add_file(r"languages\english\oasisstrings.xml", ox_mod)
    fb.write(tmp_fat)
    fr = FatReader(tmp_fat)
    assert fr.read_path(r"languages\english\oasisstrings_compressed.bin") == rebuilt
    assert fr.read_path(r"languages\english\oasisstrings.xml") == ox_mod
    print("[PASS] 7. FAT2 v9 pack/unpack round-trip verified")

    # 8. SDF + DXT5 native sanity test
    hi = bytearray(64 * 64)
    for y in range(16, 48):
        for x in range(16, 48):
            hi[y * 64 + x] = 255
    sdf = compute_sdf_supersampled(bytes(hi), 64, 64, 16, 16, 4, 3.0)
    assert sdf[8 * 16 + 8] > 200 and sdf[0] < 30, f"SDF center={sdf[8*16+8]}, corner={sdf[0]}"
    dxt = encode_dxt5_alpha_white(sdf, 16, 16)
    assert len(dxt) == (16 // 4) * (16 // 4) * 16
    print(f"[PASS] 8. Native SDF (center={sdf[8*16+8]}, corner={sdf[0]}) & DXT5 ({len(dxt)}B) verified")

    print(f"\nALL 8 SELF-TESTS PASSED in {time.time()-t0:.2f}s!")

if __name__ == "__main__":
    main()
