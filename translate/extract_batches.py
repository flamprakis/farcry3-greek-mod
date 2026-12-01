"""
extract_batches.py — Extracts ALL localizable strings from Far Cry 3 (common.dat + mp_dlc1_menus.dat
+ oasisstrings_editor.xml extras) into contextual JSON batches (~150 strings per batch)
grouped by section and sorted by string_id so dialogue scenes stay together.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
from dunia_archive import FatReader
from oasis_codec import parse_oasis_bin, parse_oasis_xml_meta

PLACEHOLDER_RE = re.compile(
    r"(%[0-9\.\-\+#]*[diuoxXfFeEgGaAcspn%]|<img\b[^>]*>|<font\b[^>]*>|</font>|<br\s*/?>|"
    r"\[(?:month|day|year|hour|minutes|seconds|Start|Back|A|B|X|Y|LB|RB|LT|RT|LS|RS)\])",
    re.IGNORECASE,
)

# Strings that are purely non-translatable (empty, whitespace, numbers/punctuation only, URLs, file paths)
PURE_NONTEXT_RE = re.compile(r"^[\s0-9\.\,\:\;\-\+\/\(\)\[\]\{\}\%\$\#\@\!\?\_\=\*\|\\]*$")


def extract_placeholders(text: str):
    return PLACEHOLDER_RE.findall(text)


def main():
    out_dir = r"GreekMod_Build\work\batches_in"
    os.makedirs(out_dir, exist_ok=True)

    common = FatReader(r"data_win32\common.fat")
    dlc = FatReader(r"data_win32\worlds\downloadcontent\mp_dlc1\mp_dlc1_menus.fat")

    ob_common = parse_oasis_bin(common.read_path(r"languages\english\oasisstrings_compressed.bin"))
    ox_common_meta = parse_oasis_xml_meta(common.read_path(r"languages\english\oasisstrings.xml"))
    ox_editor_meta = parse_oasis_xml_meta(common.read_path(r"languages\english\oasisstrings_editor.xml"))

    ob_dlc = parse_oasis_bin(dlc.read_path(r"downloadcontent\mp_dlc1\languages\english\oasisstrings_compressed.bin"))
    ox_dlc_meta = parse_oasis_xml_meta(dlc.read_path(r"downloadcontent\mp_dlc1\languages\english\oasisstrings.xml"))

    # Build master string table keyed by string_id (remember: verified all sids in common bin are unique,
    # check overlap between common and dlc!)
    common_strs = ob_common.all_strings()
    dlc_strs = ob_dlc.all_strings()
    overlap = set(common_strs.keys()) & set(dlc_strs.keys())
    print(f"Common binary strings: {len(common_strs)}, DLC binary strings: {len(dlc_strs)}, ID overlap: {len(overlap)}")

    # Check XML-only extras in common & editor
    xml_only = {sid: v for sid, v in ox_common_meta.items() if sid not in common_strs}
    editor_only = {sid: v for sid, v in ox_editor_meta.items() if sid not in common_strs and sid not in ox_common_meta}
    print(f"XML-only extras: common={len(xml_only)}, editor={len(editor_only)}")

    # Build unified list of records: key = f"{source}:{sid}" (source in 'main', 'dlc', 'xml_extra')
    records = []
    auto_passthrough = {}

    def add_record(source: str, sid: int, text: str, meta_dict: dict):
        sec, enum_name, _ = meta_dict.get(sid, ("Unknown", str(sid), text))
        key = f"{source}:{sid}"
        if not text or PURE_NONTEXT_RE.match(text):
            auto_passthrough[key] = text
            return
        records.append({
            "key": key,
            "source": source,
            "id": sid,
            "section": sec,
            "enum": enum_name,
            "en": text,
            "placeholders": extract_placeholders(text),
        })

    for sid, txt in common_strs.items():
        add_record("main", sid, txt, ox_common_meta)
    for sid, (sec, enum_name, txt) in xml_only.items():
        add_record("xml_extra", sid, txt, ox_common_meta)
    for sid, (sec, enum_name, txt) in editor_only.items():
        add_record("editor_extra", sid, txt, ox_editor_meta)
    for sid, txt in dlc_strs.items():
        add_record("dlc", sid, txt, ox_dlc_meta)

    # Sort cleanly: Menus/UI/HUD first (non-Subtitles grouped by section), then Subtitles sorted by ID, then DLC!
    def sort_key(r):
        if r["source"] == "dlc":
            grp = 3
        elif r["section"] == "Subtitles":
            grp = 2
        elif r["section"] in ("InGameEditor", "InGameEditor_PC", "IGE_DLC1"):
            grp = 1
        else:
            grp = 0
        return (grp, r["section"], r["id"])

    records.sort(key=sort_key)

    # Partition into batches of ~150 strings (or max ~10,000 English chars per batch so every agent
    # response fits easily within output token limits without truncation!)
    MAX_ITEMS = 140
    MAX_CHARS = 8500
    batches = []
    cur = []
    cur_chars = 0
    for r in records:
        r_len = len(r["en"])
        if cur and (len(cur) >= MAX_ITEMS or cur_chars + r_len > MAX_CHARS):
            batches.append(cur)
            cur = []
            cur_chars = 0
        cur.append(r)
        cur_chars += r_len
    if cur:
        batches.append(cur)

    manifest = {
        "total_translatable": len(records),
        "total_passthrough": len(auto_passthrough),
        "num_batches": len(batches),
        "batches": [],
    }
    for idx, b in enumerate(batches):
        bname = f"batch_{idx:04d}.json"
        bpath = os.path.join(out_dir, bname)
        secs = sorted(set(x["section"] for x in b))
        payload = {
            "batch_id": idx,
            "sections": secs,
            "count": len(b),
            "items": b,
        }
        with open(bpath, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        manifest["batches"].append({
            "batch_id": idx,
            "file": bname,
            "count": len(b),
            "chars": sum(len(x["en"]) for x in b),
            "sections": secs[:5],
        })

    with open(r"GreekMod_Build\work\passthrough.json", "w", encoding="utf-8") as f:
        json.dump(auto_passthrough, f, ensure_ascii=False, indent=2)
    with open(r"GreekMod_Build\work\manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"Extracted {len(records)} translatable strings + {len(auto_passthrough)} passthrough -> {len(batches)} batches in {out_dir}")


if __name__ == "__main__":
    main()
