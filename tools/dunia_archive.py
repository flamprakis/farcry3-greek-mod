"""
dunia_archive.py — Dunia 2 FAT2 v9 archive reader, writer, and FC3 CRC-64 hasher.
Verified byte-for-byte against bin/FC3.dll (VA 0x11787e80 & 0x11f0cc78).
"""
import ctypes
import os
import struct
import zlib

_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
_DLL_PATH = os.path.join(_TOOLS_DIR, "lzo_sdf_native.dll")
_NATIVE = ctypes.CDLL(_DLL_PATH)

_NATIVE.lzo1x_decompress_safe.argtypes = [
    ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int
]
_NATIVE.lzo1x_decompress_safe.restype = ctypes.c_int

_NATIVE.lzo1x_compress.argtypes = [
    ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p
]
_NATIVE.lzo1x_compress.restype = ctypes.c_int

_NATIVE.compute_sdf_supersampled.argtypes = [
    ctypes.c_char_p, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_float,
    ctypes.c_char_p
]
_NATIVE.compute_sdf_supersampled.restype = None

_NATIVE.encode_dxt5_alpha_white.argtypes = [
    ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_char_p
]
_NATIVE.encode_dxt5_alpha_white.restype = None


def lzo1x_decompress(src: bytes, uncompressed_size: int) -> bytes:
    if uncompressed_size == 0:
        return b""
    dst = ctypes.create_string_buffer(uncompressed_size)
    ret = _NATIVE.lzo1x_decompress_safe(src, len(src), dst, uncompressed_size)
    if ret != uncompressed_size:
        raise ValueError(f"LZO1x decompress failed: expected {uncompressed_size}, got {ret}")
    return dst.raw[:ret]


def lzo1x_compress(src: bytes) -> bytes:
    # Worst-case LZO1x output is src_len + src_len/16 + 64 + 3
    cap = len(src) + (len(src) // 16) + 128
    dst = ctypes.create_string_buffer(cap)
    ret = _NATIVE.lzo1x_compress(src, len(src), dst)
    if ret < 0:
        raise RuntimeError(f"LZO1x compress failed: {ret}")
    return dst.raw[:ret]


def compute_sdf_supersampled(hi_bytes: bytes, hi_w: int, hi_h: int,
                             out_w: int, out_h: int, scale: int, spread_px: float) -> bytes:
    out = ctypes.create_string_buffer(out_w * out_h)
    _NATIVE.compute_sdf_supersampled(hi_bytes, hi_w, hi_h, out_w, out_h, scale, spread_px, out)
    return out.raw


def encode_dxt5_alpha_white(alpha_bytes: bytes, width: int, height: int) -> bytes:
    assert width % 4 == 0 and height % 4 == 0
    out = ctypes.create_string_buffer((width // 4) * (height // 4) * 16)
    _NATIVE.encode_dxt5_alpha_white(alpha_bytes, width, height, out)
    return out.raw


# Exact CRC-64/ISO reflected table (poly = 0xD800000000000000) matching FC3.dll VA 0x11f0cc78
def _make_crc64_table():
    poly = 0xD800000000000000
    tbl = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ poly if (c & 1) else (c >> 1)
        tbl.append(c)
    return tuple(tbl)


_CRC64_TABLE = _make_crc64_table()


def fc3_crc64(path: str) -> int:
    """Exact 64-bit path hash used by Far Cry 3 FAT2 v9 archives."""
    norm = path.replace("/", "\\").lower().encode("ascii")
    c = 0
    tbl = _CRC64_TABLE
    for b in norm:
        c = tbl[(c ^ b) & 0xFF] ^ (c >> 8)
    return c


class FatReader:
    def __init__(self, fat_path: str):
        self.fat_path = fat_path
        self.dat_path = fat_path[:-4] + ".dat"
        with open(fat_path, "rb") as f:
            fb = f.read()
        magic, ver, flags, unk1, unk2, count = struct.unpack_from("<4sIIIII", fb, 0)
        if magic != b"2TAF" or ver != 9:
            raise ValueError(f"Unsupported FAT header in {fat_path}: magic={magic!r}, ver={ver}")
        self.flags = flags
        self.entries = {}
        for i in range(count):
            hi, lo, w1, w2, w3 = struct.unpack_from("<IIIII", fb, 24 + i * 20)
            h = (hi << 32) | lo
            comp = w1 & 3
            usize = w1 >> 2
            offset = (w2 << 2) | (w3 >> 30)
            csize = w3 & 0x3FFFFFFF
            self.entries[h] = (comp, usize, offset, csize)

    def has_path(self, path: str) -> bool:
        return fc3_crc64(path) in self.entries

    def read_hash(self, h: int) -> bytes:
        comp, usize, offset, csize = self.entries[h]
        with open(self.dat_path, "rb") as df:
            df.seek(offset)
            raw = df.read(csize)
        if comp == 0:
            return raw
        if comp == 1:
            return lzo1x_decompress(raw, usize)
        if comp == 2:
            return zlib.decompress(raw)
        raise ValueError(f"Unsupported compression scheme {comp}")

    def read_path(self, path: str) -> bytes:
        h = fc3_crc64(path)
        if h not in self.entries:
            raise KeyError(f"{path!r} (hash {h:016x}) not found in {self.fat_path}")
        return self.read_hash(h)


class FatBuilder:
    """Packs files into a Dunia 2 FAT2 v9 .fat/.dat pair (sorted ascending by 64-bit CRC64)."""
    def __init__(self):
        self.files = {}  # hash -> (path_or_none, raw_bytes, compress_bool)

    def add_file(self, path: str, data: bytes, compress: bool = True):
        h = fc3_crc64(path)
        self.files[h] = (path, data, compress)

    def add_raw_hash(self, h: int, data: bytes, compress: bool = True):
        self.files[h] = (None, data, compress)

    def write(self, fat_path: str):
        dat_path = fat_path[:-4] + ".dat"
        os.makedirs(os.path.dirname(os.path.abspath(fat_path)), exist_ok=True)
        sorted_hashes = sorted(self.files.keys())

        fat_entries = []
        offset = 0
        with open(dat_path, "wb") as df:
            for h in sorted_hashes:
                path, data, want_comp = self.files[h]
                usize = len(data)
                comp = 0
                payload = data
                if want_comp and usize >= 64:
                    c_data = lzo1x_compress(data)
                    if len(c_data) < usize:
                        comp = 1
                        payload = c_data
                if comp == 0:
                    w1 = 0  # Vanilla FAT2 stores w1=0 for uncompressed entries
                else:
                    w1 = (usize << 2) | comp
                csize = len(payload)
                w2 = offset >> 2
                w3 = ((offset & 3) << 30) | csize
                df.write(payload)
                offset += csize
                fat_entries.append((h >> 32, h & 0xFFFFFFFF, w1, w2, w3))

        with open(fat_path, "wb") as ff:
            ff.write(struct.pack("<4sIIIII", b"2TAF", 9, 0x301, 0, 0, len(fat_entries)))
            for hi, lo, w1, w2, w3 in fat_entries:
                ff.write(struct.pack("<IIIII", hi, lo, w1, w2, w3))
            ff.write(struct.pack("<II", 0, 0))
