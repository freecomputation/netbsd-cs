#!/usr/pkg/bin/python3.13
"""Collect the pkgsrc license text references and unresolved recipe evidence for manual review."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile

ROOT = Path(__file__).resolve().parent
SNAPSHOT = '3a12dea9fbe79b6f0e9abbfa3e43e3309331d586f66653543022835afa8b0eb6'
RULE = re.compile(r'^\s*(?:#\s*)?(LICENSE|LICENSE_FILE|RESTRICTED|NO_(?:SRC|BIN)_ON_(?:FTP|CDROM))\s*[+?:!]?=')


def require(test, error):
    if not test:
        raise ValueError(error)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def rows(path):
    with (ROOT/path).open(encoding='utf-8') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def table(path, header, entries):
    with path.open('x', encoding='utf-8') as out:
        writer = csv.writer(out, delimiter='\t', lineterminator='\n')
        writer.writerow(header.split())
        writer.writerows(entries)


def symbols(expr):
    return sorted(set(re.findall(r'[a-zA-Z0-9._+-]+', expr))-{'OR', 'AND'})


def collect():
    packages = {r['name']: r for r in rows('recipes/packages.tsv')}
    catalog = {r['name']: r for r in rows('catalog/inventory.tsv')}
    require(len(packages) == 792 and catalog.keys() == packages.keys(), 'wrong catalog or package evidence')
    texts, unresolved = defaultdict(list), set()
    for name, pkg in packages.items():
        expr = pkg['declared_license']
        require(catalog[name]['license'].strip() == (expr or 'review required'), 'different license entry for '+name)
        if expr:
            for token in symbols(expr):
                require(re.fullmatch(r'[a-z0-9][a-z0-9._+-]*', token), 'unexpected identifier')
                texts['licenses/'+token].append(name)
        else:
            unresolved.add(name)
    require(len(texts) == 40 and len(unresolved) == 33, 'unexpected declared terms')
    pins = {r['snapshot_path']: r['sha256'] for r in rows('recipes/license-index.tsv') if r['snapshot_path'] in texts}
    require(pins.keys() == texts.keys(), 'license identifier missing in pkgsrc')
    owners = defaultdict(set)
    updated = {}
    for row in rows('recipes/files.tsv'):
        path = row['file']
        leaf = PurePosixPath(path).name
        if not (leaf.startswith('Makefile') or leaf.endswith('.mk')):
            continue
        require(pins.setdefault(path, row['snapshot_sha256']) == row['snapshot_sha256'], 'conflicting recipe pins')
        require(row['verified_sha256'] == row['recorded_sha256'], 'incomplete recipe verification')
        if row['source'] == 'quarterly update':
            updated[path] = row['verified_sha256']
        owners[path].add(row['name'])
    snapshot = ROOT/'pkgsrc/pkgsrc-2026Q4.tar.xz'
    require(digest(snapshot) == SNAPSHOT, 'different pkgsrc archive')
    found, notes, data, conditions = set(), set(), {}, set()
    with tarfile.open(snapshot, 'r|xz', stream=True) as archive:
        for member in archive:
            path = member.name.removeprefix('./').removeprefix('pkgsrc/')
            if path not in pins:
                continue
            require(member.isfile() and path not in found and 0 < member.size < 8*1024**2, 'invalid member '+path)
            found.add(path)
            raw = archive.extractfile(member).read()
            require(hashlib.sha256(raw).hexdigest() == pins[path], 'changed snapshot member '+path)
            if path in texts:
                data[path] = raw
                continue
            if path in updated:
                f = ROOT/'pkgsrc/updates'/path
                require(f.resolve().is_relative_to(ROOT/'pkgsrc/updates') and not f.is_symlink(), 'unexpected link')
                raw = f.read_bytes()
                require(hashlib.sha256(raw).hexdigest() == updated[path], 'changed update')
            source = raw.decode('utf-8', 'replace').splitlines()
            for lineno, line in enumerate(source, 1):
                match = RULE.match(line)
                if not match:
                    continue
                for name in owners[path]:
                    if match[1] == 'RESTRICTED':
                        for number in range(max(1, lineno-12), min(len(source), lineno+6)+1):
                            excerpt = ' '.join(source[number-1].split())
                            conditions.add((name, path, number, excerpt))
                    if name in unresolved or not match[1].startswith('LICENSE'):
                        notes.add((name, path, lineno, 'comment' if line.lstrip().startswith('#') else 'assignment', ' '.join(line.split())))
    require(found == pins.keys(), 'missing recipe or license text')
    return catalog, packages, unresolved, texts, data, sorted(notes), sorted(conditions)


def write(out):
    catalog, packages, unresolved, texts, data, notes, conditions = collect()
    (out/'texts').mkdir(parents=True)
    index = []
    for path in sorted(texts):
        token = PurePosixPath(path).name
        local = 'texts/'+token+'.txt'
        (out/local).write_bytes(data[path])
        index.append((token, len(texts[path]), path, local, hashlib.sha256(data[path]).hexdigest()))
    table(out/'index.tsv', 'identifier package_versions snapshot_path local_file sha256', index)
    table(out/'declared.tsv', 'package expression referenced_identifiers',
          ((n, p['declared_license'], ','.join(symbols(p['declared_license']))) for n, p in sorted(packages.items()) if p['declared_license']))
    table(out/'recipe-notes.tsv', 'package recorded_file line kind source_excerpt', notes)
    table(out/'policy-context.tsv', 'package recorded_file line source_excerpt', conditions)
    notices = Counter(r['name'] for r in rows('recipes/license-files.tsv'))
    clues = Counter(row[0] for row in notes)
    table(out/'unresolved.tsv', 'package pkgsrc profiles recipe_notes possible_notices homepage',
          ((n, packages[n]['pkgsrc'], catalog[n]['profiles'], clues[n], notices[n], packages[n]['homepage']) for n in sorted(unresolved)))
    with (out/'SHA256').open('x') as f:
        for path in sorted(out.rglob('*')):
            if path.is_file() and path.name != 'SHA256':
                print(f'SHA256 ({path.relative_to(out)}) = {digest(path)}', file=f)
    print(len(texts), 'reference texts for', len(packages)-len(unresolved), 'package records with declared terms.')
    print(len(unresolved), 'undeclared records,', len(notes), 'recipe excerpts. Review all distribution terms manually.')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('output', type=Path, help='new private directory')
    args = cli.parse_args()
    if os.geteuid() == 0 or args.output.exists() or args.output.is_symlink():
        cli.error('run as a regular user with a new output path')
    os.umask(0o077)
    try:
        write(args.output)
    except (ValueError, OSError, KeyError, tarfile.TarError) as exc:
        sys.exit('Incomplete evidence. '+str(exc))
