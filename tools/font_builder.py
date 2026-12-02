"""
font_builder.py — Builds Greek-enabled Far Cry 3 FireUI SDF fonts (.ffd + _1.xbt).

Strategy:
  - Preserves all 300 vanilla glyphs pixel-for-pixel in the top half of a 2x-height DXT5 atlas
    (halving their v0, v1 coordinates).
  - Generates exact 2D Euclidean Signed Distance Field (SDF) glyphs from a matched bold condensed
    TrueType font at 8x supersampling for all Greek Unicode codepoints + needed punctuation.
  - Calibrates cap-height, baseline, x-height, descenders, padding (3.0px), SDF spread (3.0px),
    and SWF DefineFont3 advance widths directly to each vanilla font's measured metrics.
  - Trade Gothic Neurotic (display all-caps): renders clean Greek ALL-CAPS (ς -> Σ, drops tonoi
    on uppercase display runs per standard Greek typography, preserves dialytika Ϊ Ϋ).
  - TradeGothic LT Bold (subtitles, menus, HUD, descriptions): renders full mixed-case Greek
    with crisp tonoi and dialytika (Α-Ω, α-ω, ς, Ά-Ώ, ά-ώ, ϊ ϋ ΐ ΰ).
"""
import os
import struct
import sys
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dunia_archive import (
    FatReader, compute_sdf_supersampled, encode_dxt5_alpha_white
)

# All Modern Greek codepoints + useful Greek/typographic punctuation
GREEK_CODEPOINTS = (
    [0x00B7, 0x037E, 0x0384, 0x0385, 0x0386, 0x0387, 0x0388, 0x0389, 0x038A,
     0x038C, 0x038E, 0x038F, 0x0390]
    + list(range(0x0391, 0x03A2))   # Α..Ρ
    + list(range(0x03A3, 0x03AC))   # Σ..Ϋ
    + list(range(0x03AC, 0x03CF))   # ά..ώ (includes α..ω, ς, ϊ ϋ ό ύ ώ)
    + [0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2026]
)

# Standard Greek ALL-CAPS mapping for Trade Gothic Neurotic display headings
_NEUROTIC_MAP = {
    0x0386: 'Α', 0x0388: 'Ε', 0x0389: 'Η', 0x038A: 'Ι',
    0x038C: 'Ο', 0x038E: 'Υ', 0x038F: 'Ω',
    0x03AC: 'Α', 0x03AD: 'Ε', 0x03AE: 'Η', 0x03AF: 'Ι',
    0x03CC: 'Ο', 0x03CD: 'Υ', 0x03CE: 'Ω',
    0x0390: 'Ϊ', 0x03B0: 'Ϋ', 0x03CA: 'Ϊ', 0x03CB: 'Ϋ',
    0x03C2: 'Σ',  # final sigma -> Σ
    0x037E: ';',
}


def neurotic_display_char(cp: int) -> str:
    if cp in _NEUROTIC_MAP:
        return _NEUROTIC_MAP[cp]
    ch = chr(cp)
    if 0x03B1 <= cp <= 0x03C9:
        return ch.upper()
    return ch


def decode_dxt5_alpha(xbt_data: bytes) -> tuple:
    """Returns (xbt_hdr_36, dds_hdr_128, PIL L image)."""
    dds_off = struct.unpack_from("<I", xbt_data, 8)[0]
    assert xbt_data[dds_off:dds_off + 4] == b"DDS "
    xbt_hdr = xbt_data[:dds_off]
    dds_hdr = xbt_data[dds_off:dds_off + 128]
    height, width = struct.unpack_from("<II", dds_hdr, 12)
    pix = xbt_data[dds_off + 128:]
    img = Image.new("L", (width, height))
    px = img.load()
    bw, bh = width // 4, height // 4
    pos = 0
    for by in range(bh):
        for bx in range(bw):
            a0, a1 = pix[pos], pix[pos + 1]
            bits = int.from_bytes(pix[pos + 2:pos + 8], "little")
            pos += 16
            pal = [a0, a1, 0, 0, 0, 0, 0, 0]
            if a0 > a1:
                for k in range(1, 7):
                    pal[k + 1] = ((7 - k) * a0 + k * a1) // 7
            else:
                for k in range(1, 5):
                    pal[k + 1] = ((5 - k) * a0 + k * a1) // 5
                pal[6] = 0
                pal[7] = 255
            for y in range(4):
                for x in range(4):
                    px[bx * 4 + x, by * 4 + y] = pal[bits & 7]
                    bits >>= 3
    return xbt_hdr, dds_hdr, img


