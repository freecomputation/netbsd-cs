#!/usr/bin/env python3.13
"""Explain which optional tools pull in each flagged package. No network or package changes."""
import argparse, bz2, csv, hashlib, re
from collections import defaultdict, deque
from pathlib import Path

cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument('source',type=Path,help='NetBSD-CS checkout or offline/dist')
cli.add_argument('cache',type=Path,help='verified cache, e.g. seed/cache')
cli.add_argument('output',type=Path,help='new directory')
a=cli.parse_args(); base=Path(__file__).resolve().parent/'catalog'

def require(ok,msg):
    if not ok:raise SystemExit(msg)

def read_pinned(path,sha):
    data=path.read_bytes();require(hashlib.sha256(data).hexdigest()==sha,'Incorrect digest for '+str(path));return data

summary=read_pinned(a.cache/'pkg/pkg_summary.bz2','995a8b61d12226749c418ad3690b36845a84120c4fde7d55b1d956ebe464dbf4')
lock=read_pinned(base/'packages.sha256',(a.source/'build/native/pkgsrc.sha256').read_text().strip()).decode()
hashes=dict(re.findall(r'SHA256 \(All/([^)]+)\.tgz\) = ([0-9a-f]{64})',lock))
rows={r['name']:r for r in csv.DictReader((base/'inventory.tsv').read_text().splitlines(),delimiter='\t')}
require({k:r['sha256'] for k,r in rows.items()}==hashes,'Inventory hashes disagree with the package lock')
by_stem={k.rsplit('-',1)[0]:k for k in rows};require(len(by_stem)==len(rows),'Duplicate package stems')
warned={n for n,r in rows.items() if int(r['advisory_matches'])}
unknown={n for n,r in rows.items() if r['license']=='review required'}
members=defaultdict(set); required={}; descriptions={}
for n,row in rows.items():
    for profile in row['profiles'].split(','):members[profile].add(n)
for record in bz2.decompress(summary).decode(errors='replace').split('\n\n'):
    fields=defaultdict(list)
    for line in record.splitlines():
        key,_,value=line.partition('=');fields[key].append(value)
    n=fields.get('PKGNAME',[''])[0]
    if n not in rows or fields['PKGPATH']!=[rows[n]['pkgsrc']]:continue
    require(n not in required,'Duplicate package '+n)
    required[n]=sorted({by_stem[re.split(r'[<>=]|-(?=\[|[0-9*])',p,maxsplit=1)[0]] for p in fields['DEPENDS']})
    descriptions[n]=' '.join(' '.join(fields['COMMENT']).split())
require(set(required)==set(rows),'Incomplete package data')

def tokens(path):
    for line in (a.source/'packages'/path).read_text().splitlines():
        words=line.partition('#')[0].split()
        if words:yield words
roots={profile:tools for profile,*tools in tokens('profiles.txt')}
roots['foundation']=[n for n, in tokens('foundation.txt')]
roots['workstation'].extend(n for n, in tokens('core.txt'))
require(set(roots)==set(members),'Profile set mismatch')

def paths(root):
    seen={root:[root]};queue=deque([root])
    while queue:
        parent=queue.popleft()
        for child in required[parent]:
            if child in seen:continue
            seen[child]=[*seen[parent],child];queue.append(child)
    return seen

reports=[]; chains=[]; toolsets=defaultdict(set); tools=defaultdict(set);addition=set();covered=set()
for p in sorted(roots):
    union=set()
    for stem in sorted(set(roots[p]),key=str.lower):
        n=by_stem[stem];links=paths(n);union.update(links);tools[n].add(p)
        flags=warned.intersection(links);unlicensed=unknown.intersection(links)
        reports.append([p,n,len(links),len(flags),len(unlicensed),sum(int(rows[k]['installed_bytes']) for k in links),descriptions[n]])
        for k in links:toolsets[k].add(n)
        for k in sorted(flags|unlicensed):
            chains.append([p,n,k,rows[k]['advisory_matches'],int(k in unknown),' -> '.join(links[k])])
        if not flags:addition.update(links)
    require(union==members[p],'Dependency closure disagrees for '+p)
    if not union.intersection(warned):covered.update(union)
require(set(toolsets)==set(rows) and not addition.intersection(warned),'Unexpected dependency data')
require({r[2] for r in chains}==warned|unknown,'Review coverage mismatch')
out=a.output;out.mkdir(mode=0o700)
def save(file,columns,data):
    with (out/file).open('x',encoding='utf-8') as f:
        print(columns,file=f)
        for line in data:
            row=list(map(str,line));require(not any('\t' in x or '\n' in x for x in row),file); print(*row,sep='\t',file=f)
save('roots.tsv','profile\ttool\tclosure_size\taffected_versions\tlicense_gaps\tinstalled_bytes\tdescription',reports)
save('paths.tsv','profile\ttool\tpackage\tadvisory_matches\tmissing_license\tshortest_path',chains)
save('packages.tsv','package\tdescription\tselected_directly_by_profiles\tadvisory_matches\tdeclared_license\tdirect_dependencies\trequired_by_tools',([n,descriptions[n],','.join(sorted(tools.get(n,()))),rows[n]['advisory_matches'],rows[n]['license'],','.join(required[n]),','.join(sorted(toolsets[n]))] for n in sorted(rows)))
save('additional.tsv','tool\tadditional_packages\tlicense_gaps_in_closure\tdescription',([n,len(set(paths(n))-covered),len(unknown.intersection(paths(n))),descriptions[n]] for n in sorted(set(tools).intersection(addition)-covered)))
with (out/'SHA256').open('x') as f:
    for path in sorted(out.glob('*.tsv')):print('SHA256 ('+path.name+') = '+hashlib.sha256(path.read_bytes()).hexdigest(),file=f)
print(len(rows),'packages,',len(tools),'distinct selected tools,',len(warned),'package versions with advisories,',len(unknown),'with missing license metadata.')
print('Zero-match profile union',len(covered),'packages. All individually zero-match closures cover',len(addition),'packages.')
