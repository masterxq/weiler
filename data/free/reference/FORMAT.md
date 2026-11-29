# Source tree of the free game world

`weiler-datatool pack <src> <out>` builds the game data folder (`DATA/...`, `GFX/...` in the original container
formats) from a source tree written by the generators in `tools/freedata`. This file describes that tree. Files in it
are never checked in; they are created at build time.

    weiler-datatool pack <src> <out> --inventory data/free/reference/inventory.json \
        --roles data/free/reference/roles.json

Every run with the same input writes byte-identical files. The last line is a summary
`pack: N archives, M items (K own, C copied), E errors, W warnings`; the exit code is 1 if there were errors
(archives with errors are not written). `weiler-datatool selftest` checks the packer (also a ctest).

## Archives

Every archive is a folder named exactly like the archive file, relative to the game folder and in upper case as the
game expects it, e.g. `src/DATA/MAP_0_Z.LST/`. The extension decides the output format:

| Folder | Output | Content |
|---|---|---|
| `*.LST` | LST | any entries |
| `*.DAT` | `*.DAT` + `*.IDX` | any entries; the name part of the file name is stored in the IDX (at most 15 characters) |
| `*.BBM` | BBM | palettes only, from index 0 without gaps (`GFX/PALETTE/PAL5.BBM/0000.palette.act`) |
| `*.LBM` | LBM | index 0 an uncompressed bitmap (`0000.bmp`), then color cycles (`paletteanims.txt`) |
| `*.BOB` | BOB | see below |

`GFX/PALETTE/PAL5.BBM` is required: all bitmaps are encoded with it. Other files of the tree root are ignored except
`FREEDATA.INI` (copied to the output) and `copies.json` (copy rules, see below). `tools/freedata/build.py` also
writes `provenance.json` there (which generator module produced each entry; ignored by the packer).

## Entries

File names follow the RTTR folder convention (`libsiedler2::readFolderInfo`), parts separated by dots:
`<index>[.<type>][.<name>][.nx<x>][.ny<y>].<extension>`, e.g. `0200.rle.nx12.ny40.bmp`. The index is decimal (or hex
with `0x`/`U+`). Leading zeros are allowed and recommended.

| File | Entry |
|---|---|
| `<i>.rle.nx..ny...bmp` | RLE bitmap |
| `<i>.player.nx..ny...bmp` | player bitmap; the indices 128-131 become the player color layer (color 0-3) |
| `<i>.shadow.nx..ny...bmp` | shadow; every pixel that is not transparent is shadow (the game draws them black, 25 %) |
| `<i>[.name][.nx..ny..].bmp` | uncompressed bitmap; every index is kept, also 254 |
| `<i>.palette.act` | palette (768 bytes RGB); `.bbm` also works |
| `<i>.wav` | wave (PCM, 8 or 16 bit); written with a canonical 44 byte header, other chunks are dropped |
| `<i>.xmi`, `<i>.mid` | (X)MIDI sound |
| `<i>.dx<a>.dy<b>.fon/` | font: folder of glyph BMPs `<code>.<type>[.nx..ny..].bmp` (codes up to 255; `.fonx` for more) |
| `<i>.empty` | explicit empty entry (only makes the archive long enough) |
| `paletteanims.txt` | color cycles at their archive indices (libsiedler2 text format, see below) |

Files of unknown type or without index are ignored with a warning (bitmaps without index are an error).

**Bitmaps** must be 8 bit (or 4 bit) BMPs whose palette equals PAL5 at every index that is used: the index values are
used as they are, there is no color lookup. Index 254 (255, 0, 143) is transparent. RLE, shadow and player bitmaps lose
their transparent borders and get the anchor corrected (`--no-trim` keeps them; fully transparent images keep their
size). Uncompressed bitmaps, LBM images and font glyphs are never trimmed.

**Limits of the formats** (the packer rejects violations): player bitmaps need at most 65535 bytes of run length data
(a 320x200 canvas full of pixels is too large, the visible part is what counts after trimming); shadow bitmaps allow runs
of at most 255 pixels per row and 65535 bytes.

**Entry count:** an archive gets max(highest index + 1, count in `--inventory`), so indices of the original stay where
they are (e.g. `WROM_Z.LST` 600, `ROM_BOBS.LST` 2600).

