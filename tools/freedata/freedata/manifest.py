# SPDX-License-Identifier: GPL-2.0-or-later
"""What the free data set has to contain: inventory, role map and copy rules -> required entries ("keys").

A key names one unit of the source tree that exactly one module produces:
- (archive, index) for an entry of an LST/DAT/BBM archive, e.g. ('DATA/MAP_0_Z.LST', 200);
- (archive, None) for a whole BOB or LBM file (bodies, overlays and links, or atlas and color cycles, belong together).
As text: 'DATA/MAP_0_Z.LST:200', 'DATA/BOBS/JOBS.BOB:*'.

Entries that come from copy rules (other nations, winter, MAP_1/2_Z, the fight frames of the other nations, the other
palettes) are not required: weiler-datatool pack fills them.
"""

import json
from dataclasses import dataclass, field

from .roles import Roles

WHOLE = None


def key_str(key):
    archive, index = key
    return '%s:%s' % (archive, '*' if index is None else index)


def parse_key(text):
    archive, _, index = text.rpartition(':')
    return archive, None if index == '*' else int(index)


def is_whole_archive(archive):
    """BOB and LBM files are produced as a whole."""
    return archive.upper().endswith(('.BOB', '.LBM'))


@dataclass
class Job:
    """One unit of work of a module: produces exactly the given keys into its own staging folder.

    `name` is unique within the module (also the folder name, so only [A-Za-z0-9_.-]). `params` must be JSON
    serializable and contain everything the job depends on besides the code of the module and of the toolkit: the
    job is rerun only when its keys, its params or that code change.
    """
    name: str
    keys: list
    params: dict = field(default_factory=dict)


class Manifest:
    """Inventory (structure of the original), role map and expanded copy rules."""

    def __init__(self, inventory_path, roles_path, copies_path=None):
        with open(inventory_path, encoding='utf-8') as f:
            inv = json.load(f)
        self.archives = {a['path']: a for a in inv['archives']}
        self.roles = Roles(roles_path)
        self.archive_copies = set()   # archives that are a whole copy of another one
        self.index_copies = {}        # archive -> set of indices filled by an index copy
        for c in self.roles.copies:
            if 'table' not in c and 'from' not in c:
                self.archive_copies.add(c['target'])
        if copies_path:
            with open(copies_path, encoding='utf-8') as f:
                expanded = json.load(f)
            for c in expanded['copies']:
                if c.get('pairs'):
                    self.index_copies.setdefault(c['target'], set()).update(t for t, _ in c['pairs'])
        else:
            # Without the expanded rules (weiler-datatool copies) only the ranges are known
            for c in self.roles.copies:
                if 'from' in c:
                    self.index_copies.setdefault(c['target'], set()).update(range(c['from'], c['to'] + 1))
        self.required = self._required()

    def items(self, archive):
        """{index: item} of an archive of the inventory."""
        return {it['i']: it for it in self.archives[archive].get('items', [])}

    def item(self, key):
        archive, index = key
        return self.archives[archive] if index is None else self.items(archive)[index]

    def _required(self):
        req = {}
        for path, arch in sorted(self.archives.items()):
            if is_whole_archive(path):
                if path not in self.archive_copies:
                    req[(path, WHOLE)] = arch
                continue
            copied = self.index_copies.get(path, set())
            for it in arch.get('items', []):
                i = it['i']
                if i in copied:
                    continue
                role = self.roles.find(path, i)
                if role is None and path in self.archive_copies:
                    continue  # comes from the archive copy
                req[(path, i)] = it
        return req

    def group(self, key):
        """Group of the role of an archive entry (None for whole files or unknown)."""
        archive, index = key
        if index is None:
            return None
        role = self.roles.find(archive, index)
        return role['group'] if role else None

    def units(self, key):
        """Report units of a key: [(group, count)]. Whole files count their bodies, bob ids or entries."""
        archive, index = key
        if index is not None:
            return [(self.group(key), 1)]
        out = []
        arch = self.archives[archive]
        if arch.get('kind') == 'bob':
            for r in self.roles.of_archive(archive):
                if r.get('space') in ('bodies', 'ids'):
                    out.append((r['group'], r['to'] - r['from'] + 1))
        else:
            for it in arch.get('items', []):
                r = self.roles.find(archive, it['i'])
                out.append((r['group'] if r else None, 1))
        return out
