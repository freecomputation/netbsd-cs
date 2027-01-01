#!/usr/pkg/bin/python3.13
"""Offline inspection of the QA harness's NetBSD 11.1 guest files only."""
import argparse
import contextlib
import fcntl
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys
import tempfile
import uuid
import zlib

SECTOR = 512
BLOCKS = 48 * 1024**3 // SECTOR
TABLE = 128 * 128
FFS = uuid.UUID('49f48d5a-b10e-11dc-b99b-0019d1879648').bytes_le
SWAP = uuid.UUID('49f48d32-b10e-11dc-b99b-0019d1879648').bytes_le


def require(ok, message):
    if not ok:
        raise ValueError(message)


def private(path):
    st = path.lstat()
    require(stat.S_ISDIR(st.st_mode) and st.st_uid == os.geteuid() and not st.st_mode & 0o077,
            'Expected an owned, private directory')


def read_at(disk, offset, length):
    disk.seek(offset)
    data = disk.read(length)
    require(len(data) == length, 'Short read')
    return data


def gpt(disk, lba, mirror, table):
    header = read_at(disk, lba * SECTOR, SECTOR)
    mark, version, size, crc, reserved, current, other, begin, end, ident, start, rows, unit, entries = struct.unpack_from('<8sIIIIQQQQ16sQIII', header)
    require((mark, version, size, reserved, current, other, begin, end, start, rows, unit) ==
            (b'EFI PART', 65536, 92, 0, lba, mirror, 34, BLOCKS-34, table, 128, 128), 'Unexpected GPT layout')
    require(zlib.crc32(header[:16] + bytes(4) + header[20:size]) == crc, 'GPT header checksum differs')
    data = read_at(disk, start * SECTOR, TABLE)
    require(zlib.crc32(data) == entries, 'GPT entry checksum differs')
    return ident, data


def layout(disk):
    mbr = read_at(disk, 0, SECTOR)
    require(mbr[510:] == b'\x55\xaa' and mbr[450] == 238, 'Expected a protective MBR')
    guid, table = gpt(disk, 1, BLOCKS-1, 2)
    require((guid, table) == gpt(disk, BLOCKS-1, 1, BLOCKS-33), 'Primary and backup GPT disagree')
    first, root_id, start, end, flags = struct.unpack_from('<16s16sQQQ', table)
    second, swap_id, swap_start, swap_end, _ = struct.unpack_from('<16s16sQQQ', table, 128)
    # The native partitioner assigns unique GUIDs even to unused entries.
    # An all-zero partition type marks an unused entry.
    require((first, second) == (FFS, SWAP) and all(table[i:i+16] == bytes(16) for i in range(256, TABLE, 128)),
            'Expected NetBSD FFS and swap')
    require(flags == 4 and 34 <= start < end < swap_start < swap_end <= BLOCKS-34, 'Invalid partition boundaries')
    # fs_id and fs_magic offsets in NetBSD 11.1 amd64 <ufs/ffs/fs.h>.
    sb = read_at(disk, start * SECTOR + 65536, 8192)
    require(struct.unpack_from('<I', sb, 1372)[0] in (0x19540119, 0x19012038), 'Expected UFS2 or UFS2EA')
    identities = (guid, root_id, swap_id, sb[144:152])
    require(all(any(x) for x in identities) and len(set(identities)) == 4, 'Missing or duplicated local identifier')
    return start * SECTOR, (end-start+1) * SECTOR, identities


@contextlib.contextmanager
def stopped(vm):
    require(re.fullmatch(r'vm-[0-9]+', vm.name), 'Expected vm-N')
    private(vm)
    for name in ('control', 'monitor'):
        require(not os.path.lexists(vm/name), 'Shut down the QA guest before testing its disk')
    path = vm/'target.raw'
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid() and before.st_nlink == 1 and
            not before.st_mode & 0o077 and before.st_size == BLOCKS * SECTOR, 'Expected one private 48 GiB regular file')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as disk:
        fcntl.flock(disk, fcntl.LOCK_SH | fcntl.LOCK_NB)
        require(os.path.samestat(before, os.fstat(disk.fileno())), 'Guest file changed')
        yield disk
        after = path.lstat()
        require(os.path.samestat(before, after) and before.st_mtime_ns == after.st_mtime_ns and
                before.st_size == after.st_size and not os.path.lexists(vm/'control'), 'Guest disk changed during testing')


