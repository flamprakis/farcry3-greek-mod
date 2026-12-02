"""
qa_validate.py — Strict automated QA gate for all 19,085 Far Cry 3 Greek strings.
Checks:
  1. 100% coverage (0 missing, 0 empty)
  2. 100% placeholder & FireUI/HTML markup parity
  3. 100% glyph coverage in both generated .ffd fonts (0 missing glyphs possible!)
  4. Leftover untranslated English detection
  5. UI button/label overflow guard
Outputs GreekMod_Build/work/qa_report.json with machine-readable fix lists.
"""
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
from font_builder import parse_ffd

# Format specifiers & FireUI inline markup that must match verbatim between EN and EL
PRINTF_RE = re.compile(r"%(?:\d+\$)?[0-9\.\-\+#]*[diuoxXfFeEgGaAcspn]")
HTML_TAG_RE = re.compile(r"<(?:/?font\b[^>]*|img\b[^>]*|br\s*/?|/?b\b[^>]*)>", re.IGNORECASE)
BRACKET_VAR_RE = re.compile(r"\[(?:month|day|year|hour|minutes|seconds|Start|Back)\]")

# Common English stopwords to catch accidentally untranslated prose
EN_STOPWORDS = {
    "the", "and", "you", "that", "with", "this", "for", "from", "have", "your",
    "will", "are", "not", "but", "what", "there", "they", "been", "were", "their",
    "would", "could", "should", "about", "which", "when", "where", "press", "select",
    "click", "weapon", "mission", "enemy", "enemies", "player", "players", "continue",
    "options", "settings", "cancel", "delete", "confirm", "loading", "saving",
    "please", "cannot", "unable", "failed", "error", "warning", "unlock", "locked",
    "complete", "completed", "objective", "health", "damage", "reload", "shoot",
}

# Allowed Latin-only short strings (weapons, tech acronyms, brand names, proper names, keys)
ALLOWED_LATIN_RE = re.compile(
    r"^(?:[A-Z0-9\.\-\+\/\#\_\:\;\,\!\?\(\)\[\]\{\}\%\$\'\"\s]{1,30}|"
    r"(?:\[[a-z0-9_]+\]|\{[a-z0-9_\$]+\}|%[0-9\.]*[a-z]|[\(\)\#\s\%\$\/])+|"
    r"Scheiße!|"
    r".*(?:Far Cry|Uplay|Ubisoft|DirectX|MSAA|FXAA|SSAO|HDAO|HBAO|V-Sync|HDMI|NVIDIA|AMD|Intel|"
    r"Windows|Xbox|PlayStation|Steam|Facebook|Twitter|YouTube|PunkBuster|Dolby|DTS|"
    r"AK-47|RPG-7|SPAS-12|MP5|PKM|SVD|Z93|P416|BZ19|MS16|STG-90|GL-94|M700|M14|D50|M133|"
    r"1887|1911|6P9|A2000|U100|MKG|Vector|Skorpion|Magnum|Shadow|Shredder|Bushman|AMR|"
    r"Bull|Cannon|Ripper|Tatau|Vaas|Jason|Citra|Hoyt|Dennis|Liza|Daisy|Oliver|Keith|"
    r"Grant|Riley|Buck|Sam|Willis|Hurk|Rakyat|Amanaki|Badtown|OK|XP|DLC|FPS|FOV|HQ|MP|SP|CO-OP|HUD).*)$",
    re.IGNORECASE,
)


def load_font_codepoints(ffd_path: str) -> set:
    with open(ffd_path, "rb") as f:
        ffd = parse_ffd(f.read())
    return {g["cp"] for g in ffd["glyphs"]}


def has_greek(s: str) -> bool:
    return any(0x0370 <= ord(c) <= 0x03FF for c in s)


