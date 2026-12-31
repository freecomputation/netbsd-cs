"""Unprivileged NetBSD/amd64 BIOS media. Input is a private staging tree."""
import hashlib
import os
from pathlib import Path
import struct
import subprocess

EPOCH = 1796083200
START = 63


def digest(path, algorithm='sha256'):
    with path.open('rb') as f:
        return hashlib.file_digest(f, algorithm).hexdigest()


def label(mib):
    end = mib * 2048
    return f'''type: SCSI
disk: netbsd-cs
label: NetBSD-CS
flags:
bytes/sector: 512
sectors/track: 32
tracks/cylinder: 64
sectors/cylinder: 2048
cylinders: {mib}
total sectors: {end}
rpm: 3600
interleave: 1
trackskew: 0
cylinderskew: 0
headswitch: 0
track-to-track seek: 0
drivedata: 0

4 partitions:
  a: {end-START} {START} 4.2BSD 2048 16384 0
  c: {end-START} {START} unused 0 0
  d: {end} 0 unused 0 0
'''


def verify(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError('expected an image file')
    with path.open('rb') as f:
        mbr = f.read(512)
        if mbr[510:] != b'\x55\xaa' or mbr[446] != 0x80 or mbr[450] != 169:
            raise ValueError('missing active NetBSD partition')
        start, count = struct.unpack_from('<II', mbr, 454)
        if start != START or (start + count)*512 != path.stat().st_size:
            raise ValueError('partition geometry mismatch')
        f.seek(start * 512)
        if f.read(512)[510:] != b'\x55\xaa':
            raise ValueError('partition boot record missing')
        data = f.read(512)
        if (data[:4] != b'WEV\x82' or data[132:136] != data[:4] or
                struct.unpack_from('<II', data, 148) != (count, start)):
            raise ValueError('bad NetBSD disklabel')


def build(work, mib, serial=False):
    """Create a new regular file only. No mounting, vnd, or block devices."""
    if not 512 <= mib <= 32768 or os.geteuid() == 0:
        raise ValueError('build as an ordinary user with 512 to 32768 MiB')
    work = Path(work).resolve(strict=True)
    if work.stat().st_uid != os.geteuid() or work.stat().st_mode & 0o077:
        raise ValueError('use a private build directory (0700)')
    image = work / 'netbsd-cs.img'
    # Reserve the names before invoking tools that can overwrite existing files.
    for name in (image, work/'pbr', work/'label'):
        name.touch(mode=0o600, exist_ok=False)
    (work/'label').write_text(label(mib))
    (work/'pbr').write_bytes(bytes(8192))
    console = 'console=com0,speed=115200' if serial else 'console=pc'

    def run(*args):
        subprocess.run(args, cwd=work, check=True)

    run('makefs', '-Zrx', '-T', str(EPOCH), '-N', 'root/etc', '-t', 'ffs',
        '-O', f'{START}b', '-o', 'd=4096,f=2048,b=16384,v=1', '-F', 'spec',
        '-s', f'{mib-1}m', image.name, 'root')
    # Keep the BIOS MBR at LBA 0. Native installboot writes at offset zero
    # of its argument, so build the partition bootstrap separately at LBA 63.
    run('installboot', '-m', 'amd64', '-f', '-o', console, 'pbr', 'root/usr/mdec/bootxx_ffsv1')
    with image.open('r+b') as f:
        f.truncate(mib * 1024 * 1024)
        f.seek(START * 512)
        f.write((work/'pbr').read_bytes())
    for args in (['-i'], ['-a', '-u', '-0', '-s', f'169/{START}']):
        run('fdisk', '-F', '-c', 'root/usr/mdec/mbr', '-f', *args, image.name)
    run('disklabel', '-m', '-R', '-F', image.name, 'label')
    verify(image)
    with (work/'SHA256').open('x') as out:
        print(f'SHA256 ({image.name}) = {digest(image)}', file=out)
    return image
