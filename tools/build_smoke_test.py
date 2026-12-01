"""
build_smoke_test.py — Builds a minimal Phase 1 smoke-test patch_english.dat/.fat
with both Greek FireUI SDF fonts and ~45 Greek title/menu/options/intro-cutscene strings.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dunia_archive import FatReader, FatBuilder
from oasis_codec import parse_oasis_bin, build_oasis_bin, apply_translations_to_xml
from font_builder import build_all_greek_fonts

SMOKE_TRANSLATIONS = {
    # Press any key / Autosave warning
    159970: "ΠΑΤΗΣΤΕ START",
    159971: "Πατήστε οποιοδήποτε πλήκτρο.",
    160264: "Το παιχνίδι αποθηκεύει αυτόματα δεδομένα σε συγκεκριμένα σημεία. Μην απενεργοποιείτε τον υπολογιστή όσο εμφανίζεται αυτό το εικονίδιο.",
    # Main menu top level
    155492: "Κύριο Μενού",
    91489: "Ιστορία",
    106258: "Παίξτε την κύρια εκστρατεία ενός παίκτη",
    93180: "Συνεργατικό",
    106259: "Παίξτε συνεργατικά διαδικτυακά",
    93181: "Πολλοί Παίκτες",
    106260: "Παίξτε ανταγωνιστικούς αγώνες διαδικτυακά",
    93183: "Συνεργατικό Εκτός Σύνδεσης",
    106262: "Παίξτε συνεργατικά εκτός σύνδεσης",
    91490: "Επιπλέον",
    106264: "Πρόσβαση στο Εγχειρίδιο Χρήστη, τις Επιλογές και τους Συντελεστές",
    91491: "Κατάστημα",
    106265: "Επεκτάσεις και αποκλειστικό περιεχόμενο",
    93184: "Uplay",
    106266: "Πρόσβαση στο Uplay",
    150446: "Επιλογές",
    150447: "Αλλαγή ρυθμίσεων ήχου, εικόνας και παιχνιδιού",
    # Story submenu
    92596: "Νέο Παιχνίδι",
    111037: "Ξεκινάει ένα νέο παιχνίδι",
    92597: "Φόρτωση Παιχνιδιού",
    111038: "Επιλέξτε ένα αποθηκευμένο παιχνίδι για φόρτωση",
    92598: "Συνέχεια",
    111039: "Συνέχεια από το τελευταίο αποθηκευμένο παιχνίδι",
    150449: "Επίπεδο δυσκολίας",
    150450: "Επιλέξτε δυσκολία",
    150451: "Εξερευνητής",
    150452: "Επιζών",
    150453: "Πολεμιστής",
    173143: "Κυρίαρχος",
    154302: "Επιλέξτε θέση αποθήκευσης:",
    167417: "ΚΕΝΗ ΘΕΣΗ",
    # Options - Audio / Subtitles
    91553: "Υπότιτλοι",
    107191: "Λίστα διαθέσιμων γλωσσών υποτίτλων",
    160492: "ΕΛΛΗΝΙΚΑ",
    160506: "ΑΝΕΝΕΡΓΟ",
    # Intro Vacation Reel Bink Cutscene Subtitles (first 10 lines!)
    167883: "Ε, στην υγειά του αδερφού μου του Ράιλι που πήρε το δίπλωμα πιλότου! Πού στο διάολο είναι αυτός ο παλιάνθρωπος;",
    167885: "Στην υγειά της μαύρης κάρτας του πατέρα μου και της δικής μου! Ουού!",
    167887: "Θεέ μου, έχω να πιω σαμπούκα από τα είκοσί μου!",
    167892: "Χαχαχα, ναι!",
    167893: "Είμαι ο βασιλιάς του κόσμου.",
    167894: "Πάμε!",
    167895: "Ότι λιποθύμησε ο άτιμος.",
    167897: "Έι Τζέισον, μπες, μπες!",
    167898: "Είσαι τρελός, Τζέι!",
    167899: "Έμαθα από τους καλύτερους.",
}


def main():
    print("=== Building Greek SDF fonts ===")
    font_files = build_all_greek_fonts(
        out_dir=r"GreekMod_Build\work\fonts",
        preview_dir=r"GreekMod_Build\work\font_previews",
    )

    print("=== Compiling smoke-test oasisstrings ===")
    common = FatReader(r"data_win32\common.fat")
    ob_raw = common.read_path(r"languages\english\oasisstrings_compressed.bin")
    ox_raw = common.read_path(r"languages\english\oasisstrings.xml")

    ob = parse_oasis_bin(ob_raw)
    rep = ob.apply_translations(SMOKE_TRANSLATIONS)
    print(f"  Applied {rep} translations to oasisstrings_compressed.bin")
    new_ob = build_oasis_bin(ob)
    new_ox = apply_translations_to_xml(ox_raw, SMOKE_TRANSLATIONS)

    print("=== Packing data_win32\\patch_english.dat/.fat ===")
    fb = FatBuilder()
    for rel_path, data in font_files.items():
        fb.add_file(rel_path, data, compress=True)
    fb.add_file(r"languages\english\oasisstrings_compressed.bin", new_ob, compress=True)
    fb.add_file(r"languages\english\oasisstrings.xml", new_ox, compress=True)

    out_fat = r"data_win32\patch_english.fat"
    fb.write(out_fat)

    # Round-trip verify packed archive!
    fr = FatReader(out_fat)
    assert fr.read_path(r"languages\english\oasisstrings_compressed.bin") == new_ob
    assert fr.read_path(r"ui\common\fonts\fire\tradegothic_lt_bold_default.ffd") == font_files[r"ui\common\fonts\fire\tradegothic_lt_bold_default.ffd"]
    dat_sz = os.path.getsize(out_fat[:-4] + ".dat")
    fat_sz = os.path.getsize(out_fat)
    print(f"SUCCESS: Wrote {out_fat} ({fat_sz} B) + patch_english.dat ({dat_sz:,} B) with {len(fr.entries)} entries!")


if __name__ == "__main__":
    main()
