#!/usr/pkg/bin/python3.13
"""Read-only comparison of a NetBSD 11.1 amd64 installation with saved pkgsrc archives."""
from collections import Counter
from pathlib import Path, PurePosixPath
import argparse
import bz2
import contextlib
import hashlib
import os
import re
import stat
import subprocess
import sys
import tarfile
import time

INDEX = '2300883e1df9a8e20c3c6e73b672de0e0942defb2ba2e92d2cc96d762bc78492'
OLDER_INDEX = '138a4e3b7a62f6e31ab6b30bf4516631e5945047840fa5a6a872645644838baf'
STATIC = {'bin','gcc12','gcc14','gnu','include','info','lib','libdata','libexec','man','sbin','share'}
HEADER = 'package\tfile_type\tmode\tbytes\tsha256\tpath\n'
METADATA = ('+BUILD_INFO','+BUILD_VERSION','+CONTENTS')
BUILD_HEADER = 'package\tquarter\tbuild_utc\tarchive_sha512\tbuild_info_sha256\tbuild_version_sha256\tcontents_sha256\n'
D_FLAGS = os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW


def require(ok, message):
    if not ok:
        raise ValueError(message)


class Budget:
    def __init__(self, rate):
        self.rate = rate*1024**2
        self.used = 0
        self.started = time.monotonic()

    def charge(self, count):
        if not self.rate:
            return
        self.used += count
        delay = self.started + self.used/self.rate - time.monotonic()
        if delay>0.02:
            time.sleep(delay)


def read_pin(path, pin, limit):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size < limit, 'Expected regular file '+path.name)
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==pin, 'Changed reference '+path.name)
    return raw


def digest(stream, throttle, method='sha256'):
    h = hashlib.new(method)
    while chunk:=stream.read(1024**2):
        h.update(chunk)
        throttle.charge(len(chunk))
    return h.hexdigest()


def safe(name):
    rel = PurePosixPath(name)
    require(rel.parts and not rel.is_absolute() and '..' not in rel.parts and str(rel)==name and
            not re.search(r'[\x00-\x1f\x7f]',name), 'Unexpected archive path')
    return rel


def quarterly(path,digest,count):
    index = bz2.decompress(read_pin(path,digest,2**22))
    pins = {}
    for name, value in re.findall(rb'^SHA512 \(All/([A-Za-z0-9+._-]+)\.tgz\) = ([a-f0-9]{128})$',index,re.M):
        key = name.decode('ascii')
        require(key not in pins, 'Duplicate upstream package entry')
        pins[key]=value.decode('ascii')
    require(len(pins)==count,'Incomplete upstream index')
    return pins


def selections(args, names):
    pins=quarterly(args.index,INDEX,29826)
    older=quarterly(args.previous/'SHA512.bz2',OLDER_INDEX,27426) if args.previous else {}
    for name in names:
        filename=name+'.tgz'
        if args.previous and os.path.lexists(args.previous/filename):
            yield name,args.previous/filename,older[name],'2026Q3'
            continue
        paths=[base/filename for base in args.archives if os.path.lexists(base/filename)]
        require(len(paths)==1, 'Expected exactly one current archive for '+name)
        yield name,paths[0],pins[name],'2026Q4'


def archive_files(path, pin, read_budget, builds, quarter):
    name=path.stem
    require(path.is_file() and not path.is_symlink(), 'Expected package archive '+name)
    records, metadata, hard = {}, {}, {}
    with path.open('rb') as source:
        require(digest(source,read_budget,'sha512')==pin,'Different archive for '+name)
        source.seek(0)
        # Read data with tarfile only. No extraction, package hooks or symlink traversal.
        with tarfile.open(fileobj=source,mode='r:*',stream=True) as archive:
            for entry in archive:
                key=entry.name
                if key in METADATA:
                    require(key not in metadata and entry.isfile() and entry.size<2**25, 'Unexpected metadata '+name)
                    metadata[key]=archive.extractfile(entry).read()
                if key.startswith('+') or entry.isdir():
                    continue
                rel=safe(key)
                if rel.parts[0] not in STATIC:
                    continue
                require(len(rel.parts)>1 and key not in records and key not in hard, 'Duplicate or invalid entry '+key)
                if entry.isreg():
                    records[key]=('file',format(entry.mode & 0o7777,'04o'),str(entry.size),
                                  digest(archive.extractfile(entry),read_budget))
                elif entry.issym():
                    text=os.fsencode(entry.linkname)
                    records[key]=('symlink','-',str(len(text)),hashlib.sha256(text).hexdigest())
                elif entry.islnk():
                    hard[key]=str(safe(entry.linkname))
                else:
                    raise ValueError('Special archive entry '+key)
    contents=metadata['+CONTENTS'].decode('utf-8','replace').splitlines()
    require(contents and contents[0]=='@cwd /usr/pkg' and '@name '+name in contents, 'Unexpected prefix or identity '+name)
    if builds is not None:
        dates=re.findall(rb'^BUILD_DATE=([0-9-]{10} [0-9:]{8} \+0000)$',metadata['+BUILD_INFO'],re.M)
        require(len(dates)==1,'Missing build date '+name)
        fields=[name,quarter,dates[0].decode('ascii'),pin]
        fields.extend(hashlib.sha256(metadata[key]).hexdigest() for key in METADATA)
        builds.append('\t'.join(fields)+'\n')
    for key, target in hard.items():
        require(target in records and records[target][0]=='file','Unexpected hard link '+key)
        records[key]=records[target]
    return records


