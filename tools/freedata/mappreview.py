#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Preview and resource report of a generated map (a layer folder of mapgen.py).

    mappreview.py <layer folder> [-o preview.png] [--radius 10]

Prints the approximate building sites in the territory of every headquarters and the resources around it (trees,
stone piles, mountain deposits, fish, animals); -o writes the PNG preview (landscape and building quality).
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from mapkit import analyze, layers  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('folder')
    ap.add_argument('-o', '--out', help='PNG file')
    ap.add_argument('--radius', type=int, default=10, help='radius for trees, stones and animals')
    args = ap.parse_args()
    meta, lay = layers.read(args.folder)
    rep, _, _ = analyze.report(meta, lay, radius=args.radius)
    print('%s "%s"' % (meta.get('map', os.path.basename(args.folder)), meta['title']))
    for line in rep:
        print(line)
    if args.out:
        from mapkit import preview
        preview.render(meta, lay, args.out)


if __name__ == '__main__':
    main()
