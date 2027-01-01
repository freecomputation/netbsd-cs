"""Count selected kernel diagnostics in a stopped QA guest without printing private serial text."""
import argparse
import os
from pathlib import Path
import re
import runpy
import stat
import sys

target = runpy.run_path(str(Path(__file__).resolve().parent/'qa/verify-target.py'))
require = target['require']
LIMIT = 64*1024**2
PATTERNS = {
    'lost interrupts': rb'lost interrupt',
    'DMA errors': rb'DMA error (?:reading|writing)',
    'corrected transfers': rb'soft error \(corrected\)',
    'I/O errors': rb'(?:I/O error|uncorrectable error)',
    'kernel failures': rb'(?<![a-z])panic:|fatal trap',
}


def scan(data):
    return {key:sum(1 for _ in re.finditer(pattern,data,re.I)) for key,pattern in PATTERNS.items()}


def read(path):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_nlink==1 and
            not st.st_mode & 0o077 and 0<st.st_size<=LIMIT,'Expected a private serial log')
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        require(os.path.samestat(st,os.fstat(f.fileno())),'Serial log replaced')
        data = f.read(st.st_size+1)
    end = path.lstat()
    require(os.path.samestat(st,end) and st.st_mtime_ns==end.st_mtime_ns and
            st.st_size==end.st_size==len(data),'Serial log changed')
    return scan(data)


def check(vm):
    require(vm==vm.resolve(),'Use a canonical guest path')
    with target['stopped'](vm):
        logs = sorted(vm.glob('*.log'))
        require(logs,'No serial logs found')
        totals = dict.fromkeys(PATTERNS,0)
        for path in logs:
            for name,count in read(path).items():
                totals[name] += count
    print('Serial logs checked',len(logs))
    for name,value in totals.items():
        print(name,value)
    return int(any(totals.values()))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('guest',type=Path)
    args = p.parse_args()
    if os.geteuid()==0:
        p.error('Use the ordinary account that ran the test')
    try:
        sys.exit(check(args.guest.absolute()))
    except (ValueError,OSError):
        p.error('Check that the guest is stopped and its directory, disk and serial logs are private and intact')
