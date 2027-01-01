"""Make a portable, script-free guide to a checked offline catalog or frozen seed."""
import argparse
import bz2
from collections import Counter, defaultdict
import csv
import hashlib
from html import escape
from pathlib import Path
import re
import shutil

ORDER = 'foundation languages extended workstation mathematics systems writing desktop'.split()
LOCK = 'a97c4ca87bf753e577ba146246770be0af4e74a653dfa1c56ccf08744077e6ba'
SUMMARY = '17d868b04e16b769d5129d3d9139d917184423339b275b683cc521f856fc432f'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def descriptions(src, index):
    path = src/'audit/pkg_summary.bz2'
    if not path.exists():
        path = src/'cache/pkg/pkg_summary.bz2'
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == SUMMARY, 'changed quarterly summary')
    about = {}
    for record in bz2.decompress(data).decode(errors='replace').split('\n\n'):
        fields = dict(line.split('=', 1) for line in record.splitlines()
                      if line.startswith(('PKGNAME=', 'PKGPATH=', 'COMMENT=')))
        name = fields.get('PKGNAME')
        if name not in index or fields.get('PKGPATH') != index[name]['pkgsrc']:
            continue
        require(name not in about, 'ambiguous package description')
        about[name] = ' '.join(fields['COMMENT'].split())
    require(about.keys() == index.keys() and all(about.values()), 'incomplete package descriptions')
    return about


def table(path, columns, records):
    with path.open('x', encoding='utf-8') as out:
        print(*columns.split(), sep='\t', file=out)
        for record in records:
            require(all(not re.search(r'[\x00-\x1f\x7f]', str(v)) for v in record), 'invalid table field')
            print(*record, sep='\t', file=out)


START = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>NetBSD-CS 11.1 · Offline software</title><style>
body{font:17px/1.5 system-ui,sans-serif;color:#172621;background:#faf9f4;margin:0}
main{max-width:74rem;padding:1.5rem;margin:auto}h1{font-size:2.4rem;line-height:1.15;margin:.5rem 0}
h2{margin:2rem 0 .4rem}p{max-width:52rem}a{color:#005b53;text-underline-offset:.17em}
code{color:#004b44;font-weight:bold}table{border-collapse:collapse;width:100%;font-size:95%;text-align:left}
td,th{padding:.45rem .65rem;border-bottom:1px solid #c2cdc4;vertical-align:top;overflow-wrap:anywhere}
th{background:#e5eee8}thead th{position:sticky;top:0}td:first-child{font-family:monospace}
strong{color:#913c19}nav{line-height:2}nav a{margin-right:1em}small{color:#415650}
section{overflow-x:auto}section table{min-width:36rem}td span{font-family:system-ui,sans-serif;color:#2e3533;font-size:94%}
tr:target{background:#fff0bb}a:focus{outline:2px solid #913c19}
@media print{main{padding:0}body{font-size:10pt}thead th{position:static}section{overflow:visible}nav{display:none}}
</style></head><body><main id="top"><small>FREE COMPUTATION &nbsp; / &nbsp; NetBSD-CS 11.1 amd64</small>
<h1>Offline software</h1>'''


def generate(src, out):
    rows = list(csv.DictReader((src/'packages.tsv').read_text().splitlines(), delimiter='\t'))
    index = {row['name']: row for row in rows}
    data = (src/'packages.sha256').read_bytes()
    require(hashlib.sha256(data).hexdigest() == LOCK, 'unexpected package lock')
    hashes = dict(re.findall(r'^SHA256 \(All/([^)]+)\.tgz\) = ([0-9a-f]{64})$', data.decode(), re.M))
    require(len(rows) == len(index) and hashes.keys() == index.keys(), 'inconsistent package inventory')
    about = descriptions(src, index)
    profiles, affected = {}, {}
    advisories, membership = defaultdict(set), defaultdict(list)
    for group in ORDER:
        names = (src/'profiles'/(group+'.list')).read_text().splitlines()
        members = set(names)
        require(members and members <= index.keys() and len(names) == len(members), 'bad package list')
        profiles[group], affected[group] = members, set()
        for name in names:
            membership[name].append(group)
        for line in (src/'profiles'/(group+'.audit')).read_text().splitlines():
            tag, name, _ = line.split(' ', 2)
            require(tag == 'Package' and name in members, 'unexpected advisory')
            affected[group].add(name)
            advisories[name].add(line)
    require(membership.keys() == index.keys(), 'missing profile assignment')
    clear = set().union(*(members for group, members in profiles.items() if not affected[group]))
    require(not clear.intersection(advisories), 'inconsistent advisory data')
    missing = {name for name, row in index.items() if row['license'] == 'review required'}
    terms = Counter(row['license'] for row in rows)
    out.mkdir(mode=0o700)
    for file in ('packages.tsv', 'packages.sha256'):
        shutil.copyfile(src/file, out/file)
    (out/'profiles').mkdir()
    for group in ORDER:
        for ext in ('.audit', '.list', '.sha256'):
            shutil.copyfile(src/'profiles'/(group+ext), out/'profiles'/(group+ext))
    table(out/'inventory.tsv', 'name pkgsrc profiles advisory_matches license archive_bytes installed_bytes sha256 description',
          ((n, index[n]['pkgsrc'], ','.join(membership[n]), len(advisories.get(n, ())), index[n]['license'],
            index[n]['archive_bytes'], index[n]['installed_bytes'], hashes[n], about[n]) for n in sorted(index)))
    table(out/'profiles.tsv', 'profile packages affected_versions archive_bytes installed_bytes missing_license_fields',
          ((g, len(m), len(affected[g]), sum(int(index[n]['archive_bytes']) for n in m),
            sum(int(index[n]['installed_bytes']) for n in m), len(missing & m)) for g, m in profiles.items()))
    table(out/'missing-license.tsv', 'name pkgsrc profiles',
          ((n, index[n]['pkgsrc'], ','.join(membership[n])) for n in sorted(missing)))
    table(out/'license-counts.tsv', 'recorded_terms packages', sorted(terms.items()))
    (out/'advisories.txt').write_text(''.join(s+'\n' for n in sorted(advisories) for s in sorted(advisories[n])))
    (out/'profiles-without-matches.txt').write_text(''.join(n+'\n' for n in sorted(clear)))
    with (out/'index.html').open('x', encoding='utf-8') as page:
        def emit(text):
            print(text, file=page)
        emit(START)
        emit(f'<p>{len(rows)} package versions in eight profiles. The initial foundation installs {len(profiles["foundation"])}. '
             f'The {len(clear)} distinct versions in profiles without matches were checked against the signed 24 December 2026 advisory snapshot.</p>')
        emit(f'<p><strong>{len(advisories)} optional versions have advisory matches.</strong> Check current advisories before installing. '
             f'The index lacks license fields for {len(missing)} packages. Review all terms before redistribution.</p>')
        emit('<nav><a href="#packages">Package list</a><a href="#review">Versions to review</a><a href="inventory.tsv">TSV inventory</a>'
             '<a href="advisories.txt">Advisories</a><a href="missing-license.tsv">Missing license fields</a></nav>')
        emit('<h2>Choose a profile</h2><p>Search this page with your browser’s Find command or run '
             '<code>csupdate offline guide graph</code> at the terminal. Select a profile to see its package list. '
             'Review it with <code>csupdate offline show NAME</code>. Profiles overlap. Installed sizes are estimates.</p>')
        emit('<section><table><thead><tr><th>Profile</th><th>Versions</th><th>Affected</th><th>Installed MiB</th></tr></thead><tbody>')
        for g, members in profiles.items():
            a = len(affected[g])
            size = sum(int(index[n]['installed_bytes']) for n in members)/(1024**2)
            warn = f'<a href="profiles/{g}.audit"><strong>{a}</strong></a>' if a else '0'
            emit(f'<tr><td><a href="profiles/{g}.list">{g}</a></td><td>{len(members)}</td><td>{warn}</td><td>{size:,.1f}</td></tr>')
        emit('</tbody></table></section>')
        for section, heading, keys in [('review', 'Versions to review', advisories), ('packages', 'All package versions', index)]:
            emit(f'<h2 id="{section}">{heading}</h2><a href="#top">Back to overview</a>')
            emit('<section><table><thead><tr><th>Package, description and path</th><th>Profiles</th><th>Advisory matches</th><th>Declared terms</th></tr></thead><tbody>')
            for name in sorted(keys, key=lambda k: (k.lower(), k)):
                row, a = index[name], len(advisories.get(name, ()))
                label = f'<strong>{a}</strong>' if a else '0'
                emit('<tr><td>'+escape(name)+'<br><span>'+escape(about[name])+'</span><br><small>'+escape(row['pkgsrc'])+
                     '</small></td><td>'+', '.join(membership[name])+'</td><td>'+label+'</td><td>'+escape(row['license'])+'</td></tr>')
            emit('</tbody></table></section>')
        emit('<p><a href="#top">Back to overview</a></p></main></body></html>')
    with (out/'SHA256').open('x') as file:
        for path in sorted(out.rglob('*')):
            if path.is_file() and path.name != 'SHA256':
                print(f'SHA256 ({path.relative_to(out)}) = {hashlib.sha256(path.read_bytes()).hexdigest()}', file=file)
    print(f'{len(rows)} versions, {len(clear)} in profiles without matches, {len(advisories)} with matches, {len(missing)} missing license fields')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input', type=Path, help='offline staging directory or frozen seed')
    cli.add_argument('output', type=Path, help='new directory')
    args = cli.parse_args()
    generate(args.input.resolve(strict=True), args.output)
