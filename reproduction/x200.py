"""Check or preview the NetBSD-CS USB image without opening a destination disk."""
from pathlib import Path
import argparse
import hashlib
import os
import stat
import subprocess
import sys

SIZE = 7516192768
PIN = 'dd9e4a95233475bf1d79cf75e5f45a25882561d7014eb9b5c825d3df240a991d'


def check(stream, size=SIZE, pin=PIN):
    digest = hashlib.sha256()
    left = size
    while left:
        chunk = stream.read(min(left, 2**20))
        if not chunk:
            raise ValueError('Incomplete image or USB read')
        digest.update(chunk)
        left -= len(chunk)
    if digest.hexdigest() != pin:
        raise ValueError('SHA-256 mismatch. Stop before booting or writing.')
    print('Verified',size,'bytes with SHA-256',pin,flush=True)


def preview(fd):
    # Use the checked open file on NetBSD. No paths from user input enter QEMU.
    if os.geteuid()==0 or os.uname().sysname!='NetBSD' or fd<3:
        raise ValueError('Run the preview as a regular user on NetBSD')
    return ['qemu-system-x86_64','-no-user-config','-nodefaults','-machine','pc','-accel','tcg',
            '-cpu','Penryn','-m','2048','-nic','none','-no-reboot','-display','sdl','-device','VGA',
            '-monitor','none','-serial','none','-parallel','none',
            '-object','rng-random,filename=/dev/urandom,id=rng0','-device','virtio-rng-pci,rng=rng0',
            '-blockdev',f'driver=file,filename=/dev/fd/{fd},read-only=on,node-name=stick',
            '-blockdev','driver=raw,file=stick,read-only=on,node-name=media',
            '-device','usb-ehci,id=ehci','-device','usb-storage,bus=ehci.0,drive=media,bootindex=1,removable=true']


def image(path, boot):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size!=SIZE:
        raise ValueError('Choose the 7 GiB raw image file')
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        fd = f.fileno()
        if not os.path.samestat(before,os.fstat(fd)):
            raise ValueError('Image replaced during open')
        check(f)
        end = os.fstat(fd)
        if end.st_size!=SIZE or end.st_mtime_ns!=before.st_mtime_ns:
            raise ValueError('Image changed during verification')
        if boot:
            f.seek(0)
            cmd = preview(fd)
            print('USB preview only. Close the window at the sysinst prompt.',flush=True)
            subprocess.run(cmd,pass_fds=(fd,),check=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('check','preview','readback'))
    parser.add_argument('file',nargs='?',type=Path)
    args = parser.parse_args()
    try:
        if args.action=='readback':
            if args.file or sys.stdin.isatty():
                parser.error('Pipe the first 7168 MiB from the USB stick into readback')
            check(sys.stdin.buffer)
        else:
            if not args.file:
                parser.error('Supply the path to netbsd-cs.img')
            image(args.file,args.action=='preview')
    except (ValueError,OSError,subprocess.SubprocessError) as error:
        sys.exit(str(error))
