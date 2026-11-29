# SPDX-License-Identifier: GPL-2.0-or-later
"""Role map (data/free/reference/roles.json): what each index of the original structure is used for."""

import bisect
import json


class Roles:
    def __init__(self, path):
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        self.groups = data['groups']
        self.copies = data['copies']
        self.roles = data['roles']
        self._by_space = {}
        for r in self.roles:
            self._by_space.setdefault((r['archive'], r.get('space', 'items')), []).append(r)
        self._starts = {}
        for k, lst in self._by_space.items():
            lst.sort(key=lambda r: r['from'])
            self._starts[k] = [r['from'] for r in lst]

    def find(self, archive, index, space='items'):
        """The role covering an index (None if there is none)."""
        k = (archive, space)
        lst = self._by_space.get(k)
        if not lst:
            return None
        pos = bisect.bisect_right(self._starts[k], index) - 1
        if pos >= 0 and lst[pos]['to'] >= index:
            return lst[pos]  # roles do not overlap (weiler-datatool check --roles)
        return None

    def of_archive(self, archive):
        return [r for r in self.roles if r['archive'] == archive]

    def in_group(self, group):
        return [r for r in self.roles if r['group'] == group]
