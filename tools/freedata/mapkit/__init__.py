# SPDX-License-Identifier: GPL-2.0-or-later
"""Map toolkit of the free game world "Spandorf": map descriptions (data/free/maps/*.json) -> node layers.

    geom      node grid of the S2 map format (rows shifted by half a node, triangles RSU/USD, wrap-around), distances,
              mirror symmetry
    noise     seeded value noise (fractal)
    s2        terrain ids of the green land (RTTR/gamedata/world/greenland.lua), object, resource and animal codes of
              the map format (libsiedler2/archives.h)
    gen       feature list -> layers (altitude, terrains incl. harbor bits, objects, resources, animals)
    analyze   approximate building quality (rules of BQCalculator) and resources around the headquarters
    preview   PNG preview
    layers    layer folder (meta.json + <layer>.bin), the input of weiler-datatool map

Kept apart from the graphics toolkit freedata/ on purpose: build.py hashes freedata/ into every graphics job, a change
of a map would rebuild all graphics. Nothing in here reads the original game data.
"""