def alternates(disk, offset, length):
    """Check the expected UFS2EA geometry, format and ID without printing identifiers."""
    sb = read_at(disk, offset+65536, 8192)
    require(struct.unpack_from('<I', sb, 1372)[0] == 0x19012038, 'Expected the UFS2 extended-attribute format')
    number, = struct.unpack_from('<I', sb, 8)
    groups, block, frag = struct.unpack_from('<III', sb, 44)
    stride, = struct.unpack_from('<I', sb, 188)
    first, step = number*frag, stride*frag
    require(frag in (1024,2048,4096,8192) and block in (4096,8192,16384,32768,65536) and
            1 <= block//frag <= 8 and 2 <= groups <= 4096 and first >= 65536+8192 and
            first+8192 <= step and first+(groups-1)*step+8192 <= length <= groups*step,
            'Unexpected UFS2 cylinder group geometry')
    for group in range(groups):
        other = read_at(disk, offset+first+group*step, 8192)
        # Timestamps, free space counters and mount state can legitimately differ.
        require(other[1372:1376] == sb[1372:1376], 'Different alternate format in group '+str(group))
        require(other[144:152] == sb[144:152], 'Different alternate filesystem ID in group '+str(group))
        for start, end in ((8,24),(44,60),(184,192)):
            require(other[start:end] == sb[start:end], 'Different alternate geometry in group '+str(group))
    return groups


def check_copy(disk, offset, length, parent):
    with tempfile.TemporaryDirectory(prefix='copy.', dir=parent) as name:
        part = Path(name)/'partition.ffs'
        disk.seek(offset)
        zeros = bytes(1024 * 1024)
        with part.open('xb') as out:
            done = 0
            while done < length:
                data = disk.read(min(len(zeros), length-done))
                require(data, 'Unexpected end of FFS')
                if data == zeros[:len(data)]:
                    out.seek(len(data), os.SEEK_CUR)
                else:
                    out.write(data)
                done += len(data)
                if done % (4 * 1024**3) == 0:
                    print(done // 1024**3, 'GiB inspected', flush=True)
            out.truncate(length)
        part.chmod(0o400)
        result = subprocess.run(['/sbin/fsck_ffs', '-F', '-f', '-n', part.name], cwd=name,
                                env={'PATH':'/bin:/sbin:/usr/bin:/usr/sbin', 'LC_ALL':'C'},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(result.stdout, end='', flush=True)
        require(result.returncode == 0 and all(f'Phase {n}' in result.stdout for n in range(1, 6)) and
                not re.search(r'\?|UNEXPECTED INCONSISTENCY|MODIFIED|FATAL|CANNOT READ', result.stdout, re.I),
                'Review the FFS report')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('guest', type=Path, help='stopped vm-N directory')
    parser.add_argument('--different-from', type=Path, metavar='VM', help='require new identifiers on two independent installs')
    parser.add_argument('--layout-only', action='store_true', help='skip the full FFS check')
    opt = parser.parse_args()
    require(os.geteuid() != 0 and os.uname().sysname == 'NetBSD', 'Use an ordinary NetBSD user')
    os.umask(0o077)
    with stopped(opt.guest) as disk:
        offset, length, ids = layout(disk)
        print('Both GPT copies, NetBSD FFS root and swap layout passed.', flush=True)
        count = alternates(disk, offset, length)
        print('Verified', count, 'alternate UFS2EA superblocks.', flush=True)
        if opt.different_from:
            with stopped(opt.different_from) as other:
                old = layout(other)[2]
                require(set(ids).isdisjoint(old), 'A disk, partition or filesystem identifier was reused')
            print('Disk, FFS partition, swap partition and filesystem IDs differ between installations.', flush=True)
        if not opt.layout_only:
            check_copy(disk, offset, length, opt.guest)
    if not opt.layout_only:
        print('Read-only QA target check passed on an isolated partition copy.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit('Stopped. '+str(error))
