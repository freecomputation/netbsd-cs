"""Save or verify only the reviewed offline inputs. No network or package installation."""
from pathlib import Path
import argparse
import hashlib
import os
import re
import runpy
import stat
import sys
import tempfile

HERE = Path(__file__).resolve().parent
reports = runpy.run_path(str(HERE/'reports.py'))
peer = runpy.run_path(str(HERE/'peer.py'))
qa = runpy.run_path(str(HERE/'qa/run.py'))
cli = runpy.run_path(str(HERE/'cli.py'))
require = reports['require']


def regular(path, limit=2**31):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and path==path.resolve() and 0 < st.st_size <= limit,
            'Missing or unsafe input '+path.name)
    return st


def index(path, pin):
    regular(path,200000)
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest()==pin,'Wrong manifest '+path.name)
    return data.decode('ascii').splitlines()


def selection(review, tools, port, lab):
    files = {}
    def add(name, path, sha):
        require(name not in files and re.fullmatch('[0-9a-f]{64}',sha) and
                all(re.fullmatch('[A-Za-z0-9_+.-]+',piece) and piece not in ('.','..')
                    for piece in name.split('/')),'Unexpected input name or hash')
        regular(path)
        files[name] = (path,sha)
    for label, folder, pin, count in [('cache.SHA256','seed/cache/',reports['restore']['CACHE'],836),
                                      ('SHA256.sources','',reports['SOURCES'],9)]:
        add('artifacts/'+label,review/label,pin)
        entries = index(review/label,pin)
        require(len(entries)==count,'Incomplete build inputs')
        for line in entries:
            m = re.fullmatch(r'SHA256 \(([^()]+)\) = ([0-9a-f]{64})',line)
            require(m,'Malformed build input')
            add('artifacts/'+folder+m[1],review/folder/m[1],m[2])
    for name,pin in qa['TERMINAL'].items():
        add('qa/inputs/'+name,tools/'qa/inputs'/name,pin)
    add('cli/work.tar',port/'work.tar',cli['PIN'])
    table = lab/'cache/inputs.txt'
    add('peer/cache/inputs.txt',table,peer['SOURCES'])
    for line in index(table,peer['SOURCES']):
        sha,name = line.split('  ')
        rel = 'cache/'+('' if name==peer['BASE'] else 'repo/x86_64/')+name
        add('peer/'+rel,lab/rel,sha)
    require(len(files)==896,'Incomplete selection')
    return files


def transfer(src, dest, pin):
    before = regular(src)
    h = hashlib.sha256()
    if dest:
        dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with os.fdopen(os.open(src,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as inp:
        require(os.path.samestat(before,os.fstat(inp.fileno())),'Input changed')
        if dest:
            with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
                staged = Path(tmp)/'copy'
                with staged.open('xb') as out:
                    while chunk:=inp.read(1024**2):
                        h.update(chunk)
                        out.write(chunk)
                    out.flush()
                    os.fsync(out.fileno())
                require(h.hexdigest()==pin,'Wrong digest for '+src.name)
                transfer(staged,None,pin)
                os.link(staged,dest)
        else:
            h = hashlib.file_digest(inp,'sha256')
    after = regular(src)
    require(os.path.samestat(before,after) and before.st_mtime_ns==after.st_mtime_ns and
            before.st_size==after.st_size and h.hexdigest()==pin,'Different bytes for '+src.name)
    if dest:
        require(not os.path.samefile(src,dest),'Expected an independent copy')
    return before.st_size


def preserve(root, source=None):
    require(root==root.resolve() and not root.is_relative_to(HERE.parent),'Use a canonical path outside Git')
    if source:
        require(not os.path.lexists(root) and not any(root.is_relative_to(p) for p in source),
                'Choose a fresh destination separate from the inputs')
        qa['owned'](root.parent)
        files = selection(*source)
        root.mkdir(mode=0o700)
    else:
        qa['owned'](root)
        files = selection(root/'artifacts',root,root/'cli',root/'peer')
    data = ''.join(f'SHA256 ({key}) = {files[key][1]}\n' for key in sorted(files)).encode('ascii')
    ledger = root/'SHA256'
    if not source:
        regular(ledger,len(data))
        require(ledger.read_bytes()==data,'Unexpected backup manifest')
    total = 0
    for i,name in enumerate(sorted(files),1):
        path,pin = files[name]
        total += transfer(path,root/name if source else None,pin)
        if i%100==0:
            print('Verified',i,'files',flush=True)
    if source:
        with ledger.open('xb') as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
    require(ledger.read_bytes()==data,'Manifest readback differs')
    expected = set(files)|{'SHA256'}
    dirs = {str(p) for name in expected for p in Path(name).parents}
    for path in root.rglob('*'):
        st = path.lstat()
        rel = path.relative_to(root).as_posix()
        require(st.st_uid==os.geteuid() and not st.st_mode&0o077 and
                ((rel in dirs and stat.S_ISDIR(st.st_mode)) or
                 (rel in expected and stat.S_ISREG(st.st_mode) and st.st_nlink==1)),
                'Unexpected entry or permissions in the backup')
        expected.discard(rel)
    require(not expected,'Incomplete backup')
    print(len(files),'pinned inputs,',total,'bytes. Manifest SHA-256',hashlib.sha256(data).hexdigest())


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument('--save',nargs=4,type=Path,metavar=('REPORTS','TOOLS','CLI','PEER'))
    group.add_argument('--verify',action='store_true')
    args = p.parse_args()
    if os.geteuid()==0 or not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        p.error('Use an ordinary user with python3.13 -IBS')
    os.umask(0o077)
    try:
        preserve(args.directory.absolute(),[x.absolute() for x in args.save] if args.save else None)
    except (ValueError,OSError) as exc:
        sys.exit('Input backup stopped. '+str(exc))
