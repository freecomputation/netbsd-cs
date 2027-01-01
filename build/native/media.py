"""Stage a read-only installer around the release sets and the offline payload."""
import os
from pathlib import Path
import re
import shutil
import subprocess

import disk
from recover import SETS, preserve

HERE = Path(__file__).resolve().parent
RELEASE = 'https://cdn.netbsd.org/pub/NetBSD/NetBSD-11.1/'
SET_INDEX = 'a09150f720f6b3bd618ef95cc18fdaa1055dba00bd75158d8cab3cb3ba8a1953'
BOOT = '''banner=NetBSD-CS 11.1 amd64 | Offline installation candidate
banner=Full install with compiler, X11 and local courses
menu=Install NetBSD-CS:boot netbsd
menu=Serial console at 115200 baud:consdev com0,115200;boot netbsd
menu=Hardware diagnostics:boot netbsd -v
menu=Boot prompt:prompt
default=1
timeout=10
'''


def set_pins(cache):
    index = cache/'sets/SHA512'
    if index.is_symlink() or disk.digest(index) != SET_INDEX:
        raise ValueError('NetBSD set index mismatch')
    pins = dict(re.findall(r'^SHA512 \(([^)]+)\) = ([a-f0-9]{128})$',
                           index.read_text(), flags=re.M))
    return {name + '.tar.xz': pins[name + '.tar.xz'] for name in SETS}


def copy_file(source, target):
    if source.is_symlink() or not source.is_file():
        raise ValueError(f'expected a regular file at {source}')
    if target.is_symlink() or target.exists():
        raise FileExistsError(target)
    # Reuse verified inputs on the same file system. Never chmod these links.
    if source.stat().st_dev == target.parent.stat().st_dev:
        os.link(source, target)
    else:
        shutil.copyfile(source, target)


def checksums(root, paths, dest):
    with dest.open('x') as output:
        for path in sorted(paths):
            name = path.relative_to(root).as_posix()
            if any(c in name for c in '\r\n()') or path.is_symlink() or not path.is_file():
                raise ValueError(f'unsafe checksum entry {name!r}')
            print(f'SHA256 ({name}) = {disk.digest(path)}', file=output)


def make_spec(work):
    root = work/'root'
    with (work/'spec').open('x') as spec:
        for name in ('base', 'etc'):
            entries = (root/'etc/mtree'/('set.' + name)).read_text()
            spec.write(re.sub(r' (size|sha256)=[^ \n]+', '', entries))
        devices = subprocess.check_output(['sh', root/'dev/MAKEDEV', '-s', 'all'],
            env=dict(os.environ, MACHINE='amd64', MACHINE_ARCH='x86_64'), text=True)
        for line in devices.splitlines():
            if line.startswith('./'):
                print('./dev/' + line[2:], file=spec)
        extra = ['boot', 'boot.cfg', 'netbsd', 'etc/fstab', 'mnt2', 'targetroot']
        for sub in ('amd64', 'etc/netbsd-cs'):
            extra.append(sub)
            extra.extend(p.relative_to(root).as_posix() for p in (root/sub).rglob('*'))
        for name in sorted(extra):
            if not re.fullmatch(r'[A-Za-z0-9/._+-]+', name):
                raise ValueError(f'unsafe mtree path {name}')
            kind, mode = ('dir', '0755') if (root/name).is_dir() else ('file', '0644')
            print(f'./{name} type={kind} uname=root gname=wheel mode={mode}', file=spec)


def stage(cache, work, binaries, archive):
    sysinst, newfs = binaries
    root = work/'root'
    root.mkdir()
    for file, expected in set_pins(cache).items():
        src = cache/'sets'/file
        if src.is_symlink() or disk.digest(src, 'sha512') != expected:
            raise ValueError(f'invalid release set {file}')
    for name in ('base', 'etc', 'kern-GENERIC'):
        subprocess.run(['tar', '--no-same-owner', '-xf', cache/'sets'/(name+'.tar.xz'),
                        '-C', root], check=True)
    for name in ('mnt2', 'targetroot', 'etc/netbsd-cs', 'amd64/binary/sets'):
        (root/name).mkdir(parents=True, exist_ok=True)
    passwd = (root/'etc/master.passwd').read_text()
    if passwd.count('root::0:0:') != 1:
        raise ValueError('unexpected initial account database')
    new = (root/'etc/master.cs').resolve()
    new.write_text(passwd.replace('root::0:0:', 'root:*:0:0:'))
    subprocess.run(['pwd_mkdb', '-p', '-d', root.resolve(), new], check=True)
    shutil.copyfile(root/'usr/mdec/boot', root/'boot')
    (root/'boot.cfg').write_text(BOOT)
    (root/'etc/fstab').touch()
    (root/'usr/sbin/sysinst').unlink()
    shutil.copyfile(sysinst, root/'usr/sbin/sysinst')
    # Break the hard link to mount_mfs in the staging tree only.
    (root/'sbin/newfs').unlink()
    shutil.copyfile(newfs, root/'sbin/newfs')
    (root/'etc/rc').unlink()
    shutil.copyfile(HERE/'startup.sh', root/'etc/rc')
    shutil.copyfile(HERE/'target.sh', root/'etc/netbsd-cs/target.sh')
    files = [root/'sbin/newfs', root/'usr/sbin/sysinst', root/'etc/netbsd-cs/target.sh']
    for file in set_pins(cache):
        path = root/'amd64/binary/sets'/file
        copy_file(cache/'sets'/file, path)
        files.append(path)
    files.append(root/'amd64/offline.tar')
    copy_file(archive, files[-1])
    files.extend(preserve(cache, work, root, HERE.parents[1], copy_file))
    checksums(root, files, root/'etc/netbsd-cs/INSTALL.SHA256')
    make_spec(work)
