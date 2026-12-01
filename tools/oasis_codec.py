"""
oasis_codec.py — Lossless parser & compiler for Dunia 2 oasisstrings_compressed.bin and oasisstrings.xml.
Preserves 100% of section_crc, enum_crc, parent_crc, string_id, and chunk ordering to guarantee intact lip-sync.
"""
import re
import struct
import xml.sax.saxutils as saxutils
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from dunia_archive import lzo1x_compress, lzo1x_decompress


@dataclass
class OasisChunk:
    key_crc: int
    enum_crcs: List[int]
    items: List[Tuple[int, str]]  # (string_id, text)


@dataclass
class OasisSection:
    section_crc: int
    headers: List[Tuple[int, int, int, int]]  # (string_id, sec_crc, enum_crc, parent_crc)
    chunks: List[OasisChunk] = field(default_factory=list)


@dataclass
class OasisBinary:
    version: int
    magic: int
    sections: List[OasisSection]

    def all_strings(self) -> Dict[int, str]:
        out = {}
        for sec in self.sections:
            for chk in sec.chunks:
                for sid, txt in chk.items:
                    out[sid] = txt
        return out

    def apply_translations(self, trans_by_id: Dict[int, str]) -> int:
        replaced = 0
        for sec in self.sections:
            for chk in sec.chunks:
                new_items = []
                for sid, txt in chk.items:
                    if sid in trans_by_id:
                        new_items.append((sid, trans_by_id[sid]))
                        replaced += 1
                    else:
                        new_items.append((sid, txt))
                chk.items = new_items
        return replaced


def parse_oasis_bin(data: bytes) -> OasisBinary:
    ver, magic, n_sec = struct.unpack_from("<III", data, 0)
    pos = 12
    sections = []
    for _ in range(n_sec):
        sec_crc, n_str = struct.unpack_from("<II", data, pos)
        pos += 8
        headers = []
        for _ in range(n_str):
            headers.append(struct.unpack_from("<IIII", data, pos))
            pos += 16
        n_chunks = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        chunks = []
        for _ in range(n_chunks):
            ckey, csz, usz = struct.unpack_from("<III", data, pos)
            pos += 12
            raw = data[pos:pos + csz]
            pos += csz
            dec = lzo1x_decompress(raw, usz)
            cnt = struct.unpack_from("<I", dec, 0)[0]
            enum_crcs = list(struct.unpack_from(f"<{cnt}I", dec, 4))
            offsets = list(struct.unpack_from(f"<{cnt}I", dec, 4 + cnt * 4))
            pool_base = 4 + cnt * 8
            items = []
            for k in range(cnt):
                off = pool_base + offsets[k]
                sid = struct.unpack_from("<I", dec, off)[0]
                s_off = off + 4
                # Find UTF-16LE null terminator (2 zero bytes on 2-byte boundary)
                end = s_off
                while end + 1 < len(dec):
                    if dec[end] == 0 and dec[end + 1] == 0:
                        break
                    end += 2
                txt = dec[s_off:end].decode("utf-16-le")
                items.append((sid, txt))
            chunks.append(OasisChunk(ckey, enum_crcs, items))
        sections.append(OasisSection(sec_crc, headers, chunks))
    if pos != len(data):
        raise ValueError(f"Trailing bytes in oasisstrings_compressed.bin: pos={pos}, len={len(data)}")
    return OasisBinary(ver, magic, sections)


def build_oasis_bin(oasis: OasisBinary) -> bytes:
    parts = [struct.pack("<III", oasis.version, oasis.magic, len(oasis.sections))]
    for sec in oasis.sections:
        parts.append(struct.pack("<II", sec.section_crc, len(sec.headers)))
        for h in sec.headers:
            parts.append(struct.pack("<IIII", *h))
        parts.append(struct.pack("<I", len(sec.chunks)))
        for chk in sec.chunks:
            cnt = len(chk.items)
            assert cnt == len(chk.enum_crcs)
            pool = bytearray()
            offsets = []
            for sid, txt in chk.items:
                offsets.append(len(pool))
                pool.extend(struct.pack("<I", sid))
                pool.extend(txt.encode("utf-16-le"))
                pool.extend(b"\x00\x00")
            dec = bytearray()
            dec.extend(struct.pack("<I", cnt))
            dec.extend(struct.pack(f"<{cnt}I", *chk.enum_crcs))
            dec.extend(struct.pack(f"<{cnt}I", *offsets))
            dec.extend(pool)
            dec_bytes = bytes(dec)
            comp_bytes = lzo1x_compress(dec_bytes)
            parts.append(struct.pack("<III", chk.key_crc, len(comp_bytes), len(dec_bytes)))
            parts.append(comp_bytes)
    return b"".join(parts)


_XML_SEC_RE = re.compile(r'<section\s+name="([^"]+)"')
_XML_STR_RE = re.compile(r'^(\s*<string\s+enum="([^"]+)"\s+id="(\d+)"\s+value=")([^"]*)("\s*/>.*)$')


def parse_oasis_xml_meta(xml_bytes: bytes) -> Dict[int, Tuple[str, str, str]]:
    """Returns dict: string_id -> (section_name, enum_name, unescaped_english_value)."""
    text = xml_bytes.decode("utf-8", errors="replace")
    cur_sec = ""
    meta = {}
    for line in text.splitlines():
        m = _XML_SEC_RE.search(line)
        if m:
            cur_sec = m.group(1)
            continue
        m2 = _XML_STR_RE.match(line)
        if m2:
            enum_name = m2.group(2)
            sid = int(m2.group(3))
            raw_val = m2.group(4)
            val = saxutils.unescape(raw_val, {"&quot;": '"', "&apos;": "'"})
            meta[sid] = (cur_sec, enum_name, val)
    return meta


def apply_translations_to_xml(xml_bytes: bytes, trans_by_id: Dict[int, str]) -> bytes:
    """Replaces value="..." attributes in oasisstrings.xml by id, preserving exact XML structure and CRLF."""
    text = xml_bytes.decode("utf-8")
    eol = "\r\n" if "\r\n" in text else "\n"
    out_lines = []
    for line in text.splitlines():
        m2 = _XML_STR_RE.match(line)
        if m2:
            sid = int(m2.group(3))
            if sid in trans_by_id:
                esc = saxutils.escape(trans_by_id[sid], {'"': "&quot;"})
                line = f"{m2.group(1)}{esc}{m2.group(5)}"
        out_lines.append(line)
    res = eol.join(out_lines)
    if text.endswith(eol):
        res += eol
    return res.encode("utf-8")