def reference(output, args, throttle):
    require(not os.path.lexists(output),'Use a new output directory')
    items=current_packages()
    owners={}
    lines=[HEADER]
    builds=[BUILD_HEADER]
    for i,(pkg,archive,pin,quarter) in enumerate(selections(args,items),1):
        records=archive_files(archive,pin,throttle,builds,quarter)
        for path, fields in sorted(records.items()):
            require(path not in owners,'Overlapping packaged files '+path)
            owners[path]=pkg
            lines.append('\t'.join((pkg,*fields,path))+'\n')
        if i%20==0:
            print('Packages checked',i,flush=True)
    require(current_packages()==items,'Installed selection changed while indexing')
    output.mkdir(mode=0o700)
    ledger=[]
    for name,rows in (('builds.tsv',builds),('reference.tsv',lines)):
        raw=''.join(rows).encode('utf-8')
        with (output/name).open('xb') as stream:
            stream.write(raw)
        ledger.append(f'SHA256 ({name}) = {hashlib.sha256(raw).hexdigest()}\n')
    data=''.join(ledger).encode('ascii')
    (output/'SHA256').write_bytes(data)
    print('Keep this SHA256 manifest digest separately',hashlib.sha256(data).hexdigest())
    print(len(items),'archives matched the quarterly SHA-512 values.',len(owners),'static paths indexed.')


def current_packages():
    env={'LC_ALL':'C','PATH':'/bin:/sbin:/usr/bin:/usr/sbin'}
    items=sorted(subprocess.check_output(['/usr/sbin/pkg_info','-e','*'],env=env,
                                          text=True,encoding='ascii').splitlines())
    require(items and len(items)==len(set(items)) and all(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9+._-]*',s) for s in items),
            'Unexpected installed package selection')
    return items


def parse_reference(raw, packages):
    require(raw.startswith(HEADER.encode('ascii')) and raw.endswith(b'\n'), 'Bad reference header')
    seen=set()
    for row in raw[len(HEADER):].decode('utf-8').split('\n')[:-1]:
        pkg,kind,mode,length,pin,key=row.split('\t')
        rel=safe(key)
        require(pkg in packages and len(rel.parts)>1 and rel.parts[0] in STATIC and key not in seen,
                'Invalid or duplicate package path')
        seen.add(key)
        require((kind=='file' and re.fullmatch(r'[0-7]{4}',mode)) or (kind=='symlink' and mode=='-'),
                'Invalid packaged type or mode')
        require(re.fullmatch(r'[0-9]+',length) and re.fullmatch(r'[a-f0-9]{64}',pin), 'Invalid size or digest')
        yield pkg,rel,kind,mode,int(length),pin
    require(seen,'Empty reference')


def parse_builds(raw,packages):
    require(raw.startswith(BUILD_HEADER.encode('ascii')) and raw.endswith(b'\n'),'Bad build header')
    seen=set()
    for row in raw[len(BUILD_HEADER):].decode('ascii').splitlines():
        pkg,quarter,date,archive,*hashes=row.split('\t')
        require(pkg in packages and pkg not in seen and re.fullmatch('[a-f0-9]{128}',archive),'Unexpected build selection')
        seen.add(pkg)
        require(quarter in ('2026Q3','2026Q4') and
                re.fullmatch(r'[0-9-]{10} [0-9:]{8} \+0000',date),'Unexpected build origin')
        require(len(hashes)==len(METADATA) and all(re.fullmatch(r'[a-f0-9]{64}',h) for h in hashes),
                'Invalid metadata hashes')
        for name,digest in zip(METADATA,hashes):
            yield pkg,name,digest
    require(seen==set(packages),'Incomplete build coverage')


@contextlib.contextmanager
def parent_fd(parts):
    # Start from the filesystem root. Never follow a symlink in the prefix or a parent.
    with contextlib.ExitStack() as stack:
        fd=None
        for part in ('/','usr','pkg',*parts):
            fd=os.open(part,D_FLAGS,dir_fd=fd)
            stack.callback(os.close,fd)
            st=os.fstat(fd)
            if st.st_uid!=0 or st.st_mode & 0o022:
                raise PermissionError('Untrusted directory')
        yield fd


def identity(st):
    return (st.st_dev,st.st_ino,st.st_uid,st.st_gid,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns)


