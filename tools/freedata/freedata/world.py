# SPDX-License-Identifier: GPL-2.0-or-later
"""Texture atlas layout from the world descriptions of the RTTR core (RTTR/gamedata/world/*.lua, GPL).

Small regex parser (no Lua needed): for every texture file (e.g. GFX/TEXTURES/TEX5.LBM) the terrains, terrain edges
and roads with their rectangle in the 256x256 atlas, kind (land, water, lava, snow, mountain) and palette animation.
weiler-datatool check reads the same files with the real loader of the game.
"""

import glob
import os
import re

GAME_PREFIX = '<RTTR_GAME>/'


def _strip_comments(text):
    return re.sub(r'--[^\n]*', '', text)


def _blocks(text, call):
    """Bodies of every `rttr:<call>{ ... }` (balanced braces)."""
    out = []
    for m in re.finditer(r'rttr:%s\s*\{' % call, text):
        depth, i = 1, m.end()
        while depth and i < len(text):
            depth += {'{': 1, '}': -1}.get(text[i], 0)
            i += 1
        out.append(text[m.end():i - 1])
    return out


def _string(body, key, variables):
    m = re.search(r'\b%s\s*=\s*(?:__)?\s*("([^"]*)"|(\w+))' % key, body)
    if not m:
        return None
    return m.group(2) if m.group(2) is not None else variables.get(m.group(3))


def _number(body, key, default=None):
    m = re.search(r'\b%s\s*=\s*(-?(?:0[xX][0-9a-fA-F]+|\d+))' % key, body)
    return int(m.group(1), 0) if m else default


def _pos(body):
    m = re.search(r'\bpos\s*=\s*\{([^}]*)\}', body)
    return tuple(int(v.strip(), 0) for v in m.group(1).split(',')) if m else None


def _texture(path):
    return path[len(GAME_PREFIX):] if path and path.startswith(GAME_PREFIX) else path


def parse_world(world_dir):
    """{texture file: {'terrains': [...], 'edges': [...], 'roads': [...]}} of all *.lua in world_dir.

    Every entry is a dict with name, pos (x, y, w, h; w/h 0 = rest of the image), kind (terrains), palAnimIdx
    (terrains, -1 = none), texType (terrains: overlapped, stacked or rotated), edgePriority, color (terrains: minimap
    color 0xAARRGGBB) and landscape. Paths are relative to the game folder (GFX/TEXTURES/TEX5.LBM).
    """
    atlases = {}

    def atlas(tex):
        return atlases.setdefault(_texture(tex), {'terrains': [], 'edges': [], 'roads': []})

    for path in sorted(glob.glob(os.path.join(world_dir, '*.lua'))):
        with open(path, encoding='utf-8') as f:
            text = _strip_comments(f.read())
        variables = {m.group(1): m.group(2) for m in re.finditer(r'^\s*(\w+)\s*=\s*"([^"]*)"', text, re.M)}
        for body in _blocks(text, 'AddLandscape'):
            name = _string(body, 'name', variables)
            for m in re.finditer(r'\b(\w+)\s*=\s*\{\s*texture\s*=\s*(\w+|"[^"]*")\s*,\s*pos\s*=\s*\{([^}]*)\}', body):
                tex = m.group(2).strip('"') if m.group(2).startswith('"') else variables.get(m.group(2))
                atlas(tex)['roads'].append({'name': m.group(1), 'landscape': name,
                                            'pos': tuple(int(v.strip(), 0) for v in m.group(3).split(','))})
        for body in _blocks(text, 'AddTerrainEdge'):
            atlas(_string(body, 'texture', variables))['edges'].append(
                {'name': _string(body, 'name', variables), 'landscape': _string(body, 'landscape', variables),
                 'pos': _pos(body)})
        for body in _blocks(text, 'AddTerrain'):
            kind = _string(body, 'kind', variables) or 'land'
            atlas(_string(body, 'texture', variables))['terrains'].append(
                {'name': _string(body, 'name', variables), 'landscape': _string(body, 'landscape', variables),
                 'kind': kind, 'edgeType': _string(body, 'edgeType', variables), 'pos': _pos(body),
                 'palAnimIdx': _number(body, 'palAnimIdx', -1),
                 'texType': _string(body, 'texType', variables) or 'overlapped',
                 'edgePriority': _number(body, 'edgePriority', 0), 'color': _number(body, 'color')})
    return atlases


def rect(pos, size=256):
    """(x0, y0, x1, y1) of a pos inside an image of size x size (w/h 0 = rest of the image), clipped."""
    x, y, w, h = pos
    w = size - x if w == 0 else w
    h = size - y if h == 0 else h
    return max(0, x), max(0, y), min(size, x + w), min(size, y + h)
