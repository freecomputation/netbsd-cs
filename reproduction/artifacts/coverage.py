#!/usr/pkg/bin/python3.13
"""Compare the original software plan with the frozen package inventory, without network access."""
import argparse
import csv
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
ORIGINAL = 'da25224a85c5b3d32e8cfbeb986af40ea8e44c0c'
ENV = dict(PATH='/usr/pkg/bin:/usr/bin:/bin', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null',
           GIT_ALLOW_PROTOCOL='file', HOME='/nonexistent', LC_ALL='C', GIT_TERMINAL_PROMPT='0')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def original_plan():
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)/'source'
        subprocess.run(['git', 'clone', '--bare', '--template=', '-q', ROOT/'seed/netbsd-cs.bundle', repo],
                       cwd=tmp, env=ENV, check=True)
        def original(name):
            return subprocess.check_output(['git', 'show', ORIGINAL+':packages/'+name+'.txt'],
                                           cwd=repo, env=ENV, text=True).splitlines()
        core = [('core', item) for line in original('core') if (item := line.partition('#')[0].strip())]
        optional = []
        for line in original('optional'):
            if line.startswith('# ') and ': ' in line and not line.startswith('# Candidate'):
                area, rest = line[2:].split(': ', 1)
                optional.extend((area, name) for name in rest.partition(' (')[0].strip('.').split(', '))
    require(len(core) == len(set(core)) == 29 and len(optional) == len(set(optional)) == 18,
            'original plan differs from the reviewed baseline')
    return core, optional


def report():
    def rows(file):
        return list(csv.DictReader((ROOT/file).read_text(encoding='utf-8').splitlines(), delimiter='\t'))
    core, optional = original_plan()
    inventory = rows('catalog/inventory.tsv')
    packages = {row['name'].rsplit('-', 1)[0]: row for row in inventory}
    require(len(packages) == len(inventory) == 792, 'missing or ambiguous package versions')
    require('SHA256 (./usr/bin/gcc) = ' in (ROOT/'base-reference/base.SHA256').read_text(), 'missing base GCC record')
    aliases = {'python': ['python313', 'python314'], 'gcc': ['NetBSD', 'gcc12'],
               'TeX Live packages': ['texlive-collection-basic', 'texlive-collection-latex']}
    output = io.StringIO()
    writer = csv.writer(output, delimiter='\t', lineterminator='\n')
    writer.writerow('source_list area request provided_by source profiles version_advisory_lines'.split())
    planned = set()
    def emit(origin, area, request, choice):
        row = packages[choice]
        if origin == 'planned core':
            require('workstation' in row['profiles'].split(','), 'missing core entry '+request)
        writer.writerow((origin, area, request, row['name'], row['pkgsrc'], row['profiles'], row['advisory_matches']))
    for origin, entries in [('planned core', core), ('planned option', optional)]:
        for area, request in entries:
            for choice in aliases.get(request, [request]):
                if choice == 'NetBSD':
                    writer.writerow((origin, area, request, '/usr/bin/gcc', 'NetBSD 11.1 compiler set', 'base', 'separate review'))
                else:
                    planned.add(choice)
                    emit(origin, area, request, choice)
    roots = {r['tool'].rsplit('-', 1)[0] for r in rows('review/roots.tsv')}
    extras = roots-planned
    require(len(roots) == 95 and len(extras) == 57, 'unexpected direct selections')
    for tool in sorted(extras):
        emit('additional selection', '', tool, tool)
    return output.getvalue()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='compare the saved table instead of printing TSV')
    args = parser.parse_args()
    os.umask(0o077)
    try:
        table = report()
        if args.check:
            require((ROOT/'validation/planned-software.tsv').read_bytes() == table.encode('utf-8'), 'software coverage table drift')
            print('All 29 original core requests and 18 options mapped. The 95 direct selections include 57 additional tools.')
        else:
            sys.stdout.write(table)
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit('Incomplete comparison. '+str(exc))