def check_entry(fd,name,kind,mode,length,pin,throttle):
    before=os.stat(name,dir_fd=fd,follow_symlinks=False)
    issues=[]
    if before.st_uid!=0:
        return ['owner']
    if kind=='symlink':
        if not stat.S_ISLNK(before.st_mode):
            return ['type']
        value=os.fsencode(os.readlink(name,dir_fd=fd))
        if len(value)!=length or hashlib.sha256(value).hexdigest()!=pin:
            issues.append('target')
    else:
        if not stat.S_ISREG(before.st_mode):
            return ['type']
        if stat.S_IMODE(before.st_mode)!=int(mode,8):
            issues.append('mode')
        if before.st_size!=length:
            issues.append('size')
        else:
            with os.fdopen(os.open(name,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW,dir_fd=fd),'rb') as src:
                if identity(os.fstat(src.fileno()))!=identity(before):
                    return ['changed']
                if digest(src,throttle)!=pin:
                    issues.append('data')
                if identity(os.fstat(src.fileno()))!=identity(before):
                    return ['changed']
    if identity(os.stat(name,dir_fd=fd,follow_symlinks=False))!=identity(before):
        return ['changed']
    return issues


def compare(base, pin, throttle):
    packages=current_packages()
    ledger=read_pin(base/'SHA256',pin,1024)
    builds,reference=ledger.decode('ascii').splitlines()
    def load(line, name, limit):
        expected,sep,digest=line.partition(' = ')
        require(sep and expected=='SHA256 ('+name+')','Unexpected ledger entry')
        return read_pin(base/name,digest,limit)
    raw=load(reference,'reference.tsv',128*1024**2)
    rows=sorted(parse_reference(raw,packages),key=lambda row:row[1].parts)
    records=load(builds,'builds.tsv',8*1024**2)
    kinds=Counter()
    failures=Counter()
    matched=0
    metadata=0
    for pkg,name,pin in list(parse_builds(records,packages)):
        try:
            with parent_fd(('pkgdb',pkg)) as fd:
                before=os.stat(name,dir_fd=fd,follow_symlinks=False)
                require(0<before.st_size<2**25 and stat.S_ISREG(before.st_mode) and not before.st_mode&0o022,
                        'Unexpected metadata file for '+pkg)
                issues=check_entry(fd,name,'file',format(stat.S_IMODE(before.st_mode),'04o'),before.st_size,pin,throttle)
        except OSError:
            issues=['inaccessible']
        if issues:
            print('Review',pkg,name,','.join(issues))
            failures.update(issues)
        else:
            metadata+=1
    print(metadata,'of',len(packages)*len(METADATA),'installed package metadata files matched.',flush=True)
    with contextlib.ExitStack() as stack:
        parent=None
        for i,(pkg,rel,kind,mode,length,pin) in enumerate(rows,1):
            throttle.charge(4096)
            kinds[kind]+=1
            try:
                if parent!=rel.parent:
                    parent=None
                    stack.close()
                    fd=stack.enter_context(parent_fd(rel.parts[:-1]))
                    parent=rel.parent
                issues=check_entry(fd,rel.name,kind,mode,length,pin,throttle)
            except FileNotFoundError:
                issues=['missing']
            except OSError:
                issues=['inaccessible']
            if issues:
                failures.update(issues)
                print('Review',pkg,str(rel),','.join(issues))
            else:
                matched+=1
            if i%10000==0:
                print('Static paths checked',i,flush=True)
    require(current_packages()==sorted(packages), 'The installed package selection changed during the check')
    print(len(packages),'package versions verified against the saved selection.')
    print(kinds['file'],'regular files and',kinds['symlink'],'symbolic links in the reference.')
    print(matched,'of',len(rows),'static paths matched under /usr/pkg.')
    for issue,total in sorted(failures.items()):
        print(issue,total)
    if failures['inaccessible'] or failures['changed']:
        return 2
    return 1 if failures else 0


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--write',type=Path,help='new private reference directory')
    modes.add_argument('--compare',type=Path,help='previously created reference directory')
    parser.add_argument('--pin',help='expected SHA-256 of the reference manifest')
    parser.add_argument('--archives',action='append',type=Path,help='directory of 2026Q4 package files, repeatable')
    parser.add_argument('--index',type=Path,help='2026Q4 SHA512.bz2 file')
    parser.add_argument('--previous',type=Path,help='2026Q3 SHA512.bz2 and only the selected older builds')
    parser.add_argument('--rate',type=int,default=0,help='soft read limit in MiB per second, zero for unlimited')
    args=parser.parse_args()
    require(os.geteuid()!=0 and os.uname().sysname=='NetBSD' and args.rate>=0, 'Run as an ordinary NetBSD user with a nonnegative rate')
    os.umask(0o077)
    if args.write:
        require(args.archives and args.index and not args.pin,'Supply --archives and --index for --write')
        reference(args.write,args,Budget(args.rate))
        return 0
    require(args.pin and not (args.archives or args.index or args.previous),'Supply --pin with --compare')
    return compare(args.compare,args.pin,Budget(args.rate))


if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,OSError,KeyError,tarfile.TarError,subprocess.SubprocessError) as exc:
        print('Comparison incomplete.',str(exc),file=sys.stderr)
        sys.exit(2)
