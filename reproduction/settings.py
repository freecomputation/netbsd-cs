#!/usr/pkg/bin/python3.13
"""Cross-check every listed program exception with the NetBSD 11.1 amd64 tools."""
from collections import defaultdict
from pathlib import Path
import csv
import hashlib
import os
import re
import runpy
import subprocess
import sys
import tarfile
import tempfile

PIN = '5a521b4b5b1f59e22014ab2a04cae7c24561416e1b76578cf154063d307fff3c'
EXPECTED = {'-mprotect':{'m'},'-mprotect,-aslr':{'a','m'}}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def flags(tar, member, file, settings):
    require(member.isfile() and member.size<=256*1024**2,'Unexpected program')
    # Write to a fixed, non-executable private filename. Never run a package member.
    with file.open('xb') as output, tar.extractfile(member) as part:
        while data:=part.read(262144):
            output.write(data)
    def call(*args):
        return subprocess.check_output([*args,str(file)],env={'LC_ALL':'C'},text=True,timeout=30)
    try:
        control = call('/usr/sbin/paxctl')
        notes = call('/usr/bin/readelf','-n')
        require(set(re.findall(r'^\s+(\w): .*explicit disable$',control,re.M))==EXPECTED[settings],
                'paxctl disagrees for '+member.name)
        require(re.findall(r'pax <(.*?)>',notes.lower())==[settings.replace(',','')],
                'readelf disagrees for '+member.name)
    finally:
        file.unlink()


def verify(root):
    records = root/'validation/program-settings.tsv'
    require(records.is_file() and not records.is_symlink() and records.stat().st_size<65536,'Expected settings report')
    data = records.read_bytes()
    require(hashlib.sha256(data).hexdigest()==PIN,'Different program report')
    # Run the tracked parser in this checkout. Never load code from the report directory.
    code = runpy.run_path(str(Path(__file__).resolve().parent/'artifacts/quarterly.py'))
    lock = code['pinned'](root/'seed/packages.sha256',code['LOCK'])
    selected = code['records'](lock,256)
    rows = defaultdict(dict)
    for entry in csv.DictReader(data.decode().splitlines(),delimiter='\t'):
        package = entry['package']
        require(package+'.tgz' in selected and entry['path'] not in rows[package],'Unexpected entry')
        rows[package][entry['path']] = entry['settings']
    total = 0
    with tempfile.TemporaryDirectory() as temp:
        for package,needed in sorted(rows.items()):
            name = package+'.tgz'
            path = root/'seed/cache/pkg'/name
            require(path.is_file() and not path.is_symlink(),name)
            with path.open('rb') as source:
                require(hashlib.file_digest(source,'sha256').hexdigest()==selected[name],name)
                source.seek(0)
                with tarfile.open(fileobj=source,mode='r:*',stream=True) as tar:
                    for member in tar:
                        if member.name in needed:
                            flags(tar,member,Path(temp)/'readonly',needed.pop(member.name))
                            total+=1
            require(not needed,'Missing program')
    require(total==96,'Incomplete review')
    print('All 96 listed settings matched paxctl and readelf.')


if __name__=='__main__':
    if len(sys.argv)!=2 or os.geteuid()==0 or os.uname().sysname!='NetBSD':
        raise SystemExit('Use an ordinary NetBSD account with python3.13 -IBS settings.py REPORT_DIRECTORY')
    os.umask(0o077)
    try:
        verify(Path(sys.argv[1]).resolve(strict=True))
    except (ValueError,KeyError,OSError,tarfile.TarError,subprocess.SubprocessError) as exc:
        sys.exit('Review stopped. '+str(exc))
