"""Restore a verified Git checkout and run the offline drill without an existing repository."""
import argparse
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
checker = runpy.run_path(str(HERE/'check-copy.py'))
check, require = checker['check'], checker['require']
INPUTS = 'bbb1d83af3da08522bd8a9fa1df34fdc3ebe529c583c6881e0a5b7510247c3ba'
TOTAL = (896,6312849691)
ENV = dict(PATH='/usr/pkg/bin:/usr/bin:/bin:/usr/sbin:/sbin', LC_ALL='C', TZ='UTC', HOME='/nonexistent',
           GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null', GIT_ATTR_NOSYSTEM='1',
           GIT_ALLOW_PROTOCOL='file', GIT_NO_REPLACE_OBJECTS='1', GIT_NO_LAZY_FETCH='1', GIT_TERMINAL_PROMPT='0')


def recover(sources, pin, inputs, out, *, archived=False, check_only=False):
    for path in (sources,inputs,out):
        require(path==path.resolve() and re.fullmatch('/[A-Za-z0-9+_./-]+',str(path)),
                'Use simple absolute paths without links')
    require(not os.path.lexists(out) and not any(out.is_relative_to(p) for p in (sources,inputs)),
            'Choose a new directory outside both backups')
    require(not (HERE.parent/'.git').exists() or not out.is_relative_to(HERE.parent),'Work outside the checkout')
    checker['private'](out.parent.stat())
    count,size = check(sources,pin)
    require(count in (17,23) and size<2**30,'Expected eight or eleven source bundles with reference lists')
    require(check(inputs,INPUTS)==TOTAL,'Unexpected input snapshot')
    out.mkdir(mode=0o700)
    # Stage an independent, verified copy. Repository verification needs writable scratch space.
    stage = shutil.copytree(sources,out/'sources',symlinks=True,copy_function=shutil.copyfile)
    require(check(stage,pin)==(count,size),'Staged snapshot changed')
    rev = (stage/'REVISION').read_text().strip()
    require(re.fullmatch('[0-9a-f]{40}',rev),'Expected an exact recovery revision')
    repo = out/'replay'
    git = ['git','-c','core.hooksPath=/dev/null']
    def run(cmd, cwd=repo):
        subprocess.run(cmd,cwd=cwd,env=ENV,check=True)
    run(git+['clone','-q','--no-checkout','--template=','--no-local',stage/'netbsd-cs.bundle',repo],out)
    run(git+['fsck','--full','--strict','--no-progress'])
    run(git+['checkout','-q','--detach',rev])
    head = subprocess.check_output(git+['rev-parse','HEAD'],cwd=repo,env=ENV,text=True).strip()
    require(head==rev,'Recovery revision changed')
    python = [sys.executable,'-IBSu']
    extra = ['--with-research'] if count==23 else []
    run(python+['reproduction/sources.py',stage,'--verify',pin]+extra)
    flags = (['--archived-verifier'] if archived else [])+(['--check-only'] if check_only else [])
    run(python+['reproduction/drill.py',inputs,out/'drill']+flags)
    print('Recovery checks passed for',rev)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('sources',type=Path)
    p.add_argument('pin',help='separately trusted SHA-256 of sources/SHA256 for code you intend to run')
    p.add_argument('inputs',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--archived-verifier',action='store_true',help='use flagged GnuPG only for isolated replay')
    p.add_argument('--check-only',action='store_true',help='skip image, component tests and reports')
    a = p.parse_args()
    if (os.geteuid()==0 or os.uname().sysname!='NetBSD' or os.uname().release!='11.1' or os.uname().machine!='amd64' or
            not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode)):
        p.error('Use an ordinary NetBSD 11.1 amd64 account with python3.13 -IBS')
    os.umask(0o077)
    try:
        recover(a.sources.absolute(),a.pin,a.inputs.absolute(),a.output.absolute(),
                archived=a.archived_verifier,check_only=a.check_only)
    except (ValueError,OSError,RecursionError,subprocess.SubprocessError) as exc:
        sys.exit('Recovery stopped. '+str(exc))
