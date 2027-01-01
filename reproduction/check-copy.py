"""Check a private SHA256 snapshot using only Python and a separately trusted manifest digest."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import stat
import sys

READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(st):
    return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns


def private(st):
    require(st.st_uid==os.geteuid() and not st.st_mode & 0o7077,'Unexpected owner or permissions')


def verify(fd, name, pin, manifest=False):
    before = os.stat(name,dir_fd=fd,follow_symlinks=False)
    private(before)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink==1,'Expected an independent regular file')
    with os.fdopen(os.open(name,READ,dir_fd=fd),'rb') as src:
        require(identity(before)==identity(os.fstat(src.fileno())),'File changed while opening')
        if manifest:
            data = src.read(16777217)
            require(0<len(data)<=16777216,'Empty or oversized manifest')
            digest = hashlib.sha256(data).hexdigest()
        else:
            digest = hashlib.file_digest(src,'sha256').hexdigest()
        require(digest==pin,'SHA-256 mismatch')
        after = os.stat(name,dir_fd=fd,follow_symlinks=False)
        require(identity(before)==identity(after)==identity(os.fstat(src.fileno())),'File changed')
    return data if manifest else before.st_size


def walk(fd, prefix, files, folders):
    before = os.fstat(fd)
    private(before)
    size = 0
    for name in sorted(os.listdir(fd)):
        key = prefix+name
        if key=='SHA256':
            continue
        if key in folders:
            st = os.stat(name,dir_fd=fd,follow_symlinks=False)
            require(stat.S_ISDIR(st.st_mode),'Expected a directory')
            sub = os.open(name,READ|os.O_DIRECTORY,dir_fd=fd)
            try:
                require(identity(st)==identity(os.fstat(sub)),'Directory changed')
                size += walk(sub,key+'/',files,folders)
            finally:
                os.close(sub)
        else:
            require(key in files,'Unexpected entry')
            size += verify(fd,name,files.pop(key))
    require(identity(before)==identity(os.fstat(fd)),'Directory changed during check')
    return size


def check(root, pin):
    require(root==root.resolve() and not root.is_symlink(),'Use a canonical snapshot directory')
    require(re.fullmatch('[0-9a-f]{64}',pin),'Invalid manifest digest')
    fd = os.open(root,READ|os.O_DIRECTORY)
    try:
        before = os.fstat(fd)
        private(before)
        rows = verify(fd,'SHA256',pin,True).decode('utf-8')
        files,folders = {},set()
        for line in rows.splitlines():
            m = re.fullmatch(r'SHA256 \(([^()\x00-\x1f]+)\) = ([0-9a-f]{64})',line)
            require(m and m[1] not in files,'Invalid or duplicate checksum entry')
            parts = m[1].split('/')
            require(parts[0]!='SHA256' and not {'','.','..'}.intersection(parts),'Invalid relative path')
            files[m[1]] = m[2]
            folders.update('/'.join(parts[:i]) for i in range(1,len(parts)))
        count = len(files)
        total = walk(fd,'',files,folders)
        require(count and not files,'Missing files')
        verify(fd,'SHA256',pin,True)
        require(identity(before)==identity(root.lstat()),'Snapshot changed')
        return count,total
    finally:
        os.close(fd)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('snapshot',type=Path)
    p.add_argument('pin',help='trusted SHA-256 of the top-level SHA256 file')
    args = p.parse_args()
    if os.geteuid()==0 or not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        p.error('Use an ordinary account with python3.13 -IBS')
    try:
        count,size = check(args.snapshot.absolute(),args.pin)
    except (OSError,ValueError,RecursionError) as exc:
        sys.exit('Snapshot check stopped. '+(exc.strerror if isinstance(exc,OSError) else str(exc)))
    print('Verified',count,'private files totaling',size,'bytes and the trusted manifest.')
