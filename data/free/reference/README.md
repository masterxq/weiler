# Reference for the free game world

These files describe the *structure* of the game data that Weiler loads, so that a free data set can be built that
fits every index the game and its loader expect. They are the input of `weiler-datatool check` and of the
generators in `tools/freedata` (see `tools/freedata/PLAN.md`).

## inventory.json

Written by `weiler-datatool inventory <S2> -o inventory.json` from a folder with the original data (the folder
containing `DATA` and `GFX`). It lists the archives of `PLAN.md` 1.1 and contains structure numbers only:

- archives: path, kind (`archive` for LST, DAT/IDX, BBM, LBM; `bob` for BOB files), number of entries;
- items: index, type (`rle`, `shadow`, `player`, `bitmap`, `palette`, `palanim`, `sound`, `font`, ...), size `w`/`h`,
  anchor `nx`/`ny`, visible box relative to the anchor `box` = [x, y, w, h], player color pixels yes/no `pp`;
  color cycles (CRNG): first/last palette index, rate, active, direction; sounds: kind, channels, bits, samples;
  fonts: glyph count and spacing;
- BOB files: height, anchor, visible box of the 96 bodies and of every overlay, number of links, and per bob id the
  number of distinct overlays and the range of the y offsets.

It never contains pixels, colors, palettes, samples, texts, names or map data. The test `datatool_inventory_original`
(only with `-DWEILER_TEST_DATA=<S2>`) checks that the inventory of the originals is deterministic and equals this
file. Regenerate it only when the archive list or the format changes:

    ./build/src/weiler-datatool inventory /path/to/S2 -o data/free/reference/inventory.json

## roles.json

Hand maintained. Every occupied index of the inventory gets exactly one role or is covered by a copy rule:

- `groups`: the groups of `PLAN.md` (one per graphics work package, plus `ui` and `unused`). `unused` marks indices
  that no code path of Weiler or the RTTR core reads; they must still exist with the same type.
- `roles`: `archive`, optional `space` (`items` = archive entries, the default; `ids` = bob ids of a BOB file;
  `bodies` = body images of a BOB file), inclusive range `from`-`to` (may span empty indices), `group`, `role`,
  `formula` (index formula and parameters), `ref` (code reference), optional `note` and `nation`. Optional
  `"box": "free"`: the free data set may draw these entries at another size or composition (interface icons, which
  the Weiler interface scales into its cells; the work and fight scenes of ROM_BOBS, which carry their own props and
  place the figure where the free buildings leave room; the mission pictures); `check` then gives no box warning for
  them and their copies.
- `copies`: how the free data set fills indices without drawing them:
  - whole archive: `{"target", "source"}`, index i of the target comes from index i of the source;
  - index range: `{"target", "source", "from", "to", "sourceFrom"}`;
  - code table: `{"target", "source", "table": "fights"}`, the pairs come from the game code (Viking, Japanese and
    African fight and hit frames from the Roman frame at the same position of `FIGHT_ANIMATIONS`/`HIT_SOLDIERS`).

  Precedence for an index: index copy (range or table) before an own role before a whole-archive copy. So a copied
  archive can still get own roles for indices its source lacks (winter-only doors in `WROM_Z.LST`).
  `weiler-datatool copies --inventory inventory.json --roles roles.json` prints all copy rules expanded to index
  pairs (input for the packer).

Check after every change (also a ctest, `datatool_roles`):

    ./build/src/weiler-datatool check --inventory data/free/reference/inventory.json \
        --roles data/free/reference/roles.json --verbose

It reports indices without a role, overlapping roles, copies whose source has another type, and prints the number of
indices per group.

## Checking a data folder

    ./build/src/weiler-datatool check <S2> --inventory data/free/reference/inventory.json

checks a folder (original or free) against the rules of the loader: required files, every archive loads, every
index of the reference exists with the same type (and sound kind), all 96 bodies and at least as many links in the
BOB files, mono waves at the indices of `RTTR/sound.scs`, texture positions and active color cycles at the
`palAnimIdx` of `RTTR/gamedata/world/*.lua` (read with the game's own loader), palettes and non-empty IO/RESOURCE.
Visible boxes that differ more than 50 % from the original only give a warning. With `FREEDATA.INI` in the folder
(or `--free`) also the palette rules of the free data set apply (no duplicate colors in PAL5, transparent color
(255, 0, 143) on index 254).

## Source tree and packer

`FORMAT.md` describes the source tree that the generators write and `weiler-datatool pack` turns into the archives
(file names, entry types, BOB layout, color cycles, copy rules, limits of the formats). `weiler-datatool selftest`
(ctest `datatool_selftest`) checks the packer with synthetic data.

## Legal note

Only functional structure numbers of the originals are stored here (indices, types, sizes, anchors, boxes, counts).
The generators of the free data set never read the original data. This is an assessment, not legal advice; it has to
be confirmed by a human before publication.
