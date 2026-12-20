"""Pure-Python reader for Roblox place/model files (.rbxl/.rbxm binary, .rbxlx/.rbxmx XML).

Binary layout (see the rbx-dom "binary format" spec):
    header  b"<roblox!" + b"\\x89\\xff\\r\\n\\x1a\\n" + u16 version + i32 classes + i32 instances + 8 reserved
    chunks  4-byte name, u32 compressed size, u32 size, 4 reserved, payload (raw, LZ4 block or ZSTD frame)
            META, SSTR, INST, PROP, PRNT, END (others are skipped)

Only the properties listed in WANTED_PROPS are decoded (names, scripts, UI text, colours,
materials, sizes, asset ids); everything else is skipped chunk by chunk, so a property type
the reader does not know never breaks the whole file. The file is opened read-only.
"""

from __future__ import annotations

import re
import struct
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

MAGIC = b"<roblox!"
ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"

# Properties worth decoding for thumbnail/game analysis.
WANTED_PROPS = {
    "Name", "Source", "Text", "ContentText", "PlaceholderText", "Title", "Value",
    "Color3uint8", "Color", "BrickColor", "Material", "size", "Size", "Transparency",
    "MeshId", "MeshID", "TextureID", "TextureId", "Texture", "Image", "SoundId", "AnimationId",
    "MeshContent", "TextureContent", "ImageContent", "AudioContent", "ColorMapContent",
    "Disabled", "Enabled", "RunContext", "Tags", "ProductId", "GamePassId", "Face", "BodyColors",
    "HeadColor3", "TorsoColor3", "LeftArmColor3", "RightArmColor3", "LeftLegColor3", "RightLegColor3",
}
ASSET_RE = re.compile(rb"(?:rbxassetid://|[?&]id=|rbxasset://)(\d{3,})", re.I)


@dataclass
class Instance:
    ref: int
    class_name: str
    props: dict = field(default_factory=dict)
    parent: "Instance | None" = None
    children: list = field(default_factory=list)

    @property
    def name(self) -> str:
        return str(self.props.get("Name", self.class_name))

    def path(self) -> str:
        parts = []
        node = self
        while node is not None:
            parts.append(node.name)
            node = node.parent
        return ".".join(reversed(parts))

    def descendants(self):
        stack = list(self.children)
        while stack:
            node = stack.pop()
            yield node
            stack.extend(node.children)


@dataclass
class Place:
    path: str
    format: str
    roots: list
    instances: dict
    meta: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)

    def all(self):
        return self.instances.values()


class RbxlError(Exception):
    pass


# --------------------------------------------------------------------------- binary helpers

def _lz4_block_decompress(src: bytes, size: int) -> bytes:
    try:
        import lz4.block
        return lz4.block.decompress(src, uncompressed_size=size)
    except ImportError:
        pass
    out = bytearray()  # pure-Python fallback
    i, n = 0, len(src)
    while i < n:
        token = src[i]
        i += 1
        lit = token >> 4
        if lit == 15:
            while True:
                b = src[i]
                i += 1
                lit += b
                if b != 255:
                    break
        out += src[i:i + lit]
        i += lit
        if i >= n:
            break
        offset = src[i] | (src[i + 1] << 8)
        i += 2
        mlen = token & 15
        if mlen == 15:
            while True:
                b = src[i]
                i += 1
                mlen += b
                if b != 255:
                    break
        mlen += 4
        start = len(out) - offset
        for k in range(mlen):
            out.append(out[start + k])
    return bytes(out)


def _decompress(payload: bytes, size: int) -> bytes:
    if payload[:4] == ZSTD_MAGIC:
        try:
            import zstandard
        except ImportError as exc:
            raise RbxlError("arquivo usa ZSTD; instale com: python -m pip install zstandard") from exc
        return zstandard.ZstdDecompressor().decompress(payload, max_output_size=size)
    return _lz4_block_decompress(payload, size)


class _Buf:
    __slots__ = ("d", "p")

    def __init__(self, data: bytes):
        self.d = data
        self.p = 0

    def take(self, n: int) -> bytes:
        if self.p + n > len(self.d):
            raise RbxlError("fim inesperado do bloco")
        b = self.d[self.p:self.p + n]
        self.p += n
        return b

    def u8(self) -> int:
        return self.take(1)[0]

    def u32(self) -> int:
        return struct.unpack("<I", self.take(4))[0]

    def string(self) -> bytes:
        return self.take(self.u32())

    def interleaved(self, count: int, width: int = 4) -> list[int]:
        raw = self.take(count * width)
        out = []
        for i in range(count):
            v = 0
            for b in range(width):
                v = (v << 8) | raw[b * count + i]
            out.append(v)
        return out


def _untransform(v: int) -> int:
    return (v >> 1) ^ -(v & 1)


