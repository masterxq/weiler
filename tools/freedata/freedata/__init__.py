# SPDX-License-Identifier: GPL-2.0-or-later
"""Toolkit of the generators of the free game world "Spandorf" (tools/freedata/PLAN.md).

Data and files: manifest (inventory, roles, copy rules, required entries, jobs), roles, palette (PAL5, final colors),
bmpio (8 bit BMPs with RTTR file names), world (texture positions of the world descriptions), wav (waves, XMIDI,
sound.scs).

Render toolkit (AP7), from model to sprite:
    mesh      primitives (box, gable, lathe, sphere, tube, plank, extrude, ...), transformations, Model = parts
    material  materials = palette ramps + shading parameters (lacquer, wood grain, matte, player color)
    iso       camera of the game (2:1 node grid), sun and shadow direction, directions and mirror rules
    raster    vectorised z-buffer rasteriser, procedural patterns
    outline   outer outline and inner contour lines
    shadow    shadow silhouettes on the ground
    sprite    Sprite (indices + anchor): trim, mirror, fixed canvas, write
    render    sprite(), shadow(), directions(): the entry point
    puppet    peg figures with joints, poses and tools (framework, AP12/AP13 complete it)
See render.py for the pipeline and PROGRESS.md (AP7) for a short guide and the binding style rules.

Only numpy and PIL are used. Nothing in here ever reads the original game data.
"""
