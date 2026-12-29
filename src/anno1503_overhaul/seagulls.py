"""Bug Fixes 1.3, applied once to the verified History Edition copy at its menu."""
from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W
from pathlib import Path


# AnnoWelt.dll AMD64 RVAs. Check surrounding instructions too. Only the
# changed bytes are written. No new code ranges or changes to game files.
# Each tuple is (context RVA, prefix, original, replacement, suffix).
_SITES = (
    # tOccurrenceJoke creates 30–49 birds on one roof or ship. Take its normal
    # missing-figure exit before allocation, leaving saved controllers intact.
    (0xB20B8, 'ba80060000 488bc8 4c8b00 41ff90e0000000 488bf8 4885c0',
     '0f84', '90e9', '03010000'),
    # Keep the original random draw. Send all rolls to the species filter
    # below, including zero, which previously went directly to the roof.
    (0x297BC, '442bc1', '0f85', '90e9', '2c020000 f30f2c5e2c'),
    # Nonzero rolls take the ordinary flight path at 0x298B1. The old
    # ship search (roll 5) was already exclusive to figure 0x201.
    (0x299F1, '4183f8', '05', '00', '0f85b6feffff'),
    # On roll zero, Möve (0x201) flies on. All other birds still look for
    # a roof at 0x297C5. Neither path enters the old ship search.
    (0x299FB, '488b4e50 488b01 ff9088000000 483d01020000',
     '0f859dfeffff f30f2c4e2c', '0f849dfeffff e9acfdffff', 'f30f2c5634'),
)


def _apply(read, write, confirm_menu):
    edits = []
    for rva, prefix, original, replacement, suffix in _SITES:
        prefix, before, after, suffix = map(bytes.fromhex, (prefix, original, replacement, suffix))
        expected = prefix + before + suffix
        if len(before) != len(after) or read(rva, len(expected)) != expected:
            raise RuntimeError('Unexpected AnnoWelt seagull instructions. No changes were made.')
        edits.append((rva + len(prefix), before, after))

    confirm_menu()
    touched = []
    try:
        for rva, before, after in edits:
            touched.append((rva, before))
            write(rva, after)
            if read(rva, len(after)) != after:
                raise RuntimeError('The AnnoWelt seagull edit could not be verified.')
        confirm_menu()
    except BaseException:
        # A failed write can be partial. Restore every attempted site and
        # leave the caller's single-use handoff failed even after rollback.
        failed = False
        for rva, before in reversed(touched):
            try:
                if read(rva, len(before)) != before:
                    write(rva, before)
                    failed |= read(rva, len(before)) != before
            except Exception:
                failed = True
        if failed:
            raise RuntimeError('Uncertain seagull fix state. Close Anno without starting a game.')
        raise


def apply_at_menu(child, copy, probe, identity, confirm_menu):
    """Use only the original Popen handle of this launch's independent copy."""
    api = probe.a
    handle = int(child._handle)
    if child.pid != identity[0] or child.poll() is not None or api.creation_time(handle) != identity[1]:
        raise RuntimeError('The managed game process changed before applying Bug Fixes.')
    modules = api.modules(child.pid)
    api.verify_modules(modules, probe.inputs, api.same, api.sha)
    welt = modules['annowelt.dll']
    if (not api.same(welt['path'], Path(copy) / 'AnnoWelt.dll')
            or api.sha(welt['path']) != probe.inputs['native_sha256']['AnnoWelt.dll']):
        raise RuntimeError('Unexpected AnnoWelt module for Bug Fixes.')
    base = welt['base']
    size = C.c_size_t
    kernel = C.WinDLL('kernel32', use_last_error=True)
    put = kernel.WriteProcessMemory
    put.argtypes = [W.HANDLE, C.c_void_p, C.c_void_p, size, C.POINTER(size)]
    put.restype = W.BOOL
    flush = kernel.FlushInstructionCache
    flush.argtypes = [W.HANDLE, C.c_void_p, size]
    flush.restype = W.BOOL

    def read(rva, count):
        if rva + count > welt['size']:
            raise RuntimeError('Unexpected AnnoWelt image size.')
        buf, done = C.create_string_buffer(count), size()
        api.check(api.read(handle, base + rva, buf, count, C.byref(done)) and done.value == count,
                  'Read AnnoWelt seagull instructions')
        return buf.raw

    def write(rva, data):
        buf, done = C.create_string_buffer(data), size()
        api.check(put(handle, base + rva, buf, len(data), C.byref(done)) and done.value == len(data),
                  'Apply AnnoWelt seagull fix')
        api.check(flush(handle, base + rva, len(data)), 'Flush AnnoWelt seagull instructions')

    _apply(read, write, confirm_menu)
