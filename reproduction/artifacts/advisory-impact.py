#!/usr/pkg/bin/python3.13
"""Summarize the reach of the signed snapshot across the direct software selections. Read-only."""
from collections import Counter, defaultdict
import bz2
import csv
from hashlib import sha256
from pathlib import Path
import re
import runpy
import sys

ROOT = Path(__file__).resolve().parent
PINS = {
    'review/roots.tsv':'574c298ec9721832d378827be7f467439289a39ec491e94a39861d60539d1725',
    'review/paths.tsv':'d4e2040bcac4c9f9b2d05c006a6fc566f1882958cd6d36ce914d72b03572b49d',
    'catalog/inventory.tsv':'ab0d1f8064a8160d312d3853a5919eacddc9c97048b3b2d4efb167ad0d76d1b5',
    'catalog/advisories.txt':'480fdb11878c4cb819bb4d4a90f21759ebb11404d2d9db716a7e8b8aecdc700a',
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(name):
    file = ROOT/name
    require(file.is_file() and not file.is_symlink(), 'Expected regular file '+name)
    raw = file.read_bytes()
    require(sha256(raw).hexdigest()==PINS[name], 'Check changed input '+name)
    return raw.decode('utf-8').splitlines()


def rows(name):
    return csv.DictReader(read(name), delimiter='\t')


def report():
    packages = {r['name']:r for r in rows('catalog/inventory.tsv')}
    counts = Counter(line.split()[1] for line in read('catalog/advisories.txt'))
    require(len(packages)==792 and len(counts)==31 and sum(counts.values())==201, 'Unexpected audit scope')
    require(all(int(row['advisory_matches'])==counts[name] for name,row in packages.items()), 'Different advisory counts')
    roots = {(r['profile'],r['tool']):int(r['affected_versions']) for r in rows('review/roots.tsv')}
    matched, affected = defaultdict(set), defaultdict(set)
    selections = {name for _,name in roots}
    require(len(selections)==95, 'Unexpected direct selection')
    for row in rows('review/paths.tsv'):
        profile, tool, dep = (row[k] for k in ('profile','tool','package'))
        require((profile,tool) in roots and counts[dep]==int(row['advisory_matches']), 'Unexpected dependency')
        if not counts[dep]:
            continue
        chain = row['shortest_path'].split(' -> ')
        require(chain[0]==tool and chain[-1]==dep and profile in packages[dep]['profiles'].split(','), 'Inconsistent dependency path')
        matched[tool].add(dep)
        affected[dep].add(tool)
    require(affected.keys()==counts.keys(), 'Some flagged versions lack a path to a chosen tool')
    require(all(len(matched[name])==n for (_,name),n in roots.items()), 'Advisory reach disagrees with the profile totals')
    q = runpy.run_path(str(ROOT/'quarterly.py'))
    index = q['records'](bz2.decompress(q['pinned'](ROOT/'quarterly/SHA512.bz2', q['INDEX'])), 512)
    candidates = defaultdict(set)
    for file in index:
        if file.endswith('.tgz'):
            stem = file[:-4].rsplit('-',1)[0]
            candidates[stem].add(file[:-4])
    result = ['\t'.join(('package','matches','profiles','direct_choice','affected_choices','only_match_for','all_choices','other_same_stem_in_index'))]
    sole = 0
    for dep in sorted(affected,key=lambda k:(-len(affected[k]),k)):
        choices = affected[dep]
        single = sorted(k for k in choices if matched[k]=={dep})
        sole += len(single)
        versions = candidates[dep.rsplit('-',1)[0]]
        require(dep in versions, 'Missing quarterly version '+dep)
        result.append('\t'.join((dep,str(counts[dep]),packages[dep]['profiles'], 'yes' if dep in selections else 'no',
                                 str(len(choices)), ','.join(single), ','.join(sorted(choices)), ','.join(sorted(versions-{dep})))))
    return '\n'.join(result)+'\n', len([k for k in selections if matched[k]]), sole


if __name__=='__main__':
    try:
        require(sys.argv[1:] in ([],['--check']), 'Usage: python3.13 -IBS advisory-impact.py [--check]')
        output, count, one = report()
        if len(sys.argv)==1:
            sys.stdout.write(output)
        else:
            require(output.encode()==(ROOT/'validation/advisory-impact.tsv').read_bytes(), 'Different impact table')
            print(f'{count} direct choices include at least one flagged version in their dependency tree. {one} include just one.')
    except (OSError, ValueError, KeyError) as exc:
        sys.exit('Impact review stopped. '+str(exc))
