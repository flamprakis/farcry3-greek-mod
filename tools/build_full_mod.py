"""
build_full_mod.py — Compiles all verified Greek translations + Greek FireUI SDF fonts
into data_win32/patch_english.dat + patch_english.fat and mirrors into GreekMod_Portable/.
Also supports --fallback-patch-merge if needed (backing up original patch.dat/.fat as .orig).
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dunia_archive import FatReader, FatBuilder
from oasis_codec import (
    parse_oasis_bin, build_oasis_bin, apply_translations_to_xml
)
from font_builder import build_all_greek_fonts


def load_all_translations():
    manifest = json.load(open(r"GreekMod_Build\work\manifest.json", encoding="utf-8"))
    passthrough = json.load(open(r"GreekMod_Build\work\passthrough.json", encoding="utf-8"))

    by_source = {"main": {}, "dlc": {}, "xml_extra": {}, "editor_extra": {}}

    for k, val in passthrough.items():
        src, sid_s = k.split(":", 1)
        by_source[src][int(sid_s)] = val

    out_dir = r"GreekMod_Build\work\batches_out"
    for binfo in manifest["batches"]:
        p = os.path.join(out_dir, binfo["file"])
        if not os.path.exists(p):
            raise FileNotFoundError(f"Missing translated batch: {p}")
        data = json.load(open(p, encoding="utf-8"))
        trans = data.get("translations", data)
        for k, val in trans.items():
            src, sid_s = k.split(":", 1)
            by_source[src][int(sid_s)] = val

    return by_source


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", choices=["patch_english", "patch_merge"], default="patch_english")
    args = ap.parse_args()

    print("=== 1. Building Greek FireUI SDF fonts ===")
    font_files = build_all_greek_fonts(
        out_dir=r"GreekMod_Build\work\fonts",
        preview_dir=r"GreekMod_Build\work\font_previews",
    )

    print("=== 2. Loading all Greek translations ===")
    by_source = load_all_translations()
    main_trans = dict(by_source["main"])
    xml_trans = dict(main_trans)
    xml_trans.update(by_source["xml_extra"])
    editor_trans = dict(xml_trans)
    editor_trans.update(by_source["editor_extra"])
    dlc_trans = dict(by_source["dlc"])

    # Always guarantee subtitle language option label is ΕΛΛΗΝΙΚΑ
    main_trans[160492] = "ΕΛΛΗΝΙΚΑ"
    xml_trans[160492] = "ΕΛΛΗΝΙΚΑ"
    editor_trans[160492] = "ΕΛΛΗΝΙΚΑ"

    print(f"  Loaded: main={len(main_trans)}, xml={len(xml_trans)}, editor={len(editor_trans)}, dlc={len(dlc_trans)}")

    print("=== 3. Compiling Oasis binaries & XMLs ===")
    common = FatReader(r"data_win32\common.fat")
    dlc_arch = FatReader(r"data_win32\worlds\downloadcontent\mp_dlc1\mp_dlc1_menus.fat")

    ob_main = parse_oasis_bin(common.read_path(r"languages\english\oasisstrings_compressed.bin"))
    n_rep_main = ob_main.apply_translations(main_trans)
    new_ob_main = build_oasis_bin(ob_main)
    assert len(parse_oasis_bin(new_ob_main).all_strings()) == len(ob_main.all_strings())

    new_ox_main = apply_translations_to_xml(common.read_path(r"languages\english\oasisstrings.xml"), xml_trans)
    new_ox_editor = apply_translations_to_xml(common.read_path(r"languages\english\oasisstrings_editor.xml"), editor_trans)

    ob_dlc = parse_oasis_bin(dlc_arch.read_path(r"downloadcontent\mp_dlc1\languages\english\oasisstrings_compressed.bin"))
    n_rep_dlc = ob_dlc.apply_translations(dlc_trans)
    new_ob_dlc = build_oasis_bin(ob_dlc)
    assert len(parse_oasis_bin(new_ob_dlc).all_strings()) == len(ob_dlc.all_strings())

    new_ox_dlc = apply_translations_to_xml(
        dlc_arch.read_path(r"downloadcontent\mp_dlc1\languages\english\oasisstrings.xml"), dlc_trans
    )

    print(f"  Compiled main oasis_bin ({n_rep_main} strings, {len(new_ob_main):,} B) + dlc oasis_bin ({n_rep_dlc} strings, {len(new_ob_dlc):,} B)")

    mod_files = dict(font_files)
    mod_files[r"languages\english\oasisstrings_compressed.bin"] = new_ob_main
    mod_files[r"languages\english\oasisstrings.xml"] = new_ox_main
    mod_files[r"languages\english\oasisstrings_editor.xml"] = new_ox_editor
    mod_files[r"downloadcontent\mp_dlc1\languages\english\oasisstrings_compressed.bin"] = new_ob_dlc
    mod_files[r"downloadcontent\mp_dlc1\languages\english\oasisstrings.xml"] = new_ox_dlc

    print(f"=== 4. Packing archive ({args.target}) ===")
    fb = FatBuilder()
    if args.target == "patch_merge":
        # Non-destructively back up original patch.fat/.dat if not already backed up!
        orig_fat = r"data_win32\patch.fat"
        orig_dat = r"data_win32\patch.dat"
        bak_fat = r"GreekMod_Build\backups\patch.fat.orig"
        bak_dat = r"GreekMod_Build\backups\patch.dat.orig"
        os.makedirs(r"GreekMod_Build\backups", exist_ok=True)
        if not os.path.exists(bak_fat):
            shutil.copy2(orig_fat, bak_fat)
            shutil.copy2(orig_dat, bak_dat)
            print("  Backed up original patch.fat/.dat to GreekMod_Build/backups/")
        base = FatReader(bak_fat)
        for h in base.entries:
            fb.add_raw_hash(h, base.read_hash(h), compress=True)
        out_fat = orig_fat
    else:
        out_fat = r"data_win32\patch_english.fat"

    for rel_path, data in mod_files.items():
        fb.add_file(rel_path, data, compress=True)
    fb.write(out_fat)

    # Round-trip verify EVERY embedded mod file via SHA-256!
    fr = FatReader(out_fat)
    for rel_path, data in mod_files.items():
        got = fr.read_path(rel_path)
        assert hashlib.sha256(got).digest() == hashlib.sha256(data).digest(), f"SHA mismatch on {rel_path}"

    out_dat = out_fat[:-4] + ".dat"
    print(f"SUCCESS: Verified {out_fat} ({os.path.getsize(out_fat):,} B) + {out_dat} ({os.path.getsize(out_dat):,} B)")

    # Mirror into GreekMod_Portable/data_win32/
    port_dir = r"GreekMod_Portable\data_win32"
    os.makedirs(port_dir, exist_ok=True)
    shutil.copy2(out_fat, os.path.join(port_dir, os.path.basename(out_fat)))
    shutil.copy2(out_dat, os.path.join(port_dir, os.path.basename(out_dat)))
    print(f"Mirrored portable package to {port_dir}")


if __name__ == "__main__":
    main()
