"""Compare independent native builds and verify deterministic compression on NetBSD."""
from pathlib import Path
import argparse
import gzip
import hashlib
import os
import re
import runpy
import subprocess
import sys
import tempfile

RAW = 'netbsd-cs.img'
PIN = runpy.run_path(str(Path(__file__).resolve().parent/'qa/record.py'))['REFERENCE']['outputs'][RAW]
SIZE = 7516192768
ENV = {'PATH':'/usr/bin:/bin','LC_ALL':'C','TZ':'UTC'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def compare(left, right, label, copy=None):
    hashes = (hashlib.sha256(),hashlib.sha512())
    while True:
        data = left.read(8*1024**2)
        require(data==right.read(8*1024**2),'Difference in '+label)
        if not data:
            break
        if copy:
            copy.write(data)
        for h in hashes:
            h.update(data)
    print('Matched',label,flush=True)
    return {h.name.upper():h.hexdigest() for h in hashes}


def pair(a, b, label, copy=None):
    require(a.is_file() and b.is_file() and not a.is_symlink() and not b.is_symlink() and
            not a.samefile(b),'Expected independent regular files for '+label)
    with a.open('rb') as left,b.open('rb') as right:
        return compare(left,right,label,copy)


def build(a, b, out, pin):
    require(re.fullmatch('[0-9a-f]{64}',pin),'Expected a SHA-256 digest')
    require(all(path==path.resolve() for path in (a,b,out)) and not os.path.lexists(out) and
            not any(out.is_relative_to(p) for p in (a,b,Path(__file__).resolve().parent.parent)),
            'Use canonical paths and a new output directory outside both builds and the checkout')
    st = out.parent.stat()
    require(st.st_uid==os.getuid() and not st.st_mode&0o077,'Use a private output parent')
    require((a/RAW).stat().st_size==(b/RAW).stat().st_size==SIZE,'Expected two 7 GiB installer images')
    for key in ('offline/REVISION','sysinst/usr/src/usr.sbin/sysinst/arch/amd64/sysinst','netbsd-cs.tar',
                'root/usr/sbin/sysinst','root/sbin/newfs','root/sbin/mount_mfs','offline/packages.builds',
                'root/etc/netbsd-cs/INSTALL.SHA256','SHA256','offline.tar'):
        pair(a/key,b/key,key)
    out.mkdir(mode=0o700)
    images = {}
    with (out/RAW).open('xb') as dst:
        images[RAW] = pair(a/RAW,b/RAW,RAW,dst)
    require(images[RAW]['SHA256']==pin,'Different raw image digest')
    name = RAW+'.gz'
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        other = Path(tmp)/'second.gz'
        for src,dest in ((out/RAW,out/name),(b/RAW,other)):
            with dest.open('xb') as dst:
                subprocess.run(['/usr/bin/gzip','-n','-6','-c',src],env=ENV,stdout=dst,check=True)
            print('Compressed',dest.name,flush=True)
        images[name] = pair(out/name,other,name)
    with gzip.open(out/name,'rb') as src,(out/RAW).open('rb') as raw:
        require(compare(src,raw,'decompressed image')==images[RAW],'Decompression mismatch')
    for alg in ('SHA256','SHA512'):
        with (out/alg).open('x') as f:
            for key,values in images.items():
                print(f'{alg} ({key}) = {values[alg]}',file=f)
        subprocess.run(['/usr/bin/cksum','-a',alg,'-c',alg],env=ENV,cwd=out,check=True)
        print((out/alg).read_text(),end='',flush=True)
    print('Verified sizes',(out/RAW).stat().st_size,(out/name).stat().st_size)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('first','second','output'):
        p.add_argument(arg,type=Path)
    p.add_argument('--sha256',default=PIN,help='independently reviewed image digest for a different revision')
    args = p.parse_args()
    if os.geteuid()==0 or os.uname().sysname!='NetBSD':
        p.error('Use an ordinary NetBSD account')
    os.umask(0o077)
    try:
        build(args.first.absolute(),args.second.absolute(),args.output.absolute(),args.sha256)
    except (OSError,EOFError,ValueError,subprocess.SubprocessError) as exc:
        sys.exit('Comparison stopped. '+str(exc))
