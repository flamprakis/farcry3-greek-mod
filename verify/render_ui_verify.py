"""
render_ui_verify.py — Independent end-to-end verification renderer.
Unpacks the FINAL deployed data_win32/patch_english.fat + patch_english.dat directly
and renders high-res SDF-shaded previews of real Main Menu, Options/Subtitles,
HUD/Crafting, and Cutscene/Vaas Dialogue screens straight from the binary archive!
"""
import os
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
from dunia_archive import FatReader
from oasis_codec import parse_oasis_bin
from font_builder import parse_ffd, decode_dxt5_alpha


def draw_sdf_text(canvas, text, ffd, atlas, swf_per_px, x, y, scale_px, color=(240, 244, 248)):
    by_cp = {g["cp"]: g for g in ffd["glyphs"]}
    aw, ah = atlas.size
    pen_x = float(x)
    for ch in text:
        g = by_cp.get(ord(ch))
        if not g:
            raise ValueError(f"MISSING GLYPH in deployed .ffd: U+{ord(ch):04X} ({ch!r}) in {text!r}")
        gx0 = int(round(g["u0"] * aw))
        gy0 = int(round(g["v0"] * ah))
        gx1 = int(round(g["u1"] * aw))
        gy1 = int(round(g["v1"] * ah))
        if gx1 > gx0 and gy1 > gy0:
            crop = atlas.crop((gx0, gy0, gx1, gy1))
            rw = max(1, int(round((g["w"] / 8.0) * scale_px)))
            rh = max(1, int(round((g["h"] / 8.0) * scale_px)))
            up = crop.resize((rw, rh), Image.Resampling.BILINEAR)
            alpha = up.point(lambda a: max(0, min(255, int((a - 114) * 255 / 28))))
            dx = int(round(pen_x + (g["xoff"] / 8.0) * scale_px))
            dy = int(round(y + (g["yoff"] / 8.0) * scale_px))
            # Subtle drop shadow for authentic Far Cry 3 readability
            sh = Image.new("RGB", (rw, rh), (0, 0, 0))
            sh_a = alpha.point(lambda a: int(a * 0.65))
            canvas.paste(sh, (dx + 2, dy + 2), sh_a)
            fg = Image.new("RGB", (rw, rh), color)
            canvas.paste(fg, (dx, dy), alpha)
        pen_x += (g["adv"] / swf_per_px) * scale_px
    return pen_x


