#!/usr/bin/env python3.13
"""Derive an offline CycloneDX 1.6 XML inventory from the checked build records."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import quote
import uuid
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
NS = 'http://cyclonedx.org/schema/bom/1.6'
LOCK = 'a97c4ca87bf753e577ba146246770be0af4e74a653dfa1c56ccf08744077e6ba'
GROUPS = dict(sets=21, src=5, projects=6, tools=4, books=3, pkg=793, auth=3, audit=1)
PKGS = 'https://cdn.netbsd.org/pub/pkgsrc/packages/NetBSD/x86_64/11.0_2026Q4/All/'
RELEASE = 'https://cdn.netbsd.org/pub/NetBSD/NetBSD-11.1/'
GIT = dict(PATH='/usr/pkg/bin:/usr/bin:/bin', GIT_CONFIG_NOSYSTEM='1',
           GIT_CONFIG_GLOBAL='/dev/null', GIT_ALLOW_PROTOCOL='file',
           HOME='/nonexistent', LC_ALL='C', GIT_TERMINAL_PROMPT='0')


def require(test, message):
    if not test:
        raise ValueError(message)


def checksums(path):
    table = {}
    for line in path.read_text().splitlines():
        match = re.fullmatch(r'SHA256 \(([^()]+)\) = ([0-9a-f]{64})', line)
        require(match and match[1] not in table, f'invalid or duplicate checksum in {path.name}')
        table[match[1]] = match[2]
    return table


def rows(path, key):
    with path.open(encoding='utf-8') as f:
        items = list(csv.DictReader(f, delimiter='\t'))
    indexed = {r[key]: r for r in items}
    require(len(items) == len(indexed), f'duplicate record in {path.name}')
    return indexed


def check_metadata():
    for folder, file in [(ROOT, 'SHA256.inputs'), (ROOT/'review', 'SHA256'), (ROOT/'catalog', 'SHA256')]:
        for name, sha in checksums(folder/file).items():
            path = folder/name
            require(path.resolve().is_relative_to(folder) and not path.is_symlink(), 'invalid input path')
            with path.open('rb') as stream:
                require(hashlib.file_digest(stream, 'sha256').hexdigest() == sha, f'changed metadata {name}')
    seed = ROOT/'seed'
    require(hashlib.sha256((seed/'packages.sha256').read_bytes()).hexdigest() == LOCK, 'wrong package lock')
    rev = (ROOT/'REVISION').read_text().strip()
    require(re.fullmatch('[0-9a-f]{40}', rev), 'missing revision')
    head = subprocess.check_output(['git', 'bundle', 'list-heads', seed/'netbsd-cs.bundle', 'HEAD'], text=True, env=GIT)
    require(head.strip() == rev+' HEAD', 'source bundle mismatch')
    return rev, checksums(ROOT/'SHA256.raw')['netbsd-cs.img']


def element(parent, tag, value=None, **attrs):
    node = ET.SubElement(parent, tag, attrs)
    if value is not None:
        node.text = str(value)
    return node


def properties(parent, pairs):
    props = element(parent, 'properties')
    for key, value in sorted(pairs.items()):
        element(props, 'property', value, name='netbsd-cs:'+key)


def component(parent, ref, group, name, version, sha, details, description='', scope='required',
              kind='file', license_name='', link=None):
    item = element(parent, 'component', type=kind, **{'bom-ref': ref})
    element(item, 'group', group)
    element(item, 'name', name)
    if version:
        element(item, 'version', version)
    if description:
        element(item, 'description', description)
    element(item, 'scope', scope)
    element(element(item, 'hashes'), 'hash', sha, alg='SHA-256')
    if license_name and license_name != 'review required':
        # pkgsrc's terms are preserved verbatim, without guessing SPDX IDs.
        element(element(element(item, 'licenses'), 'license'), 'name', license_name)
    if link:
        reference = element(element(item, 'externalReferences'), 'reference', type=link[0])
        element(reference, 'url', link[1])
    properties(item, details)


def packages(document, cache, graph):
    inventory = rows(ROOT/'catalog/inventory.tsv', 'name')
    relations = rows(ROOT/'review/packages.tsv', 'package')
    locked = checksums(ROOT/'seed/packages.sha256')
    require(len(inventory) == len(locked) == 792 and inventory.keys() == relations.keys(), 'package count')
    warnings = defaultdict(list)
    for line in (ROOT/'catalog/advisories.txt').read_text().splitlines():
        match = re.fullmatch(r'Package (\S+) .* see (https?://\S+)', line)
        require(match and match[1] in inventory, 'unrecognized advisory record')
        warnings[match[1]].append(match[2])
    references = defaultdict(set)
    for name, entry in sorted(inventory.items()):
        key = 'pkg/'+name+'.tgz'
        sha = cache.pop(key)
        require(entry['sha256'] == sha == locked['All/'+name+'.tgz'], 'package hash mismatch '+name)
        require(len(warnings[name]) == int(entry['advisory_matches']), 'advisory count '+name)
        ref = 'pkgsrc:'+name
        rel = relations[name]
        profiles = entry['profiles'].split(',')
        data = {'input': key, 'pkgsrc-path': entry['pkgsrc'], 'profiles': entry['profiles'],
                'advisory-matches': entry['advisory_matches'], 'recorded-terms': entry['license'],
                'selected-by': rel['selected_directly_by_profiles'] or 'dependency'}
        for index, url in enumerate(sorted(set(warnings[name]))):
            cve = re.fullmatch('https://nvd.nist.gov/vuln/detail/(CVE-[0-9]+-[0-9]+)', url)
            if cve:
                references[cve[1]].add(ref)
            else:
                data['other-advisory-'+str(index)] = url
        stem, version = name.rsplit('-', 1)
        component(document, ref, 'pkgsrc', stem, version, sha, data, entry['description'],
                  'required' if 'foundation' in profiles else 'optional',
                  license_name=entry['license'], link=('distribution', PKGS+quote(name)+'.tgz'))
        graph[ref] = {'pkgsrc:'+s for s in rel['direct_dependencies'].split(',') if s}
        if rel['selected_directly_by_profiles']:
            graph['image'].add(ref)
    return references


def project_records(rev):
    # Read from the frozen bundle even if the development branch later changes.
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)/'project'
        subprocess.run(['git', 'clone', '-q', '--bare', '--template=', ROOT/'seed/netbsd-cs.bundle', repo],
                       check=True, env=GIT)
        return [subprocess.check_output(['git', '-C', repo, 'show', rev+':build/native/'+name],
                                         text=True, env=GIT).splitlines()
                for name in ('revisions.txt', 'components.txt')]


def remaining(document, cache, graph, rev):
    # Hashes describe input archives. Books and source projects can be filtered
    # or unpacked during assembly. The optional CLI's own notices are separate.
    revisions, components = project_records(rev)
    sources = {}
    for line in revisions:
        name, commit, sha = line.split()
        require(cache['projects/'+name+'.tar'] == sha, 'wrong project cache')
        sources[name] = commit
    require(len(components) == 4, 'component pins')
    for line in components:
        sha, tool = line.split()
        require(cache['tools/'+tool] == sha, 'wrong tool cache')
    owners = {'netbsd.mt7921u': 'mt7921u', 'netbsd.mt7921u-probe': 'mt7921u',
              'theseus-ccm': 'theseus-ccm', 'codex-media.tar.gz': 'codex-netbsd'}
    for key, sha in sorted(cache.items()):
        group, name = key.split('/')
        ref = 'input:'+key
        graph['image'].add(ref)
        graph[ref] = set()
        attrs = {'input': key, 'category': group}
        version, link, scope = '', None, 'required'
        if group in ('sets', 'src'):
            version = '11.1'
            path = 'amd64/binary/sets/' if group == 'sets' else 'source/sets/'
            link = ('distribution', RELEASE+path+name)
        elif group == 'projects':
            project = name.removesuffix('.tar')
            version = sources[project]
            owner = 'window-maker' if project == 'wmaker' else 'freecomputation'
            link = ('vcs', f'https://github.com/{owner}/{project}/commit/{version}')
            scope = 'optional'
        elif group == 'tools':
            project = owners[name]
            version = sources[project]
            graph[ref].add('input:projects/'+project+'.tar')
            if project == 'mt7921u':
                graph[ref].add('input:src/syssrc.tgz')
            scope = 'optional'
        elif group == 'books':
            scope = 'optional'
        elif group == 'pkg':
            require(name == 'pkg_summary.bz2' and
                    sha == '995a8b61d12226749c418ad3690b36845a84120c4fde7d55b1d956ebe464dbf4',
                    'wrong generated package summary')
            graph[ref] = {item for item in graph if item.startswith('pkgsrc:')}
            require(len(graph[ref]) == 792, 'missing summary input')
            version = '11.0_2026Q4-local'
            attrs['origin'] = 'Generated by pkg_info -X from 792 verified binary archives'
            link = ('vcs', f'https://github.com/freecomputation/netbsd-cs/blob/{rev}/build/native/package_index.py')
        elif group == 'audit':
            version = '2026-12-24'
        component(document, ref, group, name, version, sha, attrs, scope=scope, link=link)


def render():
    rev, sha = check_metadata()
    serial = uuid.uuid5(uuid.NAMESPACE_URL, 'urn:sha256:'+sha)
    root = ET.Element('bom', xmlns=NS, version='1', serialNumber=serial.urn)
    component(element(root, 'metadata'), 'image', 'Free Computation', 'NetBSD-CS', '11.1-'+rev, sha,
              {'architecture': 'amd64', 'revision': rev, 'package-lock': LOCK, 'advisory-date': '2026-12-24',
               'coverage': 'Raw installer and its 836 pinned cache inputs. Embedded subcomponents are outside this inventory.'},
              'Local BIOS development installer', kind='operating-system',
              link=('vcs', f'https://github.com/freecomputation/netbsd-cs/commit/{rev}'))
    cache = {k.removeprefix('cache/'): v for k, v in checksums(ROOT/'seed/SHA256').items() if k.startswith('cache/')}
    require(Counter(s.split('/')[0] for s in cache) == GROUPS, 'incomplete cache manifest')
    graph = {'image': set()}
    records = element(root, 'components')
    references = packages(records, cache, graph)
    remaining(records, cache, graph, rev)
    require(len(records) == 836 and len(graph) == 837, 'component count mismatch')
    reachable, queue = set(), ['image']
    while queue:
        ref = queue.pop()
        if ref not in reachable:
            reachable.add(ref)
            queue.extend(graph[ref])
    require(reachable == graph.keys(), 'unreachable component')
    dependencies = element(root, 'dependencies')
    for ref, targets in sorted(graph.items()):
        node = element(dependencies, 'dependency', ref=ref)
        for target in sorted(targets):
            element(node, 'dependency', ref=target)
    advisories = element(root, 'vulnerabilities')
    for cve, targets in sorted(references.items()):
        issue = element(advisories, 'vulnerability')
        element(issue, 'id', cve)
        source = element(issue, 'source')
        element(source, 'name', 'pkgsrc signed advisory snapshot, 2026-12-24')
        element(source, 'url', 'https://nvd.nist.gov/vuln/detail/'+cve)
        analysis = element(issue, 'analysis')
        element(analysis, 'state', 'in_triage')
        element(analysis, 'detail', 'Package version match only. Applicability to a particular installation requires review.')
        affects = element(issue, 'affects')
        for target in sorted(targets):
            element(element(affects, 'target'), 'ref', target)
    ET.indent(root)
    return ET.tostring(root, encoding='UTF-8', xml_declaration=True)+b'\n'


def validate(data):
    schema = ROOT/'schema'
    for key, sha in checksums(schema/'SHA256').items():
        require(hashlib.sha256((schema/key).read_bytes()).hexdigest() == sha, 'changed schema '+key)
    with tempfile.TemporaryDirectory() as t:
        folder = Path(t)
        original = (schema/'bom-1.6.xsd').read_bytes()
        link = b'schemaLocation="http://cyclonedx.org/schema/spdx"'
        require(original.count(link) == 1, 'unexpected schema imports')
        (folder/'bom.xsd').write_bytes(original.replace(link, b'schemaLocation="spdx.xsd"'))
        (folder/'spdx.xsd').write_bytes((schema/'spdx.xsd').read_bytes())
        subprocess.run(['xmllint', '--nonet', '--noout', '--schema', 'bom.xsd', '-'], input=data,
                       cwd=folder, env={'PATH': '/usr/pkg/bin:/usr/bin:/bin', 'XML_CATALOG_FILES': ''}, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--check', action='store_true', help='compare with an already generated file')
    parser.add_argument('--schema', action='store_true', help='also validate with local xmllint and the saved XSDs')
    args = parser.parse_args()
    os.umask(0o077)
    data = render()
    if args.schema:
        validate(data)
    if args.check:
        require(args.output.read_bytes() == data, 'bill of materials differs from checked build records')
    else:
        with args.output.open('xb') as out:
            out.write(data)
    print('836 components,', data.count(b'<vulnerability>'), 'CVE records. SHA256', hashlib.sha256(data).hexdigest())
