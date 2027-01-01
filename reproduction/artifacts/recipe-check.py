#!/usr/bin/env python3.13
"""Compare recorded pkgsrc build file digests to a local source snapshot. No extraction or package installation."""
from pathlib import Path
import argparse, collections, csv, hashlib, os, posixpath, re, tarfile, time

ROOT=Path(__file__).resolve().parent
LOCK='a97c4ca87bf753e577ba146246770be0af4e74a653dfa1c56ccf08744077e6ba'

def check(condition,message):
    if not condition:raise SystemExit(message)

def digest(path, limit=0):
    check(path.is_file() and not path.is_symlink(),'Expected regular file '+str(path))
    with path.open('rb') as f:
        if not limit:return hashlib.file_digest(f,'sha256').hexdigest()
        sha=hashlib.sha256();start=time.monotonic();total=0
        while data:=f.read(1024**2):
            total+=len(data);sha.update(data)
            delay=start+total/(limit*1024**2)-time.monotonic()
            if delay>0:time.sleep(delay)
        return sha.hexdigest()

def headers(filename):
    data={}
    with tarfile.open(filename,'r|*',stream=True) as tgz:
        for member in tgz:
            if not member.name.startswith('+'):break
            check(member.isfile() and member.name not in data and member.size<16777216,'Unexpected metadata in '+filename.name)
            if member.name in ('+BUILD_VERSION','+BUILD_INFO','+CONTENTS'):data[member.name]=tgz.extractfile(member).read().decode('utf-8','replace')
            else:data[member.name]=''
    return data

def clean(string):
    return ' '.join(string.split())

def write_table(file,fields,rows):
    with file.open('x',encoding='utf-8') as fp:
        print(*fields,sep='\t',file=fp)
        for row in rows:
            values=[str(v) for v in row]
            check(len(values)==len(fields) and not any('\t' in v or '\n' in v for v in values),'Invalid table row')
            print(*values,sep='\t',file=fp)

def metadata(seed,limit=0):
    lock=seed/'packages.sha256'
    check(digest(lock)==LOCK,'Review the new package lock before continuing.')
    packages=dict(re.findall(r'^SHA256 \(All/([^)]+)\.tgz\) = ([0-9a-f]{64})$',lock.read_text(),re.M))
    check(len(packages)==792,'Unexpected package count')
    rows={r['name']:r for r in csv.DictReader((seed/'packages.tsv').read_text().splitlines(),delimiter='\t')}
    check(packages.keys()==rows.keys(),'Package listing disagrees with lock')
    evidence=[]; records=[]; expected=collections.defaultdict(dict)
    for i,(name,sha) in enumerate(sorted(packages.items()),1):
        archive=seed/'cache/pkg'/(name+'.tgz')
        check(digest(archive,limit)==sha,'Package mismatch '+name)
        fields=headers(archive)
        facts=dict(s.split('=',1) for s in fields['+BUILD_INFO'].splitlines() if '=' in s)
        contents=fields['+CONTENTS'].splitlines(); path=rows[name]['pkgsrc']
        check('@name '+name in contents and facts['PKGPATH']==path,'Wrong identity in '+name)
        for line in fields.get('+BUILD_VERSION','').splitlines():
            file,sep,value=line.rpartition(': '); file=posixpath.normpath(file)
            check(sep and not file.startswith(('/','../')) and file not in ('..','.') and re.fullmatch(r'[a-f0-9]{64}',value),'Review nonstandard recipe record '+name+' '+line[:140])
            check(expected[name].get(file,value)==value,'Conflicting build data '+name+' '+file)
            expected[name][file]=value
        for filename in contents:
            if filename.startswith(('@','/')):continue
            if re.match(r'(?i)^(copying|licen[sc]e|copyright|notice)([-._].*)?$',posixpath.basename(filename)):
                evidence.append((name,clean(filename)))
        license_id=clean(facts.get('LICENSE',''))
        check((facts.get('LICENSE','') or 'review required')==rows[name]['license'],'License record differs '+name)
        records.append((name,path,clean(facts.get('BUILD_DATE','')),clean(facts.get('PKG_OPTIONS','')),license_id,clean(facts.get('HOMEPAGE','')),int('+INSTALL' in fields),int('+DEINSTALL' in fields),len(expected[name])))
        if i%100==0:print('Verified archives',i,flush=True)
    return expected,evidence,records

