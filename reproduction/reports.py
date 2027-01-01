#!/usr/pkg/bin/python3.13
"""Regenerate the reviewed NetBSD-CS software catalog, evidence tables and CycloneDX XML."""
from pathlib import Path
import argparse
import os
import runpy
import shutil
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
restore = runpy.run_path(str(HERE/'restore.py'))
common, require, digest = (restore[k] for k in ('common','require','digest'))
SOURCES = '20561abf43ef02257fd9bc7644ecf474bb250e70bc9d9ef87016f3f5a56d4203'
SEED = '96d947f15a4d14d0a44b093bcb3370e2e133aa48c283e22c2b3d0e7b5af439b2'
REPORTS = 'c2457954191a982dd3b91e958588b7c4fddedea1916e50ab3de1ad90b6b5afa7'
ENV = dict(common['ENV'],PATH='/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/bin:/usr/sbin:/sbin')


def ledger(base, names, filename='SHA256', expected=None):
    path = base/filename
    with path.open('xb') as f:
        f.write(restore['manifest'](base,names))
    if expected:
        require(digest(path)==expected,'Different '+filename+' for '+base.name)


def sources(out, saved):
    root = 'https://cdn.netbsd.org/pub/pkgsrc/pkgsrc-2026Q4/'
    files = {'quarterly/SHA512.bz2':common['QUARTER']+'SHA512.bz2',
             'schema/bom-1.6.xsd':'https://cyclonedx.org/schema/bom-1.6.xsd',
             'schema/spdx.xsd':'https://cyclonedx.org/schema/spdx'}
    for name in ('pkgsrc-2026Q4.tar.xz','pkgsrc-2026Q4.tar.xz.SHA1'):
        files['pkgsrc/'+name] = root+name
    for name in ('Makefile','Makefile.common','PLIST','distinfo'):
        files['pkgsrc/updates/devel/glib2/'+name] = root+'pkgsrc/devel/glib2/'+name
    for key, url in files.items():
        path = out/key
        path.parent.mkdir(parents=True,exist_ok=True)
        limit = 80000000 if key.endswith('.xz') else 4000000
        if saved:
            source = saved/key
            require(source.resolve()==source and source.is_file() and source.stat().st_size<=limit,
                    'Missing or unsafe input '+key)
            shutil.copyfile(source,path)
        else:
            subprocess.run(['curl','-q','--proto','=https','--proto-redir','=https','--location',
                            '--max-redirs','4','--max-filesize',str(limit),'--max-time','300',
                            '--silent','--show-error','--fail','--output',path,url],env=ENV,check=True)
        require(path.stat().st_size<=limit,'Unexpected file size '+key)
    ledger(out,sorted(files),'SHA256.sources',SOURCES)
    for folder in ('schema','pkgsrc'):
        ledger(out/folder,sorted(k.split('/',1)[1] for k in files if k.startswith(folder+'/')))
    print('Verified nine additional inputs.',flush=True)


def freeze(cache, out):
    seed = out/'seed'
    (out/'checked').rename(seed)
    shutil.copyfile(out/'netbsd-cs.bundle',seed/'netbsd-cs.bundle')
    shutil.copyfile(out/'source/build/native/rebuild.sh',seed/'rebuild.sh')
    for line in (out/'cache.SHA256').read_text().splitlines():
        name = line.split('(',1)[1].split(')',1)[0]
        path = seed/'cache'/name
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(cache/name,path)
    names = sorted(p.relative_to(seed).as_posix() for p in seed.rglob('*') if p.is_file())
    ledger(seed,names,expected=SEED)
    print('Verified the independent seed and canonical Git bundle.',flush=True)


def reports(out):
    def run(name,*args,output=None,status=0):
        print('Running',name,flush=True)
        cmd = [sys.executable,'-IBSu',name+'.py',*args]
        if output:
            with (out/output).open('xb') as f:
                result = subprocess.run(cmd,cwd=out,env=ENV,stdout=f)
        else:
            result = subprocess.run(cmd,cwd=out,env=ENV)
        require(result.returncode==status,'Unexpected result from '+name)
    for path in (HERE/'artifacts').iterdir():
        if path.suffix=='.py' or path.name in ('REVISION','SHA256.raw'):
            shutil.copyfile(path,out/path.name)
    (out/'validation').mkdir()
    run('inventory','seed','catalog')
    run('review-software','source','seed/cache','review')
    ledger(out,['REVISION','SHA256.raw','seed/SHA256','catalog/SHA256','review/SHA256'],'SHA256.inputs')
    run('verify-base','--manifest','base-reference')
    run('coverage',output='validation/planned-software.tsv')
    # The original signed data flags optional packages. Require that same outcome and report digest.
    run('audit-catalog',output='validation/frozen-audit.txt',status=1)
    run('quarterly','--list',output='quarterly/selected.SHA512')
    ledger(out/'quarterly',['SHA512.bz2','selected.SHA512'])
    run('advisory-impact',output='validation/advisory-impact.tsv')
    run('recipe-check','recipes')
    run('license-evidence','licenses')
    run('distfiles','--write','distfiles')
    run('package-policy','--write','policy')
    for name in ('package-policy.tsv','program-settings.tsv'):
        (out/'policy'/name).rename(out/'validation'/name)
    (out/'policy').rmdir()
    run('bom','--schema','netbsd-cs.cdx.xml')
    groups = 'base-reference catalog distfiles licenses pkgsrc quarterly recipes review schema'.split()
    names = [group+'/SHA256' for group in groups]+['netbsd-cs.cdx.xml']
    names.extend('validation/'+path.name for path in (out/'validation').iterdir())
    ledger(out,sorted(names),'SHA256.reports',REPORTS)
    print('All reports match. The frozen audit has 31 affected optional versions.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('cache',type=Path)
    p.add_argument('output',type=Path,help='new private directory outside the checkout')
    choice = p.add_mutually_exclusive_group(required=True)
    choice.add_argument('--saved',type=Path,help='local directory containing pkgsrc, quarterly and schema')
    choice.add_argument('--download',action='store_true',help='retrieve the nine additional inputs over HTTPS')
    p.add_argument('--archived-verifier',action='store_true',help='use the archived GnuPG in isolation after review')
    args = p.parse_args()
    require(os.geteuid()!=0 and os.uname().sysname=='NetBSD' and os.uname().release=='11.1' and
            os.uname().machine=='amd64' and sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,
            'Use an ordinary NetBSD 11.1 amd64 account with python3.13 -IBS')
    os.umask(0o077)
    cache,out = args.cache.absolute(),args.output.absolute()
    restore['rebuild'](cache,out,args.archived_verifier,True)
    sources(out,args.saved.resolve(strict=True) if args.saved else None)
    freeze(cache,out)
    reports(out)


if __name__=='__main__':
    try:
        main()
    except (ValueError,KeyError,OSError,tarfile.TarError,subprocess.SubprocessError) as exc:
        sys.exit('Review stopped. '+str(exc))
