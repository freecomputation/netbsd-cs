"""Recompute the guest file counts and the exact changes prescribed by nine package archives."""
from pathlib import Path
import csv
import hashlib
import os
import re
import runpy
import sys
import tarfile

HERE = Path(__file__).resolve().parent
quarter = runpy.run_path(str(HERE/'artifacts/quarterly.py'))
require = quarter['require']
POLICY = '5e5bf848e82e74e3463df6aaea71f85a16eb20b108e45cd1fd2ac7fa843a38e1'
DBUS = 'libexec/dbus-daemon-launch-helper'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def members(seed, package, lock, names):
    name = package+'.tgz'
    path = seed/'cache/pkg'/name
    require(path.resolve()==path and path.is_file(),name)
    found = {}
    with path.open('rb') as src:
        require(hashlib.file_digest(src,'sha256').hexdigest()==lock[name],name)
        src.seek(0)
        with tarfile.open(fileobj=src,mode='r|xz',stream=True) as tar:
            for item in tar:
                if item.name in names:
                    require(item.isfile() and 0<item.size<2**20 and item.name not in found,name)
                    with tar.extractfile(item) as data:
                        found[item.name] = data.read()
                    if found.keys()==names:
                        break
    require(found.keys()==names,'Missing member in '+name)
    return found


def verify(root):
    seed = root/'seed'
    raw = quarter['pinned'](seed/'packages.sha256',quarter['LOCK'])
    lock = quarter['records'](raw,256)
    data = quarter['pinned'](root/'validation/package-policy.tsv',POLICY)
    counts = {r['package']:sum(int(r[k]) for k in ('regular','hard_link','symbolic_link'))
              for r in csv.DictReader(data.decode().splitlines(),delimiter='\t')}
    expected = (HERE/'qa/guest/pkgcheck.sh').read_text()
    safety = (HERE/'qa/guest/safety.sh').read_text()
    selected = set()
    libraries = b''
    stub = b'lib/ocaml/site-lib/stublibs'
    providers = set()
    hooks = 0
    for profile in 'foundation languages extended workstation mathematics systems writing desktop'.split():
        for name in (seed/'profiles'/(profile+'.list')).read_text().splitlines():
            require(name+'.tgz' in lock,'Unexpected package in profile')
            if name in selected:
                continue
            selected.add(name)
            if name=='ocaml-4.14.3nb1':
                config = 'lib/ocaml/ld.conf'
                entries = members(seed,name,lock,{config,'+CONTENTS'})
                require(stub not in entries['+CONTENTS'],name)
                libraries = entries[config]
            elif name.startswith(('ocaml-','camlp-','coq-')):
                # The registration hook removes a matching line, then appends its directory.
                # Read the metadata as data. Never run a package script.
                entries = members(seed,name,lock,{'+INSTALL','+CONTENTS'})
                paths = entries['+CONTENTS'].splitlines()
                if b'@pkgdir '+stub in paths or any(path.startswith(stub+b'/') for path in paths):
                    providers.add(name.rsplit('-',1)[0])
                script = entries['+INSTALL']
                dirs = re.findall(rb'^OCAML_FINDLIB_DIRS="([a-zA-Z0-9._ -]+)"$',script,re.M)
                require(libraries and len(dirs)==1 and b'OCAML_SITELIBDIR="lib/ocaml/site-lib"' in script,name)
                for item in dirs[0].split():
                    suffix = b'lib/ocaml/site-lib/'+item
                    libraries = b''.join(line for line in libraries.splitlines(True) if suffix not in line)
                    libraries += b'/usr/pkg/'+suffix+b'\n'
                hooks += 1
            elif name=='dbus-1.16.6nb2':
                entries = members(seed,name,lock,{'+INSTALL',DBUS})
                require(('# PERMS: '+DBUS+' 4511 root dbus').encode() in entries['+INSTALL'].splitlines(),name)
                require(sha(entries[DBUS]) in safety and '0:dbus:104511:1' in safety,'Unexpected helper pin')
                hooks += 1
        if profile in ('foundation','extended','desktop'):
            if libraries:
                require(b'/usr/pkg/'+stub in libraries.splitlines(),'Missing Findlib stub entry')
                wanted = set() if profile=='extended' else {'ocaml-cairo','ocaml-lablgtk3','coq'}
                require(providers==wanted,'Unexpected OCaml stub providers')
            group = sha(('\n'.join(sorted(selected))+'\n').encode())
            pin = sha(libraries) if libraries else 'none'
            files = sum(counts[p] for p in selected)
            record = f'{group})\n    files={files} count={len(selected)} pin={pin} ;;'
            require(expected.count(record)==1,'Different file count or registration for '+profile)
            print(profile,len(selected),'packages,',files,'files, OCaml registration',pin)
    require(hooks==8 and selected==counts.keys() and len(selected)==792,'Incomplete coverage')
    print('Verified OCaml paths and D-Bus helper against the archived packages.')


if __name__=='__main__':
    if len(sys.argv)!=2 or os.geteuid()==0:
        raise SystemExit('Use an ordinary account with python3.13 -IBS registrations.py REPORT_DIRECTORY')
    try:
        verify(Path(sys.argv[1]).resolve(strict=True))
    except (ValueError,KeyError,OSError,tarfile.TarError) as exc:
        sys.exit('Registration review stopped. '+str(exc))
