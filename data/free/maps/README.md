# Maps of the free world

Every `*.json` here describes one landscape; `tools/freedata/mapgen.py` makes one or more maps of it (a campaign map
and a free play variant with more headquarters), `weiler-datatool map` writes them as WLD files. Nothing is copied
from or modelled on a map of the original game. Build: `data/free/BuildFreeMaps.cmake` (part of `ninja`).

| File | Maps | Content |
|---|---|---|
| `lichtung.json` | `S2/DATA/MAPS4/LICHTUNG.WLD` "Lichtung" 48x48, 2 | two clearings in the forest, half turn symmetric; the smallest green map, so the introduction uses it (player 0) |
| `sp01.json` | `campaigns/spandorf/SP01.WLD` "Erste Späne" 64x64, 1; `S2/DATA/MAPS4/SPAENE.WLD` "Erste Späne (frei)", 2 | level 1: island, forest north-west, stone blocks east, mountains north, lake south |
| `sp02.json` | `campaigns/spandorf/SP02.WLD` "Zwei Ufer" 96x96, 2; `S2/DATA/MAPS4/ZWEIUFER.WLD` "Zwei Ufer (frei)", 4 | level 2: west island and east shore joined by a land bridge in the north, gold island in the strait, 6 harbor places |
| `vierwinde.json` | `S2/DATA/MAPS4/VIERWIND.WLD` "Vier Winde" 96x96, 4 | four-leaf clover continent, mirror symmetric (fair start), contested gold mountain in the middle; the map of the `free_*` tests |

Preview and resource report while editing (`--only` makes one map):

    python3 tools/freedata/mapgen.py data/free/maps/sp02.json --out /tmp/maps --preview /tmp/maps
    python3 tools/freedata/mappreview.py /tmp/maps/sp02 -o sp02.png
    weiler-datatool map /tmp/maps/sp02 /tmp/SP02.WLD && weiler-headless --free --map /tmp/SP02.WLD --ais 2 \
        --map-report 10 --sea --minutes 60 --report 15

The preview shows the landscape (terrain shaded by the relief, trees, stone piles, deposits, fish, animals,
headquarters, harbor places, named features) and the approximate building quality; the report counts building sites
in the start territory and resources around every headquarters. `weiler-headless --map-report` gives the exact
numbers of the game.

## Format

```
{
 "id": "sp01", "seed": 1101, "size": 64, "author": "Weiler",
 "symmetry": "none" | "mirror2x" | "mirror2y" | "mirror4" | "rotate2",
 "terrain": {"base": 14, "hills": 2.5, "hill_scale": 16, "water_level": 9, "beach": "steppe", "border": 3,
             "coast_ramp": 3, "flowers": 0.42, "dry": 0.62, "fish_range": 4, "hq_clear": 4},
 "trees": {"scatter": 0.03, "species": {"oak": 3, "birch": 2}, "mountain": 0.12},
 "animals": {"density": 0.006, "species": {"rabbit": 3, "deer": 2}, "ducks": 0.03},
 "deco": {"density": 0.06},
 "maps": [{"id": "sp01", "file": "campaigns/spandorf/SP01.WLD", "title": "Erste Späne", "hqs": [[31, 34]],
           "mirror_hqs": false}],
 "features": [ ... ]
}
```

- Square maps with an even size only (the harbor bits of the core's map writer assume width = height). Titles at
  most 19 characters (Latin-1). Coordinates are nodes `[x, y]` (column, row; odd rows are shifted right by half a
  node), radii and widths are node distances (a radius 10 is 10 columns wide and about 11.5 rows high).
- `symmetry`: fields and random numbers are evaluated on the folded map, so the features describe only the top left
  quarter (`mirror4`), the left or top half (`mirror2x`, `mirror2y`) or the upper half (`rotate2`); with
  `"mirror_hqs": true` the headquarters are mirrored as well (player order: the given one, then its images).
- `terrain`: altitude of the land (`base`) with low hills (`hills` amplitude, `hill_scale`), water level, beach
  terrain at the coast (`steppe`, or `""`), open sea along the border (`border` nodes: the map wraps around).
- Every feature has a shape: `"at": [x, y]` with `"radius": r` or `[rx, ry]` and `"angle"` (degrees), or `"path":
  [[x, y], ...]` with `"width"`; `"noise"` (about the share of the radius by which the edge wanders) and
  `"noise_scale"` make the edge natural. `"name"` labels it in the preview and the report; `"only": [map ids]`
  limits it to some maps of the description.
- `deco`: decoration without function (bushes, flowers, mushrooms, pebbles, reeds; map objects 0xC8, which roads,
  flags and buildings remove) on free plain land away from headquarters and harbors. The kind follows the
  surroundings (meadow, forest edge, dry land, rocky land at mountains, shore; mixes `DECO_ZONES` in
  `tools/freedata/mapkit/s2.py`); `density` (default 0.06, 0 = none) is the share of free nodes. It is placed after
  everything else, so it does not change other layers. [AP9]

| Type | Effect | Options |
|---|---|---|
| `land` | land (union with earlier land) | |
| `water` | water (lake, bay, strait; cuts earlier land) | |
| `mountain` | mountain terrain with a ring of mountain meadow, height with ridges, deposits as clusters | `height`, `snow` (shape value above which it is snow, e.g. 0.8: the inner fifth), `resources` {coal, iron, gold, granite: share}, `cluster` (nodes per cluster), `richness`, `empty` |
| `deposit` | forces one deposit inside the shape (mountain nodes only; own random numbers, so adding one at the end of the list changes nothing else) | `resource`, `amount` [min, max] (1-7) |
| `forest` | tree density | `density` (0-0.95), `species` {pine, birch, oak, cypress, cherry, fir: weight} |
| `stones` | granite piles (a pile with four piles around is left out, passages stay open) | `density`, `size` [min, max] (1-6) |
| `patch` | terrain on plain land | `terrain` (meadow1-3, flowers, savannah, steppe, swamp, desert1/2) |
| `animals` | animal density | `density`, `species` {rabbit, fox, stag, deer, sheep: weight} |
| `harbor` | harbor place at the best node within `radius` of `at` (castle-sized, coast at a sea of more than 20 points, not in the NW, flag possible), flattened, kept free | `radius` |
| `clear` | no trees or stones inside | |

Checks of mapgen (the build fails): headquarters need buildable land within 2 nodes and no water within 3 (the
message names the nearest good node), every harbor feature needs a place. `weiler-datatool map` checks the size,
title, terrain ids of the landscape (world description), harbor bits, object codes and headquarters, and reads the
file back.
