"""Link the Navy module into three exact, independent HE AMD64 game images."""
from __future__ import annotations

import hashlib
import struct

from . import navy_combat, navy_gauge, navy_holds, navy_merchant, navy_preview, navy_quarters
from .food_supply import relocation_entries
from .world_native import checksum
from .world_runtime_build import PE, STOCK_SHA256

LIBRARY = 'NavyOverhaul.dll'
VIEW = {
    0xC8: (0x5F430, 'navy_panel_input'), 0xE0: (0x5F370, 'navy_panel_set'),
    0xF0: (0x5F5A0, 'navy_panel_layout'), 0x128: (0x5F7C0, 'navy_panel_create'),
    0x148: (0x5EBF0, 'navy_panel_update'),
}
SAVE = {
    0x7E62: ('ff9060020000', 'navy_read_private'),
    0x849E: ('ff9068020000', 'navy_write_private'),
    0xC3480: ('e8dbabf5ff', 'navy_ship_create'),
    0x1E27F: ('e8acb3ffff', 'navy_ship_destroy'),
}
WORLD_METHODS = {
    0xEE0F0: (0x1C5D0, 'navy_update'),
    0xFF858: (0xDDD80, 'navy_trade'),
}
IMPORTS = {
    'View.dll': (tuple(name for _, name in VIEW.values()) + navy_holds.VIEW_EXPORTS
                 + navy_quarters.VIEW_EXPORTS + navy_gauge.VIEW_EXPORTS + navy_preview.VIEW_EXPORTS),
    'AnnoScene.dll': navy_holds.SCENE_EXPORTS + navy_quarters.SCENE_EXPORTS,
    'AnnoWelt.dll': (tuple(name for _, name in SAVE.values()) + navy_combat.EXPORTS
                     + navy_merchant.EXPORTS + navy_holds.WORLD_EXPORTS + navy_quarters.WORLD_EXPORTS
                     + ('navy_update', 'navy_discover', 'navy_material')),
}


def _align(n, size):
    return (n + size - 1) & -size


def _link(pe, names):
    # Retain original descriptors and IAT addresses. The loader binds the new
    # table separately. No relocated address is embedded in the leaf jumps.
    start, size = pe.directory(1)
    old = pe.read(start, size)
    if size % 20 or old[-20:] != bytes(20) or pe.directory(11) != (0, 0):
        raise ValueError('Unexpected import descriptor layout.')
    data_rva = pe.image_size
    data = bytearray(old + bytes(20))
    size = len(data)

    def put(blob, align=1):
        data.extend(bytes(-len(data) % align))
        rva = data_rva + len(data)
        data.extend(blob)
        return rva

    library = put(LIBRARY.encode('ascii') + b'\0')
    table = b''.join(struct.pack('<Q', put(b'\0\0' + symbol.encode('ascii') + b'\0', 2))
                     for symbol in names) + bytes(8)
    lookup = put(table, 8)
    iat = put(table, 8)
    struct.pack_into('<IIIII', data, size - 40, lookup, 0, 0, library, iat)
    code_rva = data_rva + _align(len(data), 4096)
    stubs, code = {}, bytearray()
    for i, name in enumerate(names):
        stubs[name] = code_rva + len(code)
        code.extend(navy_combat.THUNK_SETUP.get(name, b''))
        jump = code_rva + len(code)
        code.extend(b'\xff\x25' + struct.pack('<i', iat+i*8-jump-6))
        code.extend(b'\xcc' * (-len(code) % 8))
    sections = ((b'.navdata', data_rva, data, 0xC0000040),
                (b'.navcode', code_rva, code, 0x60000020))
    return sections, (data_rva, size), stubs


def transform(name: str, original: bytes) -> bytes:
    """Return a derivative for a new Navy-only copy. No game files are opened."""
    if name not in IMPORTS or hashlib.sha256(original).hexdigest() != STOCK_SHA256[name]:
        raise ValueError(f'Navy requires the reviewed stock History Edition {name}.')
    return _transform_reviewed(name, original)


