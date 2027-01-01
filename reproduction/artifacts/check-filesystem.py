#!/usr/bin/env python3.13
"""Read an unmounted NetBSD-CS image as a file. Check its FFS partition without write access."""
import argparse, hashlib, os, struct, subprocess, tempfile
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('image',type=Path)
p.add_argument('scratch',type=Path,help='existing private directory on a disk with at least 7 GiB free')
a=p.parse_args()
if os.geteuid()==0 or os.uname().sysname!='NetBSD' or not a.image.is_file() or a.image.is_symlink():
    raise SystemExit('Use a regular image file as an ordinary NetBSD user.')
if a.scratch.is_symlink() or not a.scratch.is_dir() or a.scratch.stat().st_uid!=os.geteuid() or a.scratch.stat().st_mode & 0o077:
    raise SystemExit('Use an existing private directory owned by the current user.')
os.umask(0o077)
with a.image.open('rb') as f, tempfile.TemporaryDirectory(dir=a.scratch) as td:
    size=os.fstat(f.fileno()).st_size
    hdr=f.read(512); status,kind,start,sectors=struct.unpack_from('<B3xB3xII',hdr,446)
    if size!=7*1024**3 or hdr[510:]!=b'\x55\xaa' or (status,kind,start)!=(128,169,63) or (start+sectors)*512!=size:
        raise SystemExit('Expected an active NetBSD partition in a 7 GiB BIOS image.')
    h=hashlib.sha256(); h.update(hdr); h.update(f.read((start-1)*512))
    target=Path(td)/'partition.ffs'
    with target.open('xb') as out:
        zeros=bytes(1024*1024)
        while data:=f.read(len(zeros)):
            h.update(data)
            if data==zeros:out.seek(len(data),os.SEEK_CUR)
            else:out.write(data)
        if out.tell()!=sectors*512:raise SystemExit('Unexpected partition size')
        out.truncate()
    print('Image SHA256',h.hexdigest(),flush=True)
    target.chmod(0o400)
    check=subprocess.run(['/sbin/fsck_ffs','-F','-f','-n',target.name],cwd=td,env={'PATH':'/bin:/sbin:/usr/bin:/usr/sbin','LC_ALL':'C'},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    print(check.stdout,end='')
    if check.returncode or any(f'Phase {n}' not in check.stdout for n in range(1,6)) or any(msg in check.stdout.upper() for msg in ('SALVAGE?','REMOVE?','REPAIR?','CORRECT?','FIX?','UNEXPECTED INCONSISTENCY')):
        raise SystemExit('Review the file system check.')
    print('Read-only FFS check completed.')
