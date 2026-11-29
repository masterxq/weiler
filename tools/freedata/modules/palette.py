# SPDX-License-Identifier: GPL-2.0-or-later
"""Palette entries: GFX/PALETTE/PAL5.BBM and every palette entry inside other archives (MAP_0_Z.LST 0, RESOURCE.DAT 1).

The colors come from freedata.palette (preliminary in AP3, final in AP7). PAL6/PAL7/PALETTI* are copies (role map).
"""

import os

from freedata import palette
from freedata.manifest import Job

NAME = 'palette'
PLACEHOLDER = False


def plan(ctx):
    keys = [k for k, it in ctx.manifest.required.items() if k[1] is not None and it.get('t') == 'palette']
    return [Job('all', keys, {'keys': [[a, i] for a, i in keys]})]


def run(params, out):
    data = palette.act_bytes()
    for archive, index in params['keys']:
        path = os.path.join(out, archive, '%04d.palette.act' % index)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(data)