def _rotated_float(v: int) -> float:
    bits = ((v >> 1) | ((v & 1) << 31)) & 0xFFFFFFFF
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def _refs(buf: _Buf, count: int) -> list[int]:
    vals = [_untransform(v) for v in buf.interleaved(count)]
    acc, out = 0, []
    for v in vals:
        acc += v
        out.append(acc)
    return out


def _decode_values(buf: _Buf, type_id: int, n: int, sstr: list[bytes]) -> list:
    """Decode n values of a PROP chunk. Raises on unknown types (caller skips the chunk)."""
    if type_id == 0x01:  # String / ProtectedString / BinaryString
        out = []
        for _ in range(n):
            raw = buf.string()
            try:
                out.append(raw.decode("utf-8"))
            except UnicodeDecodeError:
                out.append(raw)
        return out
    if type_id == 0x02:
        return [b != 0 for b in buf.take(n)]
    if type_id == 0x03:
        return [_untransform(v) for v in buf.interleaved(n)]
    if type_id == 0x04:
        return [_rotated_float(v) for v in buf.interleaved(n)]
    if type_id == 0x05:
        return list(struct.unpack(f"<{n}d", buf.take(8 * n)))
    if type_id == 0x06:
        scale = [_rotated_float(v) for v in buf.interleaved(n)]
        off = [_untransform(v) for v in buf.interleaved(n)]
        return list(zip(scale, off))
    if type_id == 0x07:
        sx = [_rotated_float(v) for v in buf.interleaved(n)]
        sy = [_rotated_float(v) for v in buf.interleaved(n)]
        ox = [_untransform(v) for v in buf.interleaved(n)]
        oy = [_untransform(v) for v in buf.interleaved(n)]
        return list(zip(sx, ox, sy, oy))
    if type_id == 0x0B:  # BrickColor
        return buf.interleaved(n)
    if type_id == 0x0C:  # Color3 (floats 0..1)
        r = [_rotated_float(v) for v in buf.interleaved(n)]
        g = [_rotated_float(v) for v in buf.interleaved(n)]
        b = [_rotated_float(v) for v in buf.interleaved(n)]
        return [(int(max(0, min(1, x)) * 255 + .5), int(max(0, min(1, y)) * 255 + .5), int(max(0, min(1, z)) * 255 + .5))
                for x, y, z in zip(r, g, b)]
    if type_id == 0x0D:
        x = [_rotated_float(v) for v in buf.interleaved(n)]
        y = [_rotated_float(v) for v in buf.interleaved(n)]
        return list(zip(x, y))
    if type_id == 0x0E:
        x = [_rotated_float(v) for v in buf.interleaved(n)]
        y = [_rotated_float(v) for v in buf.interleaved(n)]
        z = [_rotated_float(v) for v in buf.interleaved(n)]
        return list(zip(x, y, z))
    if type_id == 0x12:  # Enum
        return buf.interleaved(n)
    if type_id == 0x13:  # Ref
        return _refs(buf, n)
    if type_id == 0x1A:  # Color3uint8
        r, g, b = buf.take(n), buf.take(n), buf.take(n)
        return list(zip(r, g, b))
    if type_id == 0x1C:  # SharedString
        return [sstr[i] if i < len(sstr) else b"" for i in buf.interleaved(n)]
    if type_id == 0x22:  # Content (2024+): source types, then the URI strings in order
        kinds = [_untransform(v) for v in buf.interleaved(n)]
        uri_count = buf.u32()
        uris = [buf.string().decode("utf-8", "replace") for _ in range(uri_count)]
        if sum(1 for k in kinds if k == 1) != uri_count:
            raise RbxlError("Content com formato inesperado")
        it = iter(uris)
        return [next(it) if k == 1 else "" for k in kinds]
    raise RbxlError(f"tipo {type_id:#x} não decodificado")


