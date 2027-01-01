"""Verify a private input backup offline and rehearse recovery without booting a guest."""
import argparse
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve().parent
common = runpy.run_path(str(HERE/'prepare.py'))
require = common['require']
ENV = dict(common['ENV'],PATH='/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/bin:/usr/sbin:/sbin:/usr/X11R7/bin')


def check_paths(saved, out):
    for path in (saved,out):
        require(path==path.resolve() and re.fullmatch('/[A-Za-z0-9+_./-]+',str(path)) and
                not path.is_relative_to(HERE.parent),'Use canonical absolute paths outside the checkout')
    require(not os.path.lexists(out) and not out.is_relative_to(saved),'Choose a new, separate directory')
    for path in (saved,out.parent):
        st = path.lstat()
        require(path.is_dir() and st.st_uid==os.geteuid() and not st.st_mode & 0o077,
                'Use private directories you own')


def drill(saved, out, archived, check_only):
    check_paths(saved,out)
    def run(script,*args):
        print('Running',script,flush=True)
        subprocess.run([sys.executable,'-IBSu',HERE/script,*args],cwd=HERE.parent,env=ENV,check=True)
    flags = ['--archived-verifier'] if archived else []
    cache = saved/'artifacts/seed/cache'
    build = out/'build'
    reports = out/'reports'
    for name in ('test','test-artifacts','test-ffs','test-inputs','test-media','test-preserve',
                 'test-sources','test-copy','test-drill','test-compile','test-console','test-installed','test-cli',
                 'test-overlay','test-processor','test-x200','test-recover','host/test-archives','host/test-kernel'):
        run(name+'.py')
    run('preserve.py',saved,'--verify')
    out.mkdir(mode=0o700)
    run('prepare.py',out/'tools','--saved',saved,'--with-base')
    if check_only:
        run('restore.py',cache,build,'--check-only',*flags)
        print('Checked saved inputs, sources, signatures and guest tools. Image and reports skipped.')
        return
    run('components.py',cache)
    run('restore.py',cache,build,*flags)
    run('artifacts/check-filesystem.py',build/'image/netbsd-cs.img',out)
    run('reports.py',cache,reports,'--saved',saved/'artifacts',*flags)
    run('registrations.py',reports)
    run('settings.py',reports)
    run(build/'source/tests/protected-programs.py',reports)
    run('preserve.py',saved,'--verify')
    print('Offline image, filesystem, guest tools, component tests and review records verified.')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('saved',type=Path,help='verified offline inputs from preserve.py')
    p.add_argument('output',type=Path,help='new directory under a private parent')
    p.add_argument('--archived-verifier',action='store_true',help='use flagged GnuPG only for isolated replay')
    p.add_argument('--check-only',action='store_true',help='skip image, component tests and review reports')
    args = p.parse_args()
    if (os.geteuid()==0 or os.uname().sysname!='NetBSD' or os.uname().release!='11.1' or
            os.uname().machine!='amd64' or not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode)):
        p.error('Use an ordinary NetBSD 11.1 amd64 account with python3.13 -IBS')
    os.umask(0o077)
    try:
        drill(args.saved,args.output,args.archived_verifier,args.check_only)
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        sys.exit('Recovery drill stopped. '+str(exc))