def main():
    in_dir = r"GreekMod_Build\work\batches_in"
    out_dir = r"GreekMod_Build\work\batches_out"
    manifest = json.load(open(r"GreekMod_Build\work\manifest.json", encoding="utf-8"))

    # Load generated font codepoint sets (fallback to checking fonts if built)
    n_cps = load_font_codepoints(r"GreekMod_Build\work\fonts\trade_gothic_neurotic_default.ffd")
    b_cps = load_font_codepoints(r"GreekMod_Build\work\fonts\tradegothic_lt_bold_default.ffd")
    both_cps = n_cps & b_cps

    missing_batches = []
    errors = []  # list of dicts
    warnings = []
    missing_glyphs = collections.Counter()
    total_checked = 0
    total_ok = 0

    for binfo in manifest["batches"]:
        bfile = binfo["file"]
        in_path = os.path.join(in_dir, bfile)
        out_path = os.path.join(out_dir, bfile)
        in_data = json.load(open(in_path, encoding="utf-8"))
        if not os.path.exists(out_path):
            missing_batches.append(binfo["batch_id"])
            continue
        out_data = json.load(open(out_path, encoding="utf-8"))
        # out_data is dict key -> translated string (or {"translations": {...}})
        trans = out_data.get("translations", out_data) if isinstance(out_data, dict) else {}

        for item in in_data["items"]:
            total_checked += 1
            key = item["key"]
            en = item["en"]
            sec = item["section"]
            enum_name = item["enum"]
            el = trans.get(key)

            item_errs = []
            if el is None or not isinstance(el, str) or not el.strip():
                item_errs.append("MISSING_OR_EMPTY")
            else:
                # 1. Printf placeholder parity
                en_pf = collections.Counter(PRINTF_RE.findall(en))
                el_pf = collections.Counter(PRINTF_RE.findall(el))
                if en_pf != el_pf:
                    item_errs.append(f"PRINTF_MISMATCH: en={dict(en_pf)} el={dict(el_pf)}")

                # 2. Inline FireUI HTML/img/font tag parity
                en_tags = collections.Counter(HTML_TAG_RE.findall(en))
                el_tags = collections.Counter(HTML_TAG_RE.findall(el))
                if en_tags != el_tags:
                    item_errs.append(f"TAG_MISMATCH: en={dict(en_tags)} el={dict(el_tags)}")

                # 3. Date/button bracket vars
                en_bv = collections.Counter(BRACKET_VAR_RE.findall(en))
                el_bv = collections.Counter(BRACKET_VAR_RE.findall(el))
                if en_bv != el_bv:
                    item_errs.append(f"BRACKET_VAR_MISMATCH: en={dict(en_bv)} el={dict(el_bv)}")

                # 4. Glyph coverage (strip markup tags first since FireUI parses <img ...>/<font ...>)
                visible_el = HTML_TAG_RE.sub("", el)
                bad_chars = []
                for ch in visible_el:
                    cp = ord(ch)
                    if cp in (0x09, 0x0A, 0x0D, 0x20, 0xA0):
                        continue
                    if cp not in both_cps:
                        missing_glyphs[ch] += 1
                        bad_chars.append(f"U+{cp:04X}({ch})")
                if bad_chars:
                    item_errs.append(f"MISSING_GLYPHS: {','.join(sorted(set(bad_chars))[:8])}")

                # 5. Untranslated English check (except language self-names like FRANÇAIS/日本語/РУССКИЙ!)
                if not enum_name.startswith("OPTIONS_AUDIO_SUBTITLE_LANGUAGE_"):
                    visible_en = re.sub(r"\[[a-z0-9_]+\]|\{[a-z0-9_\$]+\}", "", HTML_TAG_RE.sub("", en), flags=re.I).strip()
                    if not has_greek(visible_el) and len(visible_en) >= 4:
                        en_words = re.findall(r"[A-Za-z]+", visible_en.lower())
                        stop_hits = [w for w in en_words if w in EN_STOPWORDS]
                        if (len(stop_hits) >= 1 and len(en_words) >= 2) or (visible_el == visible_en and not ALLOWED_LATIN_RE.match(visible_en) and len(en_words) >= 2):
                            item_errs.append(f"UNTRANSLATED_ENGLISH: {visible_el[:80]!r}")
                    else:
                        # Check for long untranslated English runs inside otherwise Greek strings
                        el_en_words = re.findall(r"[A-Za-z]+", visible_el.lower())
                        stop_in_el = [w for w in el_en_words if w in EN_STOPWORDS]
                        if len(stop_in_el) >= 3:
                            item_errs.append(f"MIXED_ENGLISH_PROSE: {stop_in_el[:6]}")

                # 6. UI overflow warning (short non-Subtitle labels that ballooned > 2.4x)
                if sec != "Subtitles" and 4 <= len(en) <= 24 and len(el) > max(46, int(len(en) * 2.4)):
                    warnings.append({
                        "batch_id": binfo["batch_id"],
                        "key": key,
                        "enum": enum_name,
                        "en": en,
                        "el": el,
                        "ratio": round(len(el) / len(en), 2),
                    })

            if item_errs:
                errors.append({
                    "batch_id": binfo["batch_id"],
                    "key": key,
                    "section": sec,
                    "enum": enum_name,
                    "en": en,
                    "el": el,
                    "reasons": item_errs,
                })
            else:
                total_ok += 1

    report = {
        "total_batches": manifest["num_batches"],
        "missing_batches": missing_batches,
        "total_checked": total_checked,
        "total_ok": total_ok,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "missing_glyphs": {f"U+{ord(k):04X} ({k})": v for k, v in missing_glyphs.most_common(40)},
        "errors": errors,
        "warnings": warnings[:100],
    }
    os.makedirs(r"GreekMod_Build\work", exist_ok=True)
    with open(r"GreekMod_Build\work\qa_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"=== QA VALIDATION SUMMARY ===")
    print(f"Batches missing : {len(missing_batches)} / {manifest['num_batches']}")
    print(f"Strings checked : {total_checked} (OK={total_ok}, Errors={len(errors)}, UI Warnings={len(warnings)})")
    if missing_glyphs:
        print(f"Missing glyphs  : {dict(missing_glyphs.most_common(15))}")
    if errors:
        print("First 10 errors:")
        for e in errors[:10]:
            print(f"  [b{e['batch_id']:04d}] {e['key']} ({e['enum']}): {e['reasons']}")
    sys.exit(0 if (not missing_batches and not errors) else 1)


if __name__ == "__main__":
    main()
