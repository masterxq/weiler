#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate the maps of the free game world from their descriptions (data/free/maps/*.json).

    mapgen.py --out build/freedata/maps/layers [--preview dir] data/free/maps/*.json

Writes one layer folder per map (<out>/<map id>/, input of `weiler-datatool map`) and <out>/maps.txt with one line
"<map id> <target path>" per map (target relative to the folder of the free world, e.g. S2/DATA/MAPS4/X.WLD or
campaigns/spandorf/SP01.WLD). Prints a resource report per map; --preview also writes <dir>/<map id>.png and
<dir>/<map id>.txt. Deterministic: the same description gives the same layers.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from mapkit import analyze, gen, layers  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('specs', nargs='+', help='map descriptions (JSON)')
    ap.add_argument('--out', required=True, help='folder for the layer folders and maps.txt')
    ap.add_argument('--preview', help='folder for PNG previews and reports')
    ap.add_argument('--only', help='generate only this map id')
    args = ap.parse_args()
    lines = []
    ids = set()
    for path in args.specs:
        with open(path, encoding='utf-8') as f:
            spec = json.load(f)
        for variant in spec['maps']:
            mid = variant['id']
            if mid in ids:
                raise SystemExit('mapgen: map id %s twice' % mid)
            ids.add(mid)
            lines.append('%s %s' % (mid, variant['file']))
            if args.only and mid != args.only:
                continue
            try:
                meta, lay = gen.generate(spec, variant)
            except gen.MapError as e:
                raise SystemExit('mapgen: %s: %s' % (os.path.basename(path), e))
            layers.write(os.path.join(args.out, mid), meta, lay)
            rep, _, _ = analyze.report(meta, lay)
            head = 'mapgen: %s "%s" %dx%d, %d players, %d harbors -> %s' % (
                mid, meta['title'], meta['width'], meta['height'], meta['players'], len(meta['harbors']),
                variant['file'])
            print(head)
            for line in rep:
                print(line)
            if args.preview:
                from mapkit import preview
                os.makedirs(args.preview, exist_ok=True)
                preview.render(meta, lay, os.path.join(args.preview, mid + '.png'))
                with open(os.path.join(args.preview, mid + '.txt'), 'w', encoding='utf-8') as f:
                    f.write('\n'.join([head] + rep) + '\n')
    if not args.only:
        os.makedirs(args.out, exist_ok=True)
        with open(os.path.join(args.out, 'maps.txt'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