def main():
    out_dir = r"GreekMod_Build\work\verify_renders"
    os.makedirs(out_dir, exist_ok=True)

    # Read STRICTLY from the deployed data_win32\patch_english.fat!
    fr = FatReader(r"data_win32\patch_english.fat")
    ob = parse_oasis_bin(fr.read_path(r"languages\english\oasisstrings_compressed.bin"))
    strings = ob.all_strings()
    dlc_ob = parse_oasis_bin(fr.read_path(r"downloadcontent\mp_dlc1\languages\english\oasisstrings_compressed.bin"))
    dlc_strings = dlc_ob.all_strings()

    n_ffd = parse_ffd(fr.read_path(r"ui\common\fonts\fire\trade_gothic_neurotic_default.ffd"))
    _, _, n_atlas = decode_dxt5_alpha(fr.read_path(r"ui\common\fonts\fire\trade_gothic_neurotic_default_1.xbt"))
    b_ffd = parse_ffd(fr.read_path(r"ui\common\fonts\fire\tradegothic_lt_bold_default.ffd"))
    _, _, b_atlas = decode_dxt5_alpha(fr.read_path(r"ui\common\fonts\fire\tradegothic_lt_bold_default_1.xbt"))

    print(f"Unpacked deployed patch_english.dat: main={len(strings)}, dlc={len(dlc_strings)}, "
          f"neurotic_glyphs={len(n_ffd['glyphs'])} ({n_atlas.size}), lt_bold_glyphs={len(b_ffd['glyphs'])} ({b_atlas.size})")

    # 1. Main Menu & Options Verification Render
    img1 = Image.new("RGB", (1280, 720), (20, 26, 30))
    d1 = ImageDraw.Draw(img1)
    d1.rectangle([40, 36, 560, 680], fill=(14, 18, 22), outline=(65, 95, 110), width=2)
    d1.rectangle([600, 36, 1240, 680], fill=(14, 18, 22), outline=(65, 95, 110), width=2)

    # Left panel: Main Menu (Trade Gothic Neurotic headers + TradeGothic LT Bold descriptions)
    draw_sdf_text(img1, strings[155492], n_ffd, n_atlas, 359.3, 70, 50, 0.95, (230, 175, 45))
    menu_items = [
        (92598, 111039),  # Continue
        (92596, 111037),  # New Game
        (92597, 111038),  # Load Game
        (91489, 106258),  # Story
        (93180, 106259),  # Co-op
        (93181, 106260),  # Multiplayer
        (150446, 150447), # Options
        (91490, 106264),  # Extras
    ]
    y = 145
    for idx, (tid, did) in enumerate(menu_items):
        col = (255, 220, 90) if idx == 1 else (235, 240, 245)
        draw_sdf_text(img1, strings[tid], n_ffd, n_atlas, 359.3, 75, y, 0.58, col)
        draw_sdf_text(img1, strings[did][:58], b_ffd, b_atlas, 1043.0, 78, y + 36, 1.05, (170, 185, 195))
        y += 64

    # Right panel: Options -> Audio -> Subtitles + Difficulty
    draw_sdf_text(img1, strings[150446] + " — " + strings[91553], n_ffd, n_atlas, 359.3, 630, 50, 0.85, (230, 175, 45))
    opts = [
        (f"{strings[91553]}:  < {strings[160492]} >", (255, 220, 90)),
        (strings[107191], (175, 190, 200)),
        (f"{strings[91553]} ({strings[160506]} / {strings[160492]})", (220, 230, 235)),
        ("", (220, 230, 235)),
        (f"{strings[150449]}:", (230, 175, 45)),
        (f"· {strings[150451]}  |  {strings[150452]}  |  {strings[150453]}  |  {strings[173143]}", (235, 240, 245)),
        ("", (220, 230, 235)),
        (strings[159971], (255, 255, 255)),
        (strings[160264][:62], (180, 195, 205)),
        (strings[160264][62:128], (180, 195, 205)),
    ]
    y = 145
    for line, col in opts:
        if line:
            draw_sdf_text(img1, line, b_ffd, b_atlas, 1043.0, 630, y, 1.35, col)
        y += 42

    p1 = os.path.join(out_dir, "verify_menus_greek.png")
    img1.save(p1)
    print(f"Saved {p1}")

    # 2. Subtitles Verification Render (Intro Bink Cutscene + Vaas Insanity Monologue + DLC)
    img2 = Image.new("RGB", (1280, 720), (16, 22, 18))
    d2 = ImageDraw.Draw(img2)
    draw_sdf_text(img2, "ΕΛΛΗΝΙΚΟΙ ΥΠΟΤΙΤΛΟΙ — ΔΟΚΙΜΗ ΑΠΟΔΟΣΗΣ", n_ffd, n_atlas, 359.3, 60, 30, 0.85, (230, 175, 45))

    sub_lines = [
        ("INTRO [167883]", strings[167883]),
        ("INTRO [167885]", strings[167885]),
        ("INTRO [167887]", strings[167887]),
        ("VAAS  [84408]",  strings[84408]),
        ("VAAS  [84491]",  strings[84491]),
        ("STORY [104160]", strings[104160]),
        ("DLC   [158977]", dlc_strings[158977]),
        ("DLC   [172772]", dlc_strings[172772]),
    ]
    y = 120
    for tag, txt in sub_lines:
        d2.rectangle([45, y - 6, 1235, y + 60], fill=(10, 12, 14), outline=(45, 60, 55), width=1)
        draw_sdf_text(img2, tag, b_ffd, b_atlas, 1043.0, 60, y + 8, 1.15, (230, 175, 45))
        # Wrap at ~78 chars cleanly
        l1 = txt[:78]
        l2 = txt[78:156]
        draw_sdf_text(img2, l1, b_ffd, b_atlas, 1043.0, 235, y + 4, 1.30, (245, 248, 250))
        if l2:
            draw_sdf_text(img2, l2, b_ffd, b_atlas, 1043.0, 235, y + 32, 1.30, (245, 248, 250))
        y += 72

    p2 = os.path.join(out_dir, "verify_subtitles_greek.png")
    img2.save(p2)
    print(f"Saved {p2}")


if __name__ == "__main__":
    main()
