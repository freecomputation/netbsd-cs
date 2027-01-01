#!/usr/bin/env python3.13
"""Make a NetBSD 11.1 amd64 release manifest or compare it to the development host, read-only."""
import argparse, collections, hashlib, os, re, stat, tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SETS = 'base base32 comp games gpufw man manhtml misc modules rescue tests text xbase xcomp xfont xserver'.split()
PREFIXES = {'bin', 'lib', 'libexec', 'rescue', 'sbin', 'stand', 'usr'}

def require(ok, message):
    if not ok:raise SystemExit(message)

def digest(file, algorithm='sha256'):
    with file.open('rb') as f:return hashlib.file_digest(f,algorithm).hexdigest()

def manifest(dest):
    src=ROOT/'seed/cache/sets'
    index=src/'SHA512'
    require(digest(index)=='a09150f720f6b3bd618ef95cc18fdaa1055dba00bd75158d8cab3cb3ba8a1953','Unexpected set index')
    pins=dict(re.findall(r'^SHA512 \(([^)]+)\) = ([a-f0-9]{128})$',index.read_text(),re.M))
    data={}; owners={}; sources={}
    for name in SETS+['kern-GENERIC']:
        archive=src/(name+'.tar.xz')
        require(not archive.is_symlink() and archive.is_file() and digest(archive,'sha512')==pins[archive.name],'Unexpected release archive '+name)
        wanted='./netbsd' if name=='kern-GENERIC' else './etc/mtree/set.'+name
        with tarfile.open(archive,'r|xz',stream=True) as members:
            for m in members:
                if m.name!=wanted:continue
                require(m.isfile() and m.size<=64*1024**2,'Unexpected entry '+wanted)
                blob=members.extractfile(m).read();break
            else:raise SystemExit('Missing release record '+name)
        sources[wanted]=hashlib.sha256(blob).hexdigest()
        if name=='kern-GENERIC':continue
        count=0
        for line in blob.decode().splitlines():
            if ' type=file ' not in line or ' sha256=' not in line:continue
            fields=line.split();filename=re.sub(r'\\([0-7]{3})',lambda m:chr(int(m[1],8)),fields[0])
            path=Path(filename)
            require(filename.startswith('./') and not path.is_absolute() and '..' not in path.parts and not any(c in filename for c in '\n\r\t\\()'),'Unexpected path '+filename)
            if path.parts[0] not in PREFIXES or path.parts[:2] in (('usr','local'),('usr','pkg')):continue
            info=dict(x.split('=',1) for x in fields[1:] if '=' in x); sha=info['sha256']
            require(re.fullmatch('[a-f0-9]{64}',sha) and data.get(filename,sha)==sha,'Unexpected digest for '+filename)
            data[filename]=sha;owners[filename]=name;count+=1
        print(name,count,flush=True)
    require(len(data)>40000,'Incomplete release file list')
    dest.mkdir(mode=0o700)
    for file,table in [('base.SHA256',data),('sets.SHA256',sources)]:
        with (dest/file).open('x') as f:
            for path,sha in sorted(table.items()):print('SHA256 ('+path+') = '+sha,file=f)
    with (dest/'groups.tsv').open('x') as f:
        print('set\tfile',file=f)
        for path in sorted(data):print(owners[path],path,sep='\t',file=f)
    with (dest/'SHA256').open('x') as f:
        for file in ['base.SHA256','sets.SHA256','groups.tsv']:print('SHA256 ('+file+') = '+digest(dest/file),file=f)
    print(len(data),'static files and',len(sources),'reference entries')

def compare(root):
    require(os.uname()[:1]==('NetBSD',) and os.uname().release=='11.1' and os.uname().machine=='amd64','Expected NetBSD 11.1 amd64')
    results=collections.Counter();seen=set();access=[];total=0
    for line in (root/'base.SHA256').read_text().splitlines():
        m=re.fullmatch(r'SHA256 \(\./([^()]+)\) = ([a-f0-9]{64})',line);require(m,'Unexpected manifest line')
        rel=Path(m[1]);require(rel.parts and rel.parts[0] in PREFIXES and '..' not in rel.parts and rel not in seen and rel.parts[:2] not in (('usr','local'),('usr','pkg')),'Unexpected path')
        seen.add(rel);p=Path('/')/rel
        try:
            info=p.lstat()
            if not stat.S_ISREG(info.st_mode) or p.resolve()!=p:outcome='unexpected type or path'
            else:
                total+=info.st_size
                outcome='matches' if digest(p)==m[2] else 'differs'
        except FileNotFoundError:outcome='missing'
        except PermissionError:outcome='restricted'
        except OSError:outcome='read error'
        results[outcome]+=1
        if outcome!='matches':access.append((outcome,str(p)))
    require(len(seen)>40000,'Incomplete manifest')
    for item in sorted(access):print(*item,sep='\t')
    print('Compared',len(seen),'official static file paths.',dict(sorted(results.items())))
    print('The running kernel, mutable settings, accounts and extra files are outside this check.')
    return int(any(k!='matches' for k in results))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    options=parser.add_mutually_exclusive_group(required=True)
    options.add_argument('--manifest',type=Path,help='write a fresh directory from the verified seed')
    options.add_argument('--host',type=Path,help='read the trusted manifest directory and compare static files')
    args=parser.parse_args();os.umask(0o077)
    require(os.geteuid()!=0,'Use an ordinary user account')
    if args.manifest:manifest(args.manifest)
    else:raise SystemExit(compare(args.host))