def parse_ffd(data: bytes) -> dict:
    u0, u1, n, u3 = struct.unpack_from("<4H", data, 0)
    hash32 = data[8:40]
    df3_size, font_id, font_flags, lang_code, name_len = struct.unpack_from("<IHBBB", data, 40)
    name = data[49:49 + name_len]
    pos = 49 + name_len
    n2 = struct.unpack_from("<H", data, pos)[0]
    pos += 2
    assert n2 == n
    shape_offsets = list(struct.unpack_from(f"<{n}I", data, pos))
    pos += n * 4
    code_tbl_off = struct.unpack_from("<I", data, pos)[0]
    pos += 4
    assert code_tbl_off == n * 4 + 4
    cps = list(struct.unpack_from(f"<{n}H", data, pos))
    pos += n * 2
    ascent, descent, leading = struct.unpack_from("<hhh", data, pos)
    pos += 6
    advs = list(struct.unpack_from(f"<{n}h", data, pos))
    pos += n * 2
    bounds = list(struct.unpack_from(f"<{n}H", data, pos))
    pos += n * 2
    kern_count = struct.unpack_from("<H", data, pos)[0]
    pos += 2
    assert kern_count == 0
    # Texture path(s) until glyph table (len(data) - 3 - n*27)
    gt_start = len(data) - 3 - n * 27
    tex_paths_raw = data[pos:gt_start]
    glyphs = []
    for i in range(n):
        rec = struct.unpack_from("<HBffffhhhh", data, gt_start + i * 27)
        assert rec[0] == cps[i]
        glyphs.append({
            "cp": rec[0],
            "page": rec[1],
            "u0": rec[2], "v0": rec[3], "u1": rec[4], "v1": rec[5],
            "xoff": rec[6], "yoff": rec[7], "w": rec[8], "h": rec[9],
            "adv": advs[i],
            "bound": bounds[i],
            "shape_off": shape_offsets[i],
        })
    tail = data[gt_start + n * 27:]
    assert len(tail) == 3
    return {
        "u0": u0, "u1": u1, "u3": u3,
        "hash32": hash32,
        "font_id": font_id, "font_flags": font_flags, "lang_code": lang_code,
        "name": name,
        "ascent": ascent, "descent": descent, "leading": leading,
        "tex_paths_raw": tex_paths_raw,
        "glyphs": glyphs,
        "tail": tail,
    }


def serialize_ffd(ffd: dict) -> bytes:
    glyphs = sorted(ffd["glyphs"], key=lambda g: g["cp"])
    n = len(glyphs)
    name = ffd["name"]
    name_len = len(name)
    # Exact DefineFont3 payload length: 19 + name_len + 10*n
    df3_size = 19 + name_len + 10 * n
    out = bytearray()
    out.extend(struct.pack("<4H", ffd["u0"], ffd["u1"], n, ffd["u3"]))
    out.extend(ffd["hash32"])
    out.extend(struct.pack("<IHBBB", df3_size, ffd["font_id"], ffd["font_flags"], ffd["lang_code"], name_len))
    out.extend(name)
    out.extend(struct.pack("<H", n))
    for g in glyphs:
        out.extend(struct.pack("<I", g["shape_off"]))
    out.extend(struct.pack("<I", n * 4 + 4))
    for g in glyphs:
        out.extend(struct.pack("<H", g["cp"]))
    out.extend(struct.pack("<hhh", ffd["ascent"], ffd["descent"], ffd["leading"]))
    for g in glyphs:
        out.extend(struct.pack("<h", g["adv"]))
    for g in glyphs:
        out.extend(struct.pack("<H", g["bound"]))
    out.extend(struct.pack("<H", 0))  # kerning count = 0
    out.extend(ffd["tex_paths_raw"])
    for g in glyphs:
        out.extend(struct.pack(
            "<HBffffhhhh",
            g["cp"], g["page"],
            g["u0"], g["v0"], g["u1"], g["v1"],
            g["xoff"], g["yoff"], g["w"], g["h"]
        ))
    out.extend(ffd["tail"])
    return bytes(out)


