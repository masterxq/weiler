#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Build the source tree of the free game world "Spandorf" (input of weiler-datatool pack).

    build.py --inventory data/free/reference/inventory.json --roles data/free/reference/roles.json \\
        --copies <copies.json of weiler-datatool copies> --out build/freedata/src [-j N]
    build.py --report --out build/freedata/src

1. Required entries ("keys") from inventory, role map and copy rules (freedata.manifest).
2. Every module of modules.MODULES plans jobs and claims keys; every key nobody claims goes to the placeholder module.
3. Jobs run in parallel, each into its own staging folder <cache>/<module>/<job>/. A job is skipped when its hash
   (code of the module and of the toolkit freedata/, keys, params) equals the one of the last run: incremental.
4. The source tree <out> is assembled from the staging folders (hard links), with FREEDATA.INI and provenance.json
   (which module produced each key; placeholder or not). --report prints the share of placeholders per role group.

The generators never read the original game data: the inventory holds structure numbers only.
"""

import argparse
import hashlib
import importlib
import json
import os
import shutil
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from freedata import world, wav  # noqa: E402
from freedata.manifest import Manifest, is_whole_archive, key_str, parse_key  # noqa: E402
import modules as registry  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, '..', '..'))
PROVENANCE = 'provenance.json'
MARKER = 'FREEDATA.INI'
DONE = '.done.json'


class Context:
    """What the plan() of a module sees."""

    def __init__(self, manifest, rttr):
        self.manifest = manifest
        self.rttr = rttr
        self.world = {k: v for k, v in world.parse_world(os.path.join(rttr, 'gamedata', 'world')).items()}
        self.sound_rates = wav.sound_rates(os.path.join(rttr, 'sound.scs'))
        self.unclaimed = []


def _hash_files(paths):
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(os.path.relpath(p, HERE).encode() + b'\0')
        with open(p, 'rb') as f:
            h.update(f.read())
    return h.hexdigest()


def _py_files(path):
    if os.path.isfile(path):
        return [path]
    out = []
    for root, _, files in os.walk(path):
        out += [os.path.join(root, f) for f in files if f.endswith('.py')]
    return out


def _module_files(module_name):
    mod = os.path.join(HERE, 'modules', module_name)
    return _py_files(mod if os.path.isdir(mod) else mod + '.py')


def code_hash(module_name):
    """Hash of the toolkit, of the module (file or package) and of the modules it names in USES (models it borrows
    from other modules, e.g. the wares of 'icons'), so a change there renders the module again."""
    toolkit = _py_files(os.path.join(HERE, 'freedata'))
    files = _module_files(module_name)
    for other in getattr(importlib.import_module('modules.' + module_name), 'USES', ()):
        files += _module_files(other)
    return _hash_files(toolkit + files)


def job_hash(code, job):
    h = hashlib.sha256(code.encode())
    h.update(json.dumps([key_str(k) for k in job.keys], sort_keys=True).encode())
    h.update(json.dumps(job.params, sort_keys=True, separators=(',', ':')).encode())
    return h.hexdigest()


def _key_of(relpath, archives):
    """Key of a file of a staging folder (relative path with the archive path in front)."""
    parts = relpath.split('/')
    for n in range(1, len(parts)):
        archive = '/'.join(parts[:n])
        if archive in archives:
            if is_whole_archive(archive):
                return archive, None
            if n + 1 > len(parts):
                break
            token = parts[n].split('.')[0]
            try:
                return archive, int(token, 16) if token.lower().startswith('0x') else int(token)
            except ValueError:
                raise ValueError('%s: entry without index' % relpath)
    raise ValueError('%s: not inside an archive of the inventory' % relpath)


def _run_job(module_name, job_name, params, stage, archives):
    """Worker: run one job into an empty staging folder, return the produced files per key."""
    if os.path.exists(stage):
        shutil.rmtree(stage)
    os.makedirs(stage)
    mod = importlib.import_module('modules.' + module_name)
    mod.run(params, stage)
    files = {}
    for root, _, names in os.walk(stage):
        for name in names:
            rel = os.path.relpath(os.path.join(root, name), stage).replace(os.sep, '/')
            if rel == DONE:
                continue
            files.setdefault(key_str(_key_of(rel, archives)), []).append(rel)
    return {k: sorted(v) for k, v in sorted(files.items())}


def plan_all(ctx):
    """[(module name, module, [jobs])] and {key: module name}."""
    owners = {}
    planned = []
    required = ctx.manifest.required
    for name in registry.MODULES:
        mod = importlib.import_module('modules.' + name)
        if getattr(mod, 'NAME', name) != name or getattr(mod, 'PLACEHOLDER', False):
            raise SystemExit('module %s: NAME must equal the file name and PLACEHOLDER be False' % name)
        jobs = mod.plan(ctx)
        _check_jobs(name, jobs)
        for job in jobs:
            for key in job.keys:
                if key in owners:
                    raise SystemExit('key %s claimed by %s and %s' % (key_str(key), owners[key], name))
                if key not in required:
                    print('build.py: warning: %s claims %s, which is not required (copy rule or not in the '
                          'inventory)' % (name, key_str(key)))
                owners[key] = name
        planned.append((name, mod, jobs))
    ctx.unclaimed = [k for k in required if k not in owners]
    ph = importlib.import_module('modules.' + registry.PLACEHOLDER_MODULE)
    jobs = ph.plan(ctx)
    _check_jobs(registry.PLACEHOLDER_MODULE, jobs)
    for job in jobs:
        for key in job.keys:
            owners[key] = registry.PLACEHOLDER_MODULE
    planned.append((registry.PLACEHOLDER_MODULE, ph, jobs))
    missing = [k for k in required if k not in owners]
    if missing:
        raise SystemExit('no module produces %d keys, e.g. %s' % (len(missing), key_str(missing[0])))
    return planned, owners


def _check_jobs(module_name, jobs):
    names = set()
    for job in jobs:
        if not job.name or not all(c.isalnum() or c in '_.-' for c in job.name) or job.name in names:
            raise SystemExit('module %s: invalid or duplicate job name %r' % (module_name, job.name))
        names.add(job.name)


def build(args):
    t0 = time.time()
    manifest = Manifest(args.inventory, args.roles, args.copies)
    ctx = Context(manifest, args.rttr)
    planned, owners = plan_all(ctx)
    archives = set(manifest.archives)
    cache = args.cache or args.out.rstrip('/') + '.cache'

    todo, results, placeholder_modules = [], {}, set()
    for name, mod, jobs in planned:
        if getattr(mod, 'PLACEHOLDER', False):
            placeholder_modules.add(name)
        code = code_hash(name)
        for job in jobs:
            stage = os.path.join(cache, name, job.name)
            jh = job_hash(code, job)
            done = os.path.join(stage, DONE)
            if not args.force and os.path.exists(done):
                with open(done, encoding='utf-8') as f:
                    prev = json.load(f)
                if prev.get('hash') == jh:
                    results[(name, job.name)] = (job, prev['files'])
                    continue
            todo.append((name, job, stage, jh))

    # Staging folders of jobs that no longer exist
    wanted = {(n, j.name) for n, _, jobs in planned for j in jobs}
    if os.path.isdir(cache):
        for mod_dir in sorted(os.listdir(cache)):
            path = os.path.join(cache, mod_dir)
            for job_dir in (sorted(os.listdir(path)) if os.path.isdir(path) else []):
                if (mod_dir, job_dir) not in wanted:
                    shutil.rmtree(os.path.join(path, job_dir))

    failed = 0
    if todo:
        workers = max(1, min(args.jobs, len(todo)))
        ctx_mp = multiprocessing.get_context('fork') if 'fork' in multiprocessing.get_all_start_methods() else None
        with ProcessPoolExecutor(max_workers=workers, mp_context=ctx_mp) as pool:
            futures = {pool.submit(_run_job, name, job.name, job.params, stage, archives): (name, job, stage, jh)
                       for name, job, stage, jh in todo}
            for fut in as_completed(futures):
                name, job, stage, jh = futures[fut]
                try:
                    files = fut.result()
                except Exception:
                    failed += 1
                    print('build.py: job %s/%s failed:\n%s' % (name, job.name, traceback.format_exc()))
                    continue
                expected = sorted(key_str(k) for k in job.keys)
                if sorted(files) != expected:
                    failed += 1
                    extra = sorted(set(files) - set(expected))[:5]
                    lack = sorted(set(expected) - set(files))[:5]
                    print('build.py: job %s/%s produced other keys than planned: extra %s, missing %s'
                          % (name, job.name, extra, lack))
                    continue
                with open(os.path.join(stage, DONE), 'w', encoding='utf-8') as f:
                    json.dump({'hash': jh, 'files': files}, f, sort_keys=True)
                results[(name, job.name)] = (job, files)
    if failed:
        raise SystemExit('build.py: %d jobs failed' % failed)

    # Assemble the source tree from the staging folders
    if os.path.exists(args.out):
        shutil.rmtree(args.out)
    os.makedirs(args.out)
    entries = {}
    nfiles = 0
    for (name, job_name), (job, files) in sorted(results.items()):
        stage = os.path.join(cache, name, job_name)
        for k, rels in files.items():
            archive, index = parse_key(k)
            entries.setdefault(archive, {})['*' if index is None else str(index)] = name
            for rel in rels:
                dst = os.path.join(args.out, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                try:
                    os.link(os.path.join(stage, rel), dst)
                except OSError:
                    shutil.copyfile(os.path.join(stage, rel), dst)
                nfiles += 1
    shutil.copyfile(args.ini, os.path.join(args.out, MARKER))
    modules_info = {name: {'placeholder': name in placeholder_modules, 'code': code_hash(name)}
                    for name, _, _ in planned}
    prov = {'format': 1,
            'content': 'Which generator module produced each entry of the source tree (keys: archive, then index or '
                       '"*" for a whole BOB/LBM file). Written by tools/freedata/build.py.',
            'modules': modules_info,
            'entries': {a: dict(sorted(e.items(), key=lambda kv: (len(kv[0]), kv[0]))) for a, e in
                        sorted(entries.items())}}
    with open(os.path.join(args.out, PROVENANCE), 'w', encoding='utf-8') as f:
        json.dump(prov, f, indent=1, sort_keys=False)
        f.write('\n')
    stats = group_stats(manifest, prov)
    total = sum(v[0] for v in stats.values())
    ph = sum(v[1] for v in stats.values())
    print('build.py: %d keys, %d files, %d jobs run, %d cached, %.1f s; placeholders %d of %d units'
          % (len(owners), nfiles, len(todo), len(results) - len(todo), time.time() - t0, ph, total))
    if args.stamp:
        with open(args.stamp, 'w', encoding='utf-8') as f:
            f.write('%d keys, %d files\n' % (len(owners), nfiles))


def group_stats(manifest, prov):
    """{group: [units, placeholder units]} over every required key."""
    is_ph = {n: m['placeholder'] for n, m in prov['modules'].items()}
    stats = {}
    for archive, entries in prov['entries'].items():
        for idx, module in entries.items():
            key = (archive, None if idx == '*' else int(idx))
            for group, n in manifest.units(key):
                g = stats.setdefault(group or '(none)', [0, 0])
                g[0] += n
                if is_ph.get(module, True):
                    g[1] += n
    return stats


def report(args):
    path = os.path.join(args.out, PROVENANCE)
    with open(path, encoding='utf-8') as f:
        prov = json.load(f)
    manifest = Manifest(args.inventory, args.roles, args.copies)
    stats = group_stats(manifest, prov)
    print('%-10s %7s %12s %6s  %s' % ('group', 'units', 'placeholder', 'real', 'share'))
    tot = [0, 0]
    for group in sorted(stats):
        n, ph = stats[group]
        tot[0] += n
        tot[1] += ph
        print('%-10s %7d %12d %6d  %5.1f %%' % (group, n, ph, n - ph, 100.0 * ph / n if n else 0))
    print('%-10s %7d %12d %6d  %5.1f %%' % ('total', tot[0], tot[1], tot[0] - tot[1],
                                           100.0 * tot[1] / tot[0] if tot[0] else 0))
    by_module = {}
    for entries in prov['entries'].values():
        for module in entries.values():
            by_module[module] = by_module.get(module, 0) + 1
    print('keys per module: ' + ', '.join('%s %d' % kv for kv in sorted(by_module.items())))
    if args.groups:
        bad = [g for g in args.groups.split(',') if stats.get(g, [0, 0])[1]]
        if bad:
            print('report: placeholders left in ' + ', '.join(bad))
            return 1
    return 0


def main():
    ref = os.path.join(REPO, 'data', 'free', 'reference')
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--inventory', default=os.path.join(ref, 'inventory.json'))
    p.add_argument('--roles', default=os.path.join(ref, 'roles.json'))
    p.add_argument('--copies', help='copy rules expanded by "weiler-datatool copies" (index copies are not generated)')
    p.add_argument('--rttr', default=os.path.join(REPO, 'third_party', 'rttr', 'data', 'RTTR'),
                   help='RTTR folder (gamedata/world/*.lua, sound.scs)')
    p.add_argument('--ini', default=os.path.join(REPO, 'data', 'free', MARKER), help='marker file of the data set')
    p.add_argument('--out', required=True, help='source tree to write (removed and rebuilt)')
    p.add_argument('--cache', help='staging folders of the jobs (default: <out>.cache)')
    p.add_argument('-j', '--jobs', type=int, default=os.cpu_count() or 1)
    p.add_argument('--force', action='store_true', help='rerun every job')
    p.add_argument('--stamp', help='file written after a successful build')
    p.add_argument('--report', action='store_true', help='only print the placeholder share per group of <out>')
    p.add_argument('--groups', help='with --report: exit code 1 if these groups (comma separated) have placeholders')
    args = p.parse_args()
    if args.report:
        return report(args)
    build(args)
    return 0


if __name__ == '__main__':
    sys.exit(main())
