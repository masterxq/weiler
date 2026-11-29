# SPDX-License-Identifier: GPL-2.0-or-later
"""Layer folder: input of `weiler-datatool map <folder> <out.WLD>`.

    meta.json     {"title", "author", "width", "height", "gfxset", "players", "hqs": [[x, y], ...], ...}
                  (further keys such as "harbors" or "spec" are informational)
    <layer>.bin   width*height bytes, row by row (y outer), for the layers in LAYERS

Layer contents as in the S2 map format: z altitude, t1/t2 terrain ids of the two triangles of a node (t1 may carry the
harbor bit 0x40), objtype/objinfo objects (trees, granite; headquarters are written by the tool from "hqs"),
res resources, animal animals.
"""

import json
import os

import numpy as np

LAYERS = ('z', 't1', 't2', 'objtype', 'objinfo', 'res', 'animal')


def write(folder, meta, layers):
    os.makedirs(folder, exist_ok=True)
    for name in LAYERS:
        a = np.asarray(layers[name])
        if a.shape != (meta['height'], meta['width']):
            raise ValueError('layer %s has shape %s' % (name, a.shape))
        if a.min() < 0 or a.max() > 255:
            raise ValueError('layer %s out of byte range' % name)
        with open(os.path.join(folder, name + '.bin'), 'wb') as f:
            f.write(a.astype(np.uint8).tobytes())
    with open(os.path.join(folder, 'meta.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write('\n')


def read(folder):
    with open(os.path.join(folder, 'meta.json'), encoding='utf-8') as f:
        meta = json.load(f)
    layers = {}
    for name in LAYERS:
        with open(os.path.join(folder, name + '.bin'), 'rb') as f:
            data = np.frombuffer(f.read(), dtype=np.uint8)
        layers[name] = data.reshape(meta['height'], meta['width']).astype(np.int32)
    return meta, layers