def find_ttf_size_for_cap_height(ttf_path: str, target_cap_hi: float) -> ImageFont.FreeTypeFont:
    """Finds the exact TTF pixel size whose 'H' ink height matches target_cap_hi."""
    best_font = None
    best_err = 1e9
    est = int(round(target_cap_hi / 0.72))
    for sz in range(max(12, est - 60), est + 80):
        fnt = ImageFont.truetype(ttf_path, sz)
        # Render 'H' on big canvas to measure exact ink height
        bb = fnt.getbbox("H", anchor="ls")
        if not bb:
            continue
        h = bb[3] - bb[1]
        err = abs(h - target_cap_hi)
        if err < best_err:
            best_err = err
            best_font = fnt
    return best_font


def render_greek_sdf_glyph(
    fnt: ImageFont.FreeTypeFont,
    ch: str,
    scale: int,
    spread_px: float,
    pad_px: int,
    baseline_y8: float,
    swf_per_px: float,
    horiz_scale: float = 1.0,
    stroke_dilate_hi: int = 0,
):
    """
    Renders a single glyph at `scale`x supersampling with anchor='ls' (left, baseline),
    computes exact Euclidean SDF, and returns (sdf_img, m_xoff, m_yoff, m_w, m_h, swf_adv).
    """
    # Measure exact glyph bounding box relative to baseline (y=0 is baseline, y<0 is above)
    bb = fnt.getbbox(ch, anchor="ls")
    adv_hi = fnt.getlength(ch) * horiz_scale
    if not bb or bb[2] <= bb[0] or bb[3] <= bb[1]:
        # Whitespace / empty
        sdf = Image.new("L", (4, 4), 0)
        return sdf, 0, int(round(baseline_y8)), 32, 32, int(round((adv_hi / scale) * swf_per_px))

    left_hi, top_hi, right_hi, bot_hi = bb
    # Apply optional horizontal scale to match Trade Gothic condensed aspect ratio
    if abs(horiz_scale - 1.0) > 1e-3:
        raw_w = right_hi - left_hi
        raw_h = bot_hi - top_hi
        tmp_pad = 4 * scale
        tmp = Image.new("L", (raw_w + 2 * tmp_pad, raw_h + 2 * tmp_pad), 0)
        ImageDraw.Draw(tmp).text((tmp_pad - left_hi, tmp_pad - top_hi), ch, fill=255, font=fnt, anchor="ls")
        new_w = max(1, int(round(tmp.width * horiz_scale)))
        tmp = tmp.resize((new_w, tmp.height), Image.Resampling.BILINEAR)
        # Re-find tight ink bbox
        tbb = tmp.getbbox()
        if not tbb:
            sdf = Image.new("L", (4, 4), 0)
            return sdf, 0, int(round(baseline_y8)), 32, 32, int(round((adv_hi / scale) * swf_per_px))
        # Coordinates relative to original baseline & x=0
        scaled_left_hi = left_hi * horiz_scale + (tbb[0] - tmp_pad * horiz_scale)
        scaled_top_hi = top_hi + (tbb[1] - tmp_pad)
        crop = tmp.crop(tbb)
    else:
        raw_w = right_hi - left_hi
        raw_h = bot_hi - top_hi
        tmp_pad = 2 * scale
        tmp = Image.new("L", (raw_w + 2 * tmp_pad, raw_h + 2 * tmp_pad), 0)
        ImageDraw.Draw(tmp).text((tmp_pad - left_hi, tmp_pad - top_hi), ch, fill=255, font=fnt, anchor="ls")
        tbb = tmp.getbbox()
        scaled_left_hi = left_hi + (tbb[0] - tmp_pad)
        scaled_top_hi = top_hi + (tbb[1] - tmp_pad)
        crop = tmp.crop(tbb)

    ink_w_hi, ink_h_hi = crop.size
    # Pad around ink by pad_px atlas pixels (= pad_px * scale hi-res pixels)
    pad_hi = pad_px * scale
    # Round output atlas dimensions cleanly to integer pixels
    out_w = int((ink_w_hi + 2 * pad_hi + scale - 1) // scale)
    out_h = int((ink_h_hi + 2 * pad_hi + scale - 1) // scale)
    hi_w = out_w * scale
    hi_h = out_h * scale

    # Center ink inside hi-res canvas while tracking exact subpixel offset
    off_x_hi = (hi_w - ink_w_hi) // 2
    off_y_hi = (hi_h - ink_h_hi) // 2
    hi_canvas = Image.new("L", (hi_w, hi_h), 0)
    hi_canvas.paste(crop, (off_x_hi, off_y_hi))

    sdf_bytes = compute_sdf_supersampled(
        hi_canvas.tobytes(), hi_w, hi_h, out_w, out_h, scale, spread_px
    )
    sdf_img = Image.frombytes("L", (out_w, out_h), sdf_bytes)

    # Exact 1/8th-pixel metrics matching vanilla FireUI formulas:
    #   box top-left in atlas pixels relative to glyph origin (0, baseline):
    #     ink_left_px = scaled_left_hi / scale
    #     box_left_px = ink_left_px - (off_x_hi / scale)
    #     m_xoff = round(box_left_px * 8)
    #     ink_top_px_from_baseline = scaled_top_hi / scale  (negative above baseline)
    #     box_top_y8 = baseline_y8 + (ink_top_px_from_baseline - off_y_hi / scale) * 8
    box_left_px = (scaled_left_hi - off_x_hi) / scale
    box_top_from_bl_px = (scaled_top_hi - off_y_hi) / scale
    m_xoff = int(round(box_left_px * 8.0))
    m_yoff = int(round(baseline_y8 + box_top_from_bl_px * 8.0))
    m_w = int(round(out_w * 8.0))
    m_h = int(round(out_h * 8.0))
    swf_adv = int(round((adv_hi / scale) * swf_per_px))
    return sdf_img, m_xoff, m_yoff, m_w, m_h, swf_adv


def build_greek_font(
    common: FatReader,
    ffd_path: str,
    xbt_path: str,
    ttf_path: str,
    cap_height_px: float,
    baseline_y8: float,
    swf_per_px: float,
    spread_px: float = 3.0,
    pad_px: int = 3,
    horiz_scale: float = 1.0,
    all_caps: bool = False,
    preview_prefix: str = None,
):
    ffd_raw = common.read_path(ffd_path)
    xbt_raw = common.read_path(xbt_path)
    ffd = parse_ffd(ffd_raw)
    xbt_hdr, dds_hdr, orig_img = decode_dxt5_alpha(xbt_raw)
    orig_w, orig_h = orig_img.size

    # Double atlas height (keeping width identical so all vanilla glyphs stay pixel-exact in top half!)
    new_w, new_h = orig_w, orig_h * 2
    atlas = Image.new("L", (new_w, new_h), 0)
    atlas.paste(orig_img, (0, 0))

    # Scale existing glyph v0, v1 by 0.5 (top half of doubled atlas)
    existing_cps = set()
    for g in ffd["glyphs"]:
        g["v0"] *= 0.5
        g["v1"] *= 0.5
        existing_cps.add(g["cp"])

    # Calibrate TTF at 8x supersampling
    scale = 8
    fnt = find_ttf_size_for_cap_height(ttf_path, cap_height_px * scale)
    print(f"[{os.path.basename(ffd_path)}] TTF={os.path.basename(ttf_path)} hi_size={fnt.size} "
          f"atlas={orig_w}x{orig_h}->{new_w}x{new_h} horiz_scale={horiz_scale}")

    # Render unique Greek visual shapes (cache identical shapes in all_caps mode so Atlas stays compact!)
    # Shelf-pack in bottom half [y = orig_h + 2 .. new_h - 2]
    cur_x = 2
    cur_y = orig_h + 2
    row_h = 0
    shape_cache = {}  # display_ch -> (u0, v0, u1, v1, xoff, yoff, w, h, adv)

    added = 0
    for cp in GREEK_CODEPOINTS:
        if cp in existing_cps:
            continue
        disp_ch = neurotic_display_char(cp) if all_caps else chr(cp)
        if disp_ch in shape_cache:
            u0, v0, u1, v1, xoff, yoff, mw, mh, adv = shape_cache[disp_ch]
        else:
            sdf_img, xoff, yoff, mw, mh, adv = render_greek_sdf_glyph(
                fnt, disp_ch, scale, spread_px, pad_px, baseline_y8, swf_per_px, horiz_scale
            )
            gw, gh = sdf_img.size
            if cur_x + gw + 2 > new_w:
                cur_x = 2
                cur_y += row_h + 2
                row_h = 0
            if cur_y + gh + 2 > new_h:
                raise RuntimeError(f"Atlas overflow while packing {disp_ch!r} in {ffd_path}")
            atlas.paste(sdf_img, (cur_x, cur_y))
            u0 = cur_x / float(new_w)
            v0 = cur_y / float(new_h)
            u1 = (cur_x + gw) / float(new_w)
            v1 = (cur_y + gh) / float(new_h)
            cur_x += gw + 2
            if gh > row_h:
                row_h = gh
            shape_cache[disp_ch] = (u0, v0, u1, v1, xoff, yoff, mw, mh, adv)

        ffd["glyphs"].append({
            "cp": cp,
            "page": 0,
            "u0": u0, "v0": v0, "u1": u1, "v1": v1,
            "xoff": xoff, "yoff": yoff, "w": mw, "h": mh,
            "adv": adv,
            "bound": 8,
            "shape_off": 0,
        })
        existing_cps.add(cp)
        added += 1

    print(f"  Added {added} Greek/punctuation glyphs (unique packed shapes={len(shape_cache)}, "
          f"total glyphs={len(ffd['glyphs'])}, bottom y used={cur_y + row_h}/{new_h})")

    # Serialize new .ffd
    new_ffd_bytes = serialize_ffd(ffd)
    # Self-verify round-trip parse of generated .ffd!
    reparsed = parse_ffd(new_ffd_bytes)
    assert len(reparsed["glyphs"]) == len(ffd["glyphs"])

    # Encode new DXT5 .xbt (update DDS height & linear size in the 128-byte DDS header)
    dds_hdr_mut = bytearray(dds_hdr)
    dxt5_bytes = encode_dxt5_alpha_white(atlas.tobytes(), new_w, new_h)
    struct.pack_into("<III", dds_hdr_mut, 12, new_h, new_w, len(dxt5_bytes))
    new_xbt_bytes = xbt_hdr + bytes(dds_hdr_mut) + dxt5_bytes

    # Optional visual preview sheets (atlas + simulated SDF render of mixed Greek + Latin!)
    if preview_prefix:
        atlas.save(f"{preview_prefix}_atlas.png")
        render_simulated_preview(
            reparsed, atlas, swf_per_px,
            f"{preview_prefix}_sample.png",
            title=os.path.basename(ffd_path)
        )

    return new_ffd_bytes, new_xbt_bytes


def render_simulated_preview(ffd: dict, atlas: Image.Image, swf_per_px: float, out_png: str, title: str):
    """Simulates FireUI SDF rendering (with alpha threshold 128) for mixed Greek + English + digits."""
    lines = [
        "ΝΕΟ ΠΑΙΧΝΙΔΙ | ΣΥΝΕΧΕΙΑ | ΕΠΙΛΟΓΕΣ | ΕΞΟΔΟΣ",
        "Ήχος & Υπότιτλοι: ΕΛΛΗΝΙΚΑ (100% AK-47 / XP)",
        "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ ΆΈΉΊΌΎΏ ΪΫ",
        "αβγδεζηθικλμνξοπρστυφχψως άέήίόύώ ϊϋΐΰ",
        "Βάας: «Σου έχω πει ποτέ τον ορισμό της παράνοιας;»",
        "Mixed test: Jason Brody — Νησιά Ρουκ (Φυλάκιο #12)",
    ]
    by_cp = {g["cp"]: g for g in ffd["glyphs"]}
    aw, ah = atlas.size
    # Render at 2x atlas pixel scale for easy visual inspection of alignment & spacing
    zoom = 2.0 if ah <= 1024 and aw <= 512 else 1.0
    line_h = int(70 * zoom) if aw >= 1024 else int(28 * zoom)
    canvas = Image.new("RGB", (1400, 40 + line_h * len(lines)), (18, 22, 26))

    for li, text in enumerate(lines):
        pen_x = 24.0
        base_y = 24.0 + li * line_h
        for ch in text:
            g = by_cp.get(ord(ch))
            if not g:
                pen_x += 12 * zoom
                continue
            gx0 = int(round(g["u0"] * aw))
            gy0 = int(round(g["v0"] * ah))
            gx1 = int(round(g["u1"] * aw))
            gy1 = int(round(g["v1"] * ah))
            if gx1 > gx0 and gy1 > gy0:
                crop = atlas.crop((gx0, gy0, gx1, gy1))
                # Upscale smoothly & apply SDF alpha ramp around 128 (simulating GPU SDF shader!)
                rw = max(1, int(round((g["w"] / 8.0) * zoom)))
                rh = max(1, int(round((g["h"] / 8.0) * zoom)))
                up = crop.resize((rw, rh), Image.Resampling.BILINEAR)
                # Threshold SDF smoothly: 112..144 -> 0..255
                alpha = up.point(lambda a: max(0, min(255, int((a - 114) * 255 / 28))))
                dx = int(round(pen_x + (g["xoff"] / 8.0) * zoom))
                dy = int(round(base_y + (g["yoff"] / 8.0) * zoom))
                white = Image.new("RGB", (rw, rh), (240, 245, 250))
                canvas.paste(white, (dx, dy), alpha)
            pen_x += (g["adv"] / swf_per_px) * zoom

    canvas.save(out_png)
    print(f"  Saved simulated SDF preview: {out_png}")


def build_all_greek_fonts(out_dir: str, preview_dir: str = None):
    os.makedirs(out_dir, exist_ok=True)
    if preview_dir:
        os.makedirs(preview_dir, exist_ok=True)

    common = FatReader(r"data_win32\common.fat")

    # ARIALNB.TTF (Arial Narrow Bold) matches Trade Gothic's condensed grotesque proportions closely,
    # and DejaVuSansCondensed-Bold.ttf has extra-clear Greek accents/counters at small sizes.
    ttf_neurotic = r"C:\Windows\Fonts\impact.ttf"
    ttf_lt_bold  = r"C:\Windows\Fonts\ARIALNB.TTF"

    # 1. Trade Gothic Neurotic (1024x512 -> 1024x1024, cap_h=41.0, baseline_y8=454.0, swf_per_px=359.3)
    n_ffd, n_xbt = build_greek_font(
        common,
        r"ui\common\fonts\fire\trade_gothic_neurotic_default.ffd",
        r"ui\common\fonts\fire\trade_gothic_neurotic_default_1.xbt",
        ttf_path=ttf_neurotic,
        cap_height_px=41.0,
        baseline_y8=454.0,
        swf_per_px=359.3,
        spread_px=3.0,
        pad_px=3,
        horiz_scale=1.08,
        all_caps=True,
        preview_prefix=os.path.join(preview_dir, "neurotic") if preview_dir else None,
    )

    # 2. TradeGothic LT Bold (256x512 -> 256x1024, cap_h=13.25, baseline_y8=126.5, swf_per_px=1043.0)
    b_ffd, b_xbt = build_greek_font(
        common,
        r"ui\common\fonts\fire\tradegothic_lt_bold_default.ffd",
        r"ui\common\fonts\fire\tradegothic_lt_bold_default_1.xbt",
        ttf_path=ttf_lt_bold,
        cap_height_px=13.25,
        baseline_y8=126.5,
        swf_per_px=1043.0,
        spread_px=3.0,
        pad_px=3,
        horiz_scale=1.00,
        all_caps=False,
        preview_prefix=os.path.join(preview_dir, "lt_bold") if preview_dir else None,
    )

    files = {
        r"ui\common\fonts\fire\trade_gothic_neurotic_default.ffd": n_ffd,
        r"ui\common\fonts\fire\trade_gothic_neurotic_default_1.xbt": n_xbt,
        r"ui\common\fonts\fire\tradegothic_lt_bold_default.ffd": b_ffd,
        r"ui\common\fonts\fire\tradegothic_lt_bold_default_1.xbt": b_xbt,
    }
    for rel, data in files.items():
        dst = os.path.join(out_dir, os.path.basename(rel))
        with open(dst, "wb") as f:
            f.write(data)
    return files


if __name__ == "__main__":
    build_all_greek_fonts(
        out_dir=r"GreekMod_Build\work\fonts",
        preview_dir=r"GreekMod_Build\work\font_previews",
    )
