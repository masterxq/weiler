# SPDX-License-Identifier: GPL-2.0-or-later
"""8 bit BMPs with the palette PAL5 and file names after the RTTR folder convention (data/free/reference/FORMAT.md).

The packer uses the index values as they are; the palette in the file must equal PAL5 at every index that is used, so
every bitmap is written with the full PAL5 here (no quantization, no color lookup).
"""

import os
import struct

import numpy as np

from . import palette


def _palette_block():
    return b''.join(bytes((b, g, r, 0)) for r, g, b in palette.PAL5)


_PALETTE_BLOCK = _palette_block()


def encode_bmp(pixels):
    """BMP file content of a 2D uint8 array (rows top to bottom), 8 bit with PAL5."""
    px = np.ascontiguousarray(pixels, dtype=np.uint8)
    if px.ndim != 2 or px.shape[0] < 1 or px.shape[1] < 1:
        raise ValueError('bitmap must be a non-empty 2D array')
    h, w = px.shape
    stride = (w + 3) & ~3
    rows = np.zeros((h, stride), dtype=np.uint8)
    rows[:, :w] = px[::-1]  # bottom-up
    offset = 14 + 40 + 1024
    header = b'BM' + struct.pack('<IHHI', offset + stride * h, 0, 0, offset)
    info = struct.pack('<IiiHHIIiiII', 40, w, h, 1, 8, 0, stride * h, 2835, 2835, 256, 0)
    return header + info + _PALETTE_BLOCK + rows.tobytes()


def write_file(path, data):
    """Write bytes, creating the folder."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)


def write_bmp(path, pixels):
    write_file(path, encode_bmp(pixels))


#: Entry types of the folder convention ('bitmap' = uncompressed, written without type word)
TYPES = ('rle', 'player', 'shadow', 'bitmap')


def entry_name(index, kind, nx=None, ny=None, name=None):
    """File name of an archive entry, e.g. entry_name(200, 'rle', 12, 40) = '0200.rle.nx12.ny40.bmp'."""
    parts = ['%04d' % index]
    if kind != 'bitmap':
        if kind not in TYPES:
            raise ValueError('unknown bitmap type ' + kind)
        parts.append(kind)
    if name:
        parts.append(name)
    if nx is not None:
        parts.append('nx%d' % nx)
    if ny is not None:
        parts.append('ny%d' % ny)
    return '.'.join(parts) + '.bmp'


def write_entry(archive_dir, index, kind, pixels, nx=None, ny=None, name=None):
    """Write one bitmap entry into an archive folder of the source tree; returns the path."""
    path = os.path.join(archive_dir, entry_name(index, kind, nx, ny, name))
    write_bmp(path, pixels)
    return path


def canvas(w, h):
    """Transparent canvas (index 254) of w x h."""
    return np.full((h, w), palette.TRANSPARENT, dtype=np.uint8)