def compare(tree,expected):
    wanted=set().union(*(s.keys() for s in expected.values()))
    observed={}; terms=[]
    with tarfile.open(tree,'r|xz',stream=True) as src:
        for member in src:
            if not member.isfile():continue
            path=member.name.removeprefix('./').removeprefix('pkgsrc/')
            if path not in wanted and not path.startswith('licenses/'):continue
            check(path not in observed and member.size<32*1024*1024,'Unexpected source entry '+path)
            raw=src.extractfile(member).read()
            observed[path]=hashlib.sha256(raw).hexdigest()
            if path.startswith('licenses/'):terms.append((path,observed[path]))
    check(bool(observed),'Unexpected pkgsrc source layout')
    supplement=tree.parent/'updates'
    patches={}
    for path in supplement.rglob('*'):
        check(not path.is_symlink(),'Unexpected link in the recipe updates')
        if path.is_file():
            name=path.relative_to(supplement).as_posix()
            check(name in wanted and name in observed,'Unexpected update '+name)
            patches[name]=digest(path)
    check(set(patches)=={'devel/glib2/'+n for n in ('Makefile','Makefile.common','PLIST','distinfo')},
          'Expected the four matching December 29 GLib build files')
    details=[];counts=collections.Counter();covered=0;used=set()
    for name,files in sorted(expected.items()):
        if files and all(patches.get(k,observed.get(k))==v for k,v in files.items()):covered+=1
        for file,pin in sorted(files.items()):
            effective=patches.get(file,observed.get(file))
            check(effective==pin,'Unmatched build record '+name+' '+file)
            state='snapshot' if observed[file]==pin else 'quarterly update'
            if state=='quarterly update':used.add(file)
            counts[state]+=1;details.append((name,file,pin,observed[file],effective,state))
    check(used==patches.keys() and covered==len(expected),'Incomplete build record coverage')
    return details,sorted(terms),counts,covered

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('output',type=Path,help='fresh private report directory')
    cli.add_argument('--rate',type=int,default=0,help='limit package hashing to this many MiB/s, 0 for unlimited')
    args=cli.parse_args();out=args.output
    if args.rate<0:cli.error('rate must be nonnegative')
    check(os.geteuid()!=0 and not out.exists() and not out.is_symlink(),'Run as a regular user with a fresh output path.')
    os.umask(0o077)
    src=ROOT/'pkgsrc/pkgsrc-2026Q4.tar.xz'
    check(digest(src)=='3a12dea9fbe79b6f0e9abbfa3e43e3309331d586f66653543022835afa8b0eb6','Unexpected pkgsrc archive')
    expected,evidence,records=metadata(ROOT/'seed',args.rate)
    details,terms,counts,covered=compare(src,expected)
    out.mkdir(mode=0o700)
    write_table(out/'packages.tsv',('name','pkgsrc','built_utc','options','declared_license','homepage','install_script','deinstall_script','recorded_files'),records)
    columns=('name','file','recorded_sha256','snapshot_sha256','verified_sha256','source')
    write_table(out/'files.tsv',columns,details)
    write_table(out/'differences.tsv',columns,(r for r in details if r[-1]!='snapshot'))
    write_table(out/'license-files.tsv',('name','possible_installed_notice'),sorted(evidence))
    write_table(out/'license-index.tsv',('snapshot_path','sha256'),terms)
    print(len(records),'archives,',len(details),'recorded files,',dict(counts),flush=True)
    print(covered,'of',len(records),'packages have at least one build record and match every recorded digest.')
    print(len(terms),'license files in pkgsrc and',len(evidence),'possible notices in installed file lists.')
    with (out/'SHA256').open('x') as fp:
        for p in sorted(out.glob('*.tsv')):print(f'SHA256 ({p.name}) = {digest(p)}',file=fp)