def _expand_headers(pe):
    """Make room for two distinct RW and RX sections without moving any RVA.

    The Food + Culture View and Food + multiplayer World images have only
    one section slot left. Move their raw data one file-alignment unit.
    The debug table's file offsets must move with it, unlike its RVAs.
    """
    start = pe.optional + 240 + 40 * len(pe.sections)
    if start + 80 <= pe.header_size:
        return pe
    if (pe.header_size != 1024 or start != 984 or pe.directory(4) != (0, 0)
            or pe.unpack('<II', pe.pe+12) != (0, 0)
            or min(s['rva'] for s in pe.sections) < pe.header_size + 512):
        raise ValueError('Unexpected combined Navy header layout.')
    image = bytearray(pe.data)
    for i, section in enumerate(pe.sections):
        at = pe.optional + 240 + 40 * i
        if section['raw'] < pe.header_size or pe.bytes(at+24, 12) != bytes(12):
            raise ValueError('Unexpected combined Navy section layout.')
        struct.pack_into('<I', image, at+20, section['raw'] + 512)
    debug, size = pe.directory(6)
    if size != 3 * 28:
        raise ValueError('Unexpected combined Navy debug table.')
    for i in range(0, size, 28):
        offset = pe.offset(debug+i, 28)
        length, rva, raw = pe.unpack('<III', offset+16)
        if raw != pe.offset(rva, length):
            raise ValueError('Unexpected combined Navy debug payload.')
        struct.pack_into('<I', image, offset+24, raw + 512)
    struct.pack_into('<I', image, pe.optional+60, pe.header_size + 512)
    image[pe.header_size:pe.header_size] = bytes(512)
    expanded = PE(bytes(image))
    if expanded.sections != [dict(s, raw=s['raw']+512) for s in pe.sections]:
        raise ValueError('Navy header expansion changed the mapped image.')
    return expanded


