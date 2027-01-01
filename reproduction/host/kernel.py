"""Compare root-owned kernel and firmware files with independently trusted digests."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

KERNELS = {
    'generic':'dab2ca37f505ecb3a4834a7eeab3f7c98c0c02021fdd92193bc8c99d4b370a0e',
    'station':'969c9e577324062374144d0e2ef7926f47dd878a3d5fb50a4218f9936700faf9',
    'probe':'331673ef05d940c6d6dff173b3ce684ac17a88a41d33042c18e5e582072caf79',
}
FIRMWARE = {
    'WIFI_MT7961_patch_mcu_1_2_hdr.bin':'a276c06c2b772adb50b86639d33c82824ff4c21d617feb78caea74c040b873f6',
    'WIFI_RAM_CODE_MT7961_1.bin':'b94217a951518a9c14095765f367bc5dd7698f2dc033941d6f18fc2ebd6a2ab9',
    'LICENCE.mediatek':'a90d3f66704d85889945fec5525ea77622549da83aced1aac99828383f8f1805',
}
ARCHIVE = 'usr/local/share/netbsd-cs/offline/projects/kernels/'
LIMIT = 64*1024**2


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def inspect(root, relative, pin, uid=0):
    parts = relative.split('/')
    require(all(re.fullmatch('[a-zA-Z0-9_.+-]+',p) and p not in ('.','..') for p in parts),'Unsafe path')
    p = root
    for part in parts:
        st = p.lstat()
        require(stat.S_ISDIR(st.st_mode) and st.st_uid==uid and not st.st_mode&0o022,'Unsafe directory')
        p = p/part
    before = p.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_uid==uid and not before.st_mode&0o7022 and
            0<before.st_size<=LIMIT,'Unsafe file')
    def identity(st):
        return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        require(identity(before)==identity(os.fstat(f.fileno())),'File replaced')
        data = f.read(LIMIT+1)
        require(identity(before)==identity(os.fstat(f.fileno()))==identity(p.lstat()),'File changed')
    require(len(data)==before.st_size and hashlib.sha256(data).hexdigest()==pin,'Digest mismatch')
    return data


def selected(name, version, expected):
    relative = name.removeprefix('/')
    require(re.fullmatch('(?:'+re.escape(ARCHIVE)+r')?netbsd(?:[._+-][a-zA-Z0-9._+-]+)?',relative),
            'Unrecognized boot path')
    pin = KERNELS.get(expected,expected)
    require(re.fullmatch('[0-9a-f]{64}',pin),'Expected a known selection or a SHA-256 digest')
    data = inspect(Path('/'),relative,pin)
    require(version.startswith(b'NetBSD 11.1 (') and len(version)>24 and version in data,
            'Running version string differs')


def audit(expected, firmware):
    def query(name):
        return subprocess.check_output(['/sbin/sysctl','-n',name],env={'LC_ALL':'C'}).rstrip(b'\n')
    inspect(Path('/'),'netbsd',KERNELS['generic'])
    print('Stock GENERIC file matches.')
    selected(query('machdep.booted_kernel').decode('ascii'),query('kern.version'),expected)
    print('Selected kernel file matches the expected digest and contains the running version string.')
    if firmware:
        for name,pin in FIRMWARE.items():
            inspect(Path('/'),'libdata/firmware/mt7921u/'+name,pin)
        print('Both firmware files and the license match.')
    require(int(query('kern.securelevel'))>=1,'Securelevel is below one.')
    print('Securelevel is at least one.')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--expect',default='generic',help='generic, station, probe or independently trusted SHA-256')
    p.add_argument('--firmware',action='store_true',help='also verify the installed MT7921U firmware')
    args = p.parse_args()
    if os.geteuid()==0 or os.uname().sysname!='NetBSD' or os.uname().machine!='amd64':
        p.error('Use an ordinary NetBSD amd64 account')
    try:
        audit(args.expect,args.firmware)
    except (OSError,subprocess.SubprocessError,UnicodeError):
        sys.exit('Review incomplete. Check file access, boot path and sysctl support.')
    except ValueError as exc:
        sys.exit('Review required. '+str(exc))