## Palette (PAL5)

- Index 254 must be (255, 0, 143), the transparent color.
- **White (255, 255, 255) must exist**: libsiedler2 decodes every shadow bitmap with the index of white and throws
  if it is missing (the packer and `check` report it).
- No color twice (`check` in free mode): the lookup takes the first match.

## LBM (terrain textures)

`0000.bmp` (256x256 for the terrain atlas) and `paletteanims.txt`:

    Palette animations V1
    10	16384	active	forwards	240	247
    11	8192	active	forwards	248	251

Columns: archive index (= `palAnimIdx` of the world description), rate, `active`/`inactive`, `forwards`/`backwards`,
first and last palette index. The loader treats every cycle with a rate above 0 as active and moving up, as S2 does:
inactive cycles are written with rate 0 (warning if a rate was given), `backwards` is ignored for active cycles, an
active cycle with rate 0 is an error. Missing indices up to the entry count are filled with inactive cycles. The CMAP
of the LBM is PAL5 in its order (no index is swapped).

**Transparency in textures is index 0, not 254:** libsiedler2 (`LoadLBM`) makes index 0 transparent in every LBM
without a mask, and `Loader::extractTexture` keeps that. Edge and road textures therefore use index 0 for their
transparent parts; index 254 is drawn as pink there, and black (index 0) cannot be used as an opaque color in the atlas.

## BOB

    DATA/BOBS/JOBS.BOB/body/f<fat 0-1>_d<dir 0-5>_s<step 0-7>.ny<y>.bmp   all 96 required
    DATA/BOBS/JOBS.BOB/overlay/<n>.ny<y>.bmp                            0 .. number of overlays - 1
    DATA/BOBS/JOBS.BOB/links.txt

All images are player bitmaps 32 px wide with nx 16 (implicit), height and ny 0-255. Directions as `ImgDir`:
0 E, 1 SE, 2 SW, 3 W, 4 NW, 5 NE. `links.txt` has one line per sprite `<sprite>\t<overlay>[\t<y offset>]`
(`#` comments; format of `ArchivItem_Bob::writeLinks`), sprite = ((bobId * 8 + step) * 2 + fat) * 6 + dir; all
sprites from 0 to a multiple of 96 minus 1 are required (JOBS: 93 bob ids, CARRIER: 34). The overlay is drawn at its
ny plus the y offset.

The body images share one color block, the overlays one block per direction; each block holds at most 65535 bytes.
Identical rows are stored once, so a small number of distinct overlays (one per job, direction and fatness, as planned)
stays far below the limit. An overlay is stored in the block of the direction of the first link that uses it, because
the loader reads it from there; overlays without a link are stored but never loaded.

## Copy rules

Indices that are not drawn come from copy rules: with `--roles` (and `--inventory`) the rules of
`data/free/reference/roles.json`, otherwise from `--copies <file>` or `<src>/copies.json` in the format of
`weiler-datatool copies`:

    {"format": 1, "copies": [
     {"target": "DATA/MBOB/VIK_Z.LST", "source": "DATA/MBOB/ROM_Z.LST", "archive": 1},
     {"target": "DATA/CBOB/ROM_BOBS.LST", "source": "DATA/CBOB/ROM_BOBS.LST", "pairs": [[1000, 400], ...]}]}

Precedence per index: index copy (`pairs`) before an own entry of the tree before a whole archive copy. Copies are
resolved after the source archive is complete (own entries, its archive copy, its index copies), so chains work
(`WVIK_Z <- WROM_Z <- ROM_Z`); index copies inside one archive read the state before any of its index copies. Own
entries replaced by an index copy give a warning, an empty copy source too. BOB files can only be copied as a whole;
cycles are an error.

## Uncompressed bitmaps, DAT/IDX

IDX: number of entries (u32), per entry 16 bytes name (zero padded), offset in the DAT (u32), 6 zero bytes, type
(i16). DAT: per entry the type (i16) and the data as in an LST. Empty entries have type 0. Uncompressed bitmaps are
written with a palette without transparency so that index 254 survives (libsiedler2 would write it as 0).