def _transform_reviewed(name: str, original: bytes) -> bytes:
    """Link an image after the stock or composed recipe verified its exact pin."""
    pe = PE(original)
    if pe.unpack('<II', pe.optional+32) != (4096, 512):
        raise ValueError('Unexpected HE section alignment.')
    pe = _expand_headers(pe)
    original = pe.data
    sections, imports, stubs = _link(pe, IMPORTS[name])
    # A stock Authenticode overlay cannot certify a derived DLL. The original
    # file remains byte-identical in the source installation and in the backup.
    end = max(s['raw'] + s['raw_size'] for s in pe.sections)
    if end != len(original) and pe.directory(4) != (end, len(original)-end):
        raise ValueError('Unknown native image overlay.')
    result = bytearray(original[:end])
    relocs = relocation_entries(pe)
    spans = set()

    def edit(rva, before, after):
        size = len(before)
        area = set(range(rva, rva+size))
        if not size or size != len(after) or area & spans or pe.read(rva, size) != before:
            raise ValueError(f'Unexpected or overlapping {name} edit at {rva:#x}.')
        if name == 'AnnoWelt.dll' and rva not in WORLD_METHODS and (not pe.executable(rva, size) or
                                       any(x in relocs for x in range(rva-7, rva+size))):
            raise ValueError('Invalid native Navy instruction span.')
        spans.update(area)
        off = pe.offset(rva, size)
        result[off:off+size] = after

    base, = pe.unpack('<Q', pe.optional+24)
    if name == 'AnnoWelt.dll':
        for rva, (raw, symbol) in SAVE.items():
            before = bytes.fromhex(raw)
            after = b'\xe8' + struct.pack('<i', stubs[symbol]-rva-5)
            edit(rva, before, after.ljust(len(before), b'\x90'))
        navy_combat.apply(pe, edit, stubs.__getitem__)
        navy_merchant.apply(pe, edit, stubs.__getitem__)
        for slot, (target, symbol) in WORLD_METHODS.items():
            if slot not in relocs or not pe.executable(target, 1):
                raise ValueError('Missing Navy world relocation or method.')
            edit(slot, struct.pack('<Q', base+target), struct.pack('<Q', base+stubs[symbol]))
        # Ship discovery. Keep the two stack arguments and pass the hull in
        # RCX in place of its world so the radius is local to this observer.
        if ((0x1B723, 0x1B76D, 0x10F7C4) not in pe.function_table() or
                pe.read(0x1B74A,21).hex() != '89442428f3440f2cc6c744242005000000f30f2cd7'):
            raise ValueError('Navy discovery dispatch changed.')
        edit(0x1B743, bytes.fromhex('488b4f2041b10e'), bytes.fromhex('4889f99041b10e'))
        edit(0x1B75F, bytes.fromhex('ff93a0010000'),
             b'\xe8' + struct.pack('<i', stubs['navy_discover']-0x1B764) + b'\x90')
        # Ship warehouse eligibility and consumption. R8D holds the good.
        # Pass the hull in RDX. The separate gold calls stay untouched.
        for rva, old, setup, span in (
                (0x1A556, '33d2498bcfff90a0010000', '4c89e24c89f9', (0x1A4D0, 0x1A9AF, 0x10F6CC)),
                (0x1AA57, '33d2498bccff90a0010000', '4c89ea4c89e1', (0x1A9B0, 0x1AC68, 0x10DDB0))):
            if span not in pe.function_table():
                raise ValueError('Navy founding material dispatch changed.')
            edit(rva, bytes.fromhex(old), bytes.fromhex(setup) + b'\xe8'
                 + struct.pack('<i', stubs['navy_material']-rva-11))
    elif name == 'View.dll':
        navy_gauge.apply(pe, edit, stubs.__getitem__)
        for offset, (target, symbol) in VIEW.items():
            slot = 0xAD7E8 + offset
            if slot not in relocs or not pe.executable(target, 1):
                raise ValueError('Missing ship panel relocation or method.')
            edit(slot, struct.pack('<Q', base+target), struct.pack('<Q', base+stubs[symbol]))

    navy_holds.apply(name, pe, edit, stubs.__getitem__)
    navy_quarters.apply(name, pe, edit, stubs.__getitem__)
    navy_preview.apply(name, pe, edit, stubs.__getitem__)
    count = len(pe.sections)
    directory = pe.optional+112
    struct.pack_into('<II', result, directory+8, *imports)
    struct.pack_into('<II', result, directory+32, 0, 0)
    for label, rva, body, flags in sections:
        at = pe.optional + 240 + 40*count
        if at+40 > pe.header_size or any(result[at:at+40]) or len(result)%512:
            raise ValueError('Missing empty HE section header or alignment.')
        raw_size = _align(len(body), 512)
        struct.pack_into('<8sIIII12xI', result, at, label, len(body), rva, raw_size, len(result), flags)
        result.extend(body.ljust(raw_size, b'\0'))
        count += 1
        total_at = pe.optional + (4 if flags & 0x20 else 8)
        struct.pack_into('<I', result, total_at, pe.unpack('<I',total_at)[0]+raw_size)
        struct.pack_into('<I', result, pe.optional+56, rva+_align(len(body),4096))
    struct.pack_into('<H', result, pe.pe+6, count)
    struct.pack_into('<I', result, pe.optional+64, checksum(bytes(result)))
    changed = PE(bytes(result))
    if (changed.sections[:-2] != pe.sections or changed.function_table() != pe.function_table()
            or relocation_entries(changed) != relocs or changed.directory(1) != imports
            or any(changed.directory(i) != pe.directory(i) for i in range(16) if i not in (1,4))):
        raise ValueError('Native Navy import validation failed.')
    return changed.data
