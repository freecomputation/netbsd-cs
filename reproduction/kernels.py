"""Boot GENERIC and both archived MT7921U kernels on disposable copies of an installed QA guest."""
from pathlib import Path
import argparse
import runpy

HERE = Path(__file__).resolve().parent
overlay = runpy.run_path(str(HERE/'overlay.py'))
diagnostics = runpy.run_path(str(HERE/'diagnostics.py'))
require = overlay['require']
BASE = '/usr/local/share/netbsd-cs/offline/'
KERNELS = {'MT7921U':'netbsd.mt7921u','MT7921UPROBE':'netbsd.mt7921u-probe'}


def select(c, ident):
    if ident=='GENERIC':
        return  # Let the normal countdown expire.
    name = KERNELS[ident]
    # During the countdown a trailing return selects the default. Send just
    # SPACE and wait for the interactive prompt before entering a number.
    c.wait(r'Option 1 will be chosen',120,(r'3\. Drop to boot prompt',r'SPACE to stop countdown'))
    c.proc.stdin.write(b' ')
    c.proc.stdin.flush()
    c.answer(r'\nOption: \[1\]:$','3',30,required='3. Drop to boot prompt')
    c.answer(r'\n>$','rndseed /var/db/entropy-file',90)
    c.answer(r'rndseed /var/db/entropy-file[\s\S]*\n>$','boot '+BASE+'projects/kernels/'+name,90)


def boot(qa, work, cmd, env, keys, module, ident):
    log = work/(ident+'.log')
    with log.open('xb') as output,(work/(ident+'.err')).open('xb') as err:
        with overlay['guest'](work,cmd,env,err) as proc:
            c = qa['Console'](proc,module,work,keys,output,ident)
            try:
                select(c,ident)
                c.login('root')
                c.test('sysctl -n kern.version | head -n 1',r'NetBSD 11\.1 \('+ident+r'\) #0:')
                c.test('cat '+BASE+'REVISION',r'\n'+qa['REV']+r'\n')
                if ident=='GENERIC':
                    pins = {name:pin for pin,name in (row.split() for row in
                            (HERE.parent/'build/native/components.txt').read_text().splitlines())}
                    for name in KERNELS.values():
                        c.test('cksum -q -a SHA256 '+BASE+'projects/kernels/'+name,r'\n'+pins[name]+r'\n')
                c.test('test "$(sysctl -n kern.securelevel)" -ge 1')
                c.enter('poweroff')
                c.finish()
            finally:
                c.close()
    counts = diagnostics['read'](log)
    require(not any(counts.values()),'Review guest diagnostics '+str(counts))
    print('PASS',ident,'boot, revision, securelevel and serial checks',flush=True)


def run(args):
    with overlay['session'](args) as (qa,disk,work,keys):
        module = qa['terminal'](work/'terminal')
        base,env = overlay['machine'](qa,work,args.qemu_root)
        cmd = base+overlay['drive'](disk)
        for ident in ('GENERIC',*KERNELS):
            boot(qa,work,cmd,env,keys,module,ident)
    print('PASS three isolated boots with unchanged target metadata')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('tools',type=Path)
    p.add_argument('guest',type=Path)
    p.add_argument('--qemu-root',type=Path)
    run(p.parse_args())
