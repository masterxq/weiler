# SPDX-License-Identifier: GPL-2.0-or-later
"""Generator modules of the free game world (registry).

A module is a file modules/<name>.py (or a package modules/<name>/) with
    NAME = '<name>'
    PLACEHOLDER = False            # True only for the placeholder module
    USES = ['icons']               # optional: other modules whose models it imports (part of its job hashes)
    def plan(ctx): -> [freedata.manifest.Job]
        Runs in the main process. ctx (build.Context) has manifest (inventory, roles, required keys), rttr (RTTR
        folder), world (atlas layout of the world descriptions), sound_rates, unclaimed (only for the placeholder).
        Each job lists the keys it produces; a key may be claimed by one module only.
    def run(params, out): -> None
        Runs in a worker process. Writes the files of the job's keys below out/<archive path>/ in the format of
        data/free/reference/FORMAT.md (e.g. out/DATA/MAP_0_Z.LST/0200.rle.nx12.ny40.bmp, or the whole BOB folder).

Every required key that no module claims is produced by the placeholder module. A new graphics module therefore only
has to claim the keys it draws and be added to MODULES; build.py --report then shows fewer placeholders in its groups.
"""

#: Modules that draw real content, in build order (the placeholder module fills the rest and is not listed here)
MODULES = [
    'palette',
    'terrain',
    'nature',
    'buildings',
    'icons',
    'figures',
    'work',
    'portraits',
    'sounds',
]

#: The module that fills every unclaimed key
PLACEHOLDER_MODULE = 'placeholder'