def read_binary(path: str | Path, wanted: set[str] | None = None) -> Place:
    wanted = WANTED_PROPS if wanted is None else wanted
    data = Path(path).read_bytes()
    if not data.startswith(MAGIC) or data[8:14] != b"\x89\xff\r\n\x1a\n":
        raise RbxlError("não é um arquivo .rbxl/.rbxm binário")
    p = 32
    classes: dict[int, tuple[str, list[int]]] = {}
    instances: dict[int, Instance] = {}
    sstr: list[bytes] = []
    meta: dict = {}
    warnings: list[str] = []
    class_assets: dict[str, set] = {}
    links: list[tuple[int, int]] = []
    while p + 16 <= len(data):
        name = data[p:p + 4]
        csize, usize = struct.unpack("<II", data[p + 4:p + 12])
        p += 16
        if csize == 0:
            chunk = data[p:p + usize]
            p += usize
        else:
            chunk = _decompress(data[p:p + csize], usize)
            p += csize
        if name == b"END\0":
            break
        buf = _Buf(chunk)
        try:
            if name == b"META":
                for _ in range(buf.u32()):
                    k = buf.string().decode("utf-8", "replace")
                    meta[k] = buf.string().decode("utf-8", "replace")
            elif name == b"SSTR":
                buf.u32()
                for _ in range(buf.u32()):
                    buf.take(16)
                    sstr.append(buf.string())
            elif name == b"INST":
                cid = buf.u32()
                cname = buf.string().decode("utf-8", "replace")
                buf.u8()
                count = buf.u32()
                refs = _refs(buf, count)
                classes[cid] = (cname, refs)
                for r in refs:
                    instances[r] = Instance(r, cname)
            elif name == b"PROP":
                cid = buf.u32()
                pname = buf.string().decode("utf-8", "replace")
                if pname not in wanted or cid not in classes:
                    continue
                tid = buf.u8()
                refs = classes[cid][1]
                try:
                    values = _decode_values(buf, tid, len(refs), sstr)
                except (RbxlError, struct.error, IndexError):
                    # unknown type: keep the asset ids found in the raw bytes, per class
                    for m in ASSET_RE.finditer(chunk):
                        class_assets.setdefault(classes[cid][0], set()).add((pname, m.group(1).decode()))
                    continue
                for r, v in zip(refs, values):
                    instances[r].props[pname] = v
            elif name == b"PRNT":
                buf.u8()
                count = buf.u32()
                kids = _refs(buf, count)
                parents = _refs(buf, count)
                links.extend(zip(kids, parents))
        except (RbxlError, struct.error, IndexError) as exc:
            warnings.append(f"bloco {name!r} ignorado: {exc}")
    roots = []
    for child, parent in links:
        node = instances.get(child)
        if node is None:
            continue
        par = instances.get(parent)
        if par is not None:
            node.parent = par
            par.children.append(node)
    for inst in instances.values():
        if inst.parent is None:
            roots.append(inst)
    place = Place(str(path), "binary", roots, instances, meta, warnings)
    # asset ids that could only be recovered per class (undecoded property types)
    place.meta["_class_assets"] = {k: sorted(v) for k, v in class_assets.items()}
    return place


# --------------------------------------------------------------------------- XML (.rbxlx)

def _xml_value(el: ET.Element):
    tag = el.tag
    if tag in ("string", "ProtectedString", "BinaryString"):
        return el.text or ""
    if tag in ("Content",):
        url = el.find("url")
        return (url.text or "") if url is not None else (el.text or "")
    if tag == "bool":
        return (el.text or "").strip() == "true"
    if tag in ("int", "token", "int64", "BrickColor"):
        try:
            return int((el.text or "0").strip())
        except ValueError:
            return 0
    if tag in ("float", "double"):
        try:
            return float((el.text or "0").strip())
        except ValueError:
            return 0.0
    if tag == "Color3uint8":
        v = int((el.text or "0").strip())
        return ((v >> 16) & 255, (v >> 8) & 255, v & 255)
    if tag == "Color3":
        def f(n):
            c = el.find(n)
            return float(c.text) if c is not None and c.text else 0.0
        return tuple(int(max(0, min(1, f(n))) * 255 + .5) for n in ("R", "G", "B"))
    if tag == "Vector3":
        def g(n):
            c = el.find(n)
            return float(c.text) if c is not None and c.text else 0.0
        return (g("X"), g("Y"), g("Z"))
    return None


def read_xml(path: str | Path, wanted: set[str] | None = None) -> Place:
    wanted = WANTED_PROPS if wanted is None else wanted
    tree = ET.parse(str(path))
    root = tree.getroot()
    instances: dict[int, Instance] = {}
    counter = [0]

    def walk(el: ET.Element, parent: Instance | None):
        for item in el.findall("Item"):
            counter[0] += 1
            inst = Instance(counter[0], item.get("class", "?"))
            props = item.find("Properties")
            if props is not None:
                for pe in props:
                    pname = pe.get("name")
                    if pname in wanted:
                        v = _xml_value(pe)
                        if v is not None:
                            inst.props[pname] = v
            inst.parent = parent
            if parent is not None:
                parent.children.append(inst)
            instances[inst.ref] = inst
            walk(item, inst)

    walk(root, None)
    roots = [i for i in instances.values() if i.parent is None]
    return Place(str(path), "xml", roots, instances, {}, [])


def read_place(path: str | Path, wanted: set[str] | None = None) -> Place:
    """Read .rbxl/.rbxm (binary) or .rbxlx/.rbxmx (XML), detected by content."""
    with open(path, "rb") as fh:
        head = fh.read(16)
    if head.startswith(MAGIC):
        return read_binary(path, wanted)
    if head.lstrip().startswith(b"<roblox"):
        return read_xml(path, wanted)
    raise RbxlError("formato desconhecido (esperado .rbxl, .rbxm, .rbxlx ou .rbxmx)")
