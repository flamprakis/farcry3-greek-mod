# Far Cry 3 — Πλήρης Ελληνική Μετάφραση (Complete Greek Subtitles & Menus)

![Platform](https://img.shields.io/badge/Platform-PC%20(Steam%20%2F%20Ubisoft%20Connect)-blue)
![DirectX](https://img.shields.io/badge/DirectX-DX9%20%26%20DX11%20Verified-brightgreen)
![Coverage](https://img.shields.io/badge/Translated-19%2C085%20Strings%20(100%25)-success)
![Mod Type](https://img.shields.io/badge/Install-2--File%20Non--Destructive%20Drop--In-orange)

**Πλήρης, 100% ελληνική μετάφραση για το Far Cry 3 (υπότιτλοι & μενού) με προσαρμοσμένες ελληνικές γραμματοσειρές FireUI SDF και εγκατάσταση 2 αρχείων χωρίς τροποποίηση κανενός αυθεντικού αρχείου του παιχνιδιού.**

**A complete, 100% Modern Greek localization for Far Cry 3 (PC — DirectX 9 & DirectX 11), featuring custom Greek FireUI SDF fonts, full dialogue & cutscene subtitles, fully translated menus/UI/handbook/DLC, intact English voice acting & lip-sync, and a portable 2-file non-destructive drop-in install.**

---

## Γρήγορη Λήψη & Εγκατάσταση / Quick Download & Install

### Λήψη / Download
- **Έτοιμο φορητό πακέτο (.zip) / Ready-to-use portable archive:**
  👉 [**Download `FarCry3_Greek_Mod_Portable.zip` (v1.0.0)**](https://github.com/flamprakis/farcry3-greek-mod/releases/latest/download/FarCry3_Greek_Mod_Portable.zip) *(~3.0 MB)*
- **Ή κατεβάστε απευθείας τα 2 drop-in αρχεία από το repo / Or grab the 2 drop-in files directly:**
  - [`portable/data_win32/patch_english.dat`](portable/data_win32/patch_english.dat) *(3.31 MB)*
  - [`portable/data_win32/patch_english.fat`](portable/data_win32/patch_english.fat) *(212 B)*

### Εγκατάσταση (Ελληνικά)
> **Ασφαλές & αναστρέψιμο:** Δεν τροποποιεί ούτε διαγράφει κανένα αρχικό αρχείο του Far Cry 3.

1. **Τρόπος 1 — Αυτόματος (Προτεινόμενος):**
   - Κατεβάστε και αποσυμπιέστε το `FarCry3_Greek_Mod_Portable.zip` (ή χρησιμοποιήστε τον φάκελο [`portable/`](portable/)).
   - Εκτελέστε το **`Install_Greek_Mod.bat`**. Εντοπίζει αυτόματα τον φάκελο εγκατάστασης του Far Cry 3 (Steam / Ubisoft Connect / Registry) και αντιγράφει τα 2 αρχεία στον φάκελο `data_win32\`.
2. **Τρόπος 2 — Χειροκίνητος (2 αρχεία):**
   - Αντιγράψτε τα `patch_english.dat` και `patch_english.fat` μέσα στον φάκελο:
     ```text
     <Φάκελος Far Cry 3>\data_win32\
     ```
     *(π.χ. `C:\Program Files (x86)\Steam\steamapps\common\Far Cry 3\data_win32\`)*
3. **Ενεργοποίηση Υποτίτλων:**
   - Ξεκινήστε το Far Cry 3 κανονικά (DX9 ή DX11).
   - Πηγαίνετε **Επιλογές → Ήχος → Υπότιτλοι** και επιλέξτε **`ΕΛΛΗΝΙΚΑ`** (ή ορίστε `UseSubtitles="1"` στο `Documents\My Games\Far Cry 3\GamerProfile.xml`).
4. **Απεγκατάσταση:**
   - Τρέξτε το **`Uninstall_Greek_Mod.bat`** ή απλά αφαιρέστε τα `patch_english.dat` και `patch_english.fat` από το `data_win32\`.

### Installation (English)
> **Non-destructive:** Zero original Far Cry 3 archives, DLLs, or audio files are modified or deleted.

1. **Option 1 — Automated:** Extract `FarCry3_Greek_Mod_Portable.zip` and run [`Install_Greek_Mod.bat`](portable/Install_Greek_Mod.bat).
2. **Option 2 — Manual 2-file drop-in:** Copy [`patch_english.dat`](portable/data_win32/patch_english.dat) and [`patch_english.fat`](portable/data_win32/patch_english.fat) into `<Far Cry 3 Install Folder>\data_win32\`.
3. **Enable Subtitles:** Launch the game normally (DX9 or DX11) and select **`ΕΛΛΗΝΙΚΑ`** under **Επιλογές → Ήχος → Υπότιτλοι** (or set `UseSubtitles="1"` in `Documents\My Games\Far Cry 3\GamerProfile.xml`).
4. **Uninstall:** Run [`Uninstall_Greek_Mod.bat`](portable/Uninstall_Greek_Mod.bat) or remove `patch_english.dat` and `patch_english.fat` from `data_win32\`.

---

## Προεπισκόπηση / Visual Previews

*Rendered directly from the unpacked `data_win32\patch_english.dat` using both compiled Greek FireUI SDF `.ffd` + `.xbt` atlases:*

| Greek Menus & Options | Greek Subtitles (Intro, Vaas, Story & DLC) |
|---|---|
| ![Greek Menus Render](docs/previews/verify_menus_greek.png) | ![Greek Subtitles Render](docs/previews/verify_subtitles_greek.png) |

| `trade_gothic_neurotic_default` (Display Caps SDF) | `tradegothic_lt_bold_default` (UI & Subtitles SDF) |
|---|---|
| ![Neurotic SDF Sample](docs/previews/neurotic_sample.png) | ![LT Bold SDF Sample](docs/previews/lt_bold_sample.png) |

---

## Τι Περιλαμβάνει / Features & Coverage

| Category | Count | Details |
|---|---:|---|
| **Main Game Subtitles** | 8,114 | All story dialogue, radio comms, NPC ambient lines, and Bink cutscene videos (`bink_subtitles.xml` links directly to `oasisLineId`) |
| **Main Game Menus & UI** | 10,399 | Main menu, Pause, Options, HUD, Objectives, Tutorials, Skills, Crafting, Survival Guide / Handbook, Wildlife, Map, Poker, Co-op, Multiplayer, Map Editor |
| **DLC (`mp_dlc1`)** | 513 | Complete `downloadcontent\mp_dlc1\languages\english\oasisstrings_compressed.bin` & `.xml` |
| **XML & Editor Extras** | 59 | 12 `oasisstrings.xml` + 47 `oasisstrings_editor.xml` extra strings |
| **Non-text Passthrough** | 44 | Pure numeric/punctuation/engine-token strings preserved verbatim |
| **Total Coverage** | **19,085** | **100% translated** (`OPTIONS_AUDIO_SUBTITLE_LANGUAGE_ENGLISH` → **`ΕΛΛΗΝΙΚΑ`**) |

- **Untouched Audio & Lip-Sync:** Replaces only the `english` text layer while keeping original English voiceovers (`sound_english.dat`) and `speechlength.bin` timings completely intact.
- **Full Monotonic Greek Typography:** Both FireUI SDF fonts (`trade_gothic_neurotic_default` and `tradegothic_lt_bold_default`) were expanded from **300 → 375 glyphs**, preserving all 300 stock Latin glyphs pixel-for-pixel in the upper half of each 2×-height DXT5 atlas and adding 75 calibrated 8×-supersampled Euclidean SDF Greek & punctuation glyphs (`Α–Ω`, `α–ω`, `ς`, `Ά–Ώ`, `ά–ώ`, `ϊ ϋ ΐ ΰ Ϊ Ϋ`, `·`, `—`, `–`, `…`, curly quotes).
- **Consistent Greek Glossary:** Unified character, faction, and location transliteration (*Τζέισον Μπρόντι*, *Βάας*, *Σίτρα*, *Χόιτ*, *Νησιά Ρουκ*, *Ρακγιάτ*) while keeping weapon codes and technical acronyms (`AK-47`, `C4`, `XP`, `MSAA`, `V-Sync`, `DirectX`) standard (see [`translate/glossary.md`](translate/glossary.md)).

---

## Technical Architecture

### Why 2 Files Work Non-Destructively
Analysis of `FC3.dll` (`0x10c57220..0x10c57680`) shows Dunia 2 mounts only `patch.dat`, `patch_%lang%.dat`, and `patch_sound_%lang%.dat` at **Priority 1**, while every stock archive (`common.dat`, `fc3_main.dat`, `multicommon.dat`, `ige.dat`, `mp_dlc1_menus.dat`) mounts at `0x7fffffff`. Dropping `patch_english.dat` + `patch_english.fat` into `data_win32\` cleanly overrides all 9 font and localization files across the entire game with zero modifications to stock archives:

1. `ui\common\fonts\fire\trade_gothic_neurotic_default.ffd` *(375 glyphs)*
2. `ui\common\fonts\fire\trade_gothic_neurotic_default_1.xbt` *(`1024×1024` DXT5 SDF)*
3. `ui\common\fonts\fire\tradegothic_lt_bold_default.ffd` *(375 glyphs)*
4. `ui\common\fonts\fire\tradegothic_lt_bold_default_1.xbt` *(`256×1024` DXT5 SDF)*
5. `languages\english\oasisstrings_compressed.bin` *(18,513 strings)*
6. `languages\english\oasisstrings.xml` *(18,525 strings)*
7. `languages\english\oasisstrings_editor.xml` *(18,572 strings)*
8. `downloadcontent\mp_dlc1\languages\english\oasisstrings_compressed.bin` *(513 strings)*
9. `downloadcontent\mp_dlc1\languages\english\oasisstrings.xml` *(513 strings)*

### Custom Dunia 2 Binary Toolchain
- **Reflected CRC-64/ISO Path Hashing:** Matches `FC3.dll` VA `0x11787e80` (`poly = 0xD800000000000000`, `init = 0`, `xorout = 0`) over lowercase backslash-delimited paths.
- **FAT2 v9 Packer/Unpacker (`tools/dunia_archive.py`):** Exact header/entry packing (`w1 = (usize << 2) | comp`, `w2 = off >> 2`, `w3 = ((off & 3) << 30) | csize`) verified by round-tripping all 427 stock entries in `patch.dat` (208 MB).
- **Zero-Dependency Native C Core (`tools/lzo_sdf_native.c`):** Implements LZO1x-1 compression/decompression, linear-time 2D Euclidean Signed Distance Field generation (Felzenszwalb-Huttenlocher EDT), and optimal dual-mode DXT5/BC3 alpha-SDF block compression.
- **FireUI SDF Font Compiler (`tools/font_builder.py`):** Rebuilds embedded SWF `DefineFont3` blocks, 27-byte `<HBffffhhhh` atlas records (`1/8`-pixel metrics), and 36-byte `TBX\0` DDS `.xbt` headers calibrated to exact vanilla baseline/cap-height/spread (`3.0 px`).
- **Lossless Oasis Codec (`tools/oasis_codec.py`):** Recompiles `oasisstrings_compressed.bin` (`ver=1`, `magic=0x9ba82025`, 284 sections, LZO1x UTF-16LE chunks) preserving every original `section_crc`, `enum_crc`, `parent_crc`, and `string_id`.

---

## Verification & QA Summary

| Check | Status | Details |
|---|---|---|
| **Toolchain Self-Tests** (`tools/run_self_tests.py`) | **PASS (8/8)** | CRC-64, LZO1x across all 427 `patch.dat` entries (208 MB), Oasis binary/XML & DLC round-trips, FAT2 v9 pack/unpack, native SDF & DXT5 tests |
| **Automated QA Gate** (`translate/qa_validate.py`, `qa_deep_audit.py`) | **PASS (19,041 / 19,041)** | **0** missing/empty strings, **0** `%s`/`%d`/`%f` mismatches, **0** `<img/>`/`<font>` mismatches, **0** `$VAR$`/`{VAR}`/`[Token]` mismatches, **0** missing glyphs across both `.ffd` fonts, **0** UI overflow warnings |
| **Live DirectX 11 Run** (`farcry3_d3d11.exe`) | **PASS** | Reached 792 MB working set with 0 crashes; `patch_english.dat` actively locked; live process memory verified `FFD_Neurotic_375=1`, `FFD_LTBold_375=2` (0 vanilla 300-glyph fonts), and live Greek UTF-16LE strings |
| **Live DirectX 9 Run** (`farcry3.exe`) | **PASS** | Reached 872 MB working set with 0 crashes; `patch_english.dat` actively locked; live process memory verified `FFD_Neurotic_375=1`, `FFD_LTBold_375=2` (0 vanilla fonts), and live Greek UTF-16LE strings |

---

## Repository Structure

```text
farcry3-greek-mod/
├── portable/                         # Ready-to-use portable drop-in package
│   ├── data_win32/
│   │   ├── patch_english.dat         # Compiled Greek localization + SDF fonts (3.31 MB)
│   │   └── patch_english.fat         # FAT2 v9 index (212 B)
│   ├── Install_Greek_Mod.bat         # Auto-detecting non-destructive installer
│   ├── Uninstall_Greek_Mod.bat       # Non-destructive uninstaller
│   └── README_EL.txt                 # Quick Greek/English user instructions
├── tools/                            # Dunia 2 binary & FireUI SDF font toolchain
│   ├── lzo_sdf_native.c              # C implementation of LZO1x-1, 2D EDT SDF, and DXT5 encoder
│   ├── dunia_archive.py              # CRC-64/ISO + FAT2 v9 archive reader/builder
│   ├── oasis_codec.py                # oasisstrings_compressed.bin & XML parser/compiler
│   ├── font_builder.py               # FireUI .ffd + .xbt Greek SDF font generator
│   ├── build_full_mod.py             # End-to-end mod compiler & SHA-256 verifier
│   └── run_self_tests.py             # 8-point binary round-trip test suite
├── translate/                        # Translation glossary, extraction & QA validators
│   ├── glossary.md                   # Greek localization style guide & terminology
│   ├── extract_batches.py            # Source batch extractor from stock game archives
│   ├── qa_validate.py                # Strict placeholder, tag, glyph & length QA gate
│   ├── qa_deep_audit.py              # Deep audit of engine [Token] bindings & UI labels
│   └── qa_extra_check.py             # Supplemental formatting & consistency checks
├── verify/                           # Unpacked SDF visual renderer & live engine verifiers
│   ├── render_ui_verify.py           # Renders menus/subtitles directly from patch_english.dat
│   └── live_full_verify.py           # Live DX11 & DX9 handle/memory verification runner
├── work/                             # All 146 QA-verified Greek translation batches (JSON)
│   ├── manifest.json
│   ├── passthrough.json
│   └── batches_out/batch_0000.json .. batch_0145.json
└── docs/previews/                    # Verification renders embedded in this README
```

---

## Building from Source

To rebuild `patch_english.dat` and `patch_english.fat` from the Greek translation JSON batches on a PC with Far Cry 3 installed:

### Prerequisites
- Windows (x64) with Far Cry 3 installed (uses your own stock `data_win32\common.fat` and `mp_dlc1_menus.fat` as base templates, plus Windows system fonts `impact.ttf` and `arialnb.ttf`)
- Python 3.10+ with `Pillow` and `lxml` (`pip install pillow lxml`)
- MinGW-w64 `gcc` (for compiling `lzo_sdf_native.dll`)

### Steps
Place/clone this repository as `<Far Cry 3>\GreekMod_Build\` and run from `<Far Cry 3>\`:

```powershell
# 1. Compile the native LZO1x + SDF + DXT5 DLL
gcc -O3 -shared -o GreekMod_Build\tools\lzo_sdf_native.dll GreekMod_Build\tools\lzo_sdf_native.c -lm

# 2. Run the 8-point binary toolchain self-tests
python GreekMod_Build\tools\run_self_tests.py

# 3. Build data_win32\patch_english.dat + patch_english.fat & mirror to GreekMod_Portable\
python GreekMod_Build\tools\build_full_mod.py

# 4. (Optional) Generate unpacked SDF verification renders
python GreekMod_Build\verify\render_ui_verify.py
```

---

## Checksums (SHA-256)

| File | Size | SHA-256 |
|---|---:|---|
| `patch_english.dat` | 3,311,020 B | `05663F168AEA9431D5672134F4247FD8A615F569B9618C4E8EB2589EC7242D1C` |
| `patch_english.fat` | 212 B | `67A0E738464C224616BC64253190E5A9B578D14A3FA615D7B0EAE8FFB625C804` |
| `FarCry3_Greek_Mod_Portable.zip` | 3,001,761 B | `B9FA89C3FDC8D2A8E4E9773512E3E2A6664717686352636F321E1DAAD7F99FBA` |

---

## Disclaimer

This is an unofficial, non-commercial fan localization project for **Far Cry 3**. It does not redistribute any copyrighted game executables, audio files, or original English scripts—only original Greek translations, newly generated SDF font glyphs, and open-source Dunia 2 tooling. A legitimate copy of Far Cry 3 is required. All trademarks belong to Ubisoft Entertainment.
