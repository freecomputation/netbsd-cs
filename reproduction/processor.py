"""Check the archived scientific Python stack on four emulated CPU models."""
from pathlib import Path
import argparse
import re
import runpy

HERE = Path(__file__).resolve().parent
overlay = runpy.run_path(str(HERE/'overlay.py'))
diagnostics = runpy.run_path(str(HERE/'diagnostics.py'))
require = overlay['require']
MODELS = {'core2duo': False, 'Penryn': False, 'Nehalem': True, 'max': True}
FEATURES = {'SSE3','SSSE3','CX16','SSE41','SSE42','POPCNT','LAHF'}
MODULES = ('numpy','scipy.linalg','contourpy','matplotlib.pyplot')


def verify(text, model):
    groups = re.findall(r'^cpu0: features[13] 0x[0-9a-f]+<([^>]+)>', text, re.M)
    flags = set(','.join(groups).split(','))
    require({'SSE3','SSSE3','CX16','LAHF'} <= flags, 'Incomplete CPU identification')
    missing = FEATURES-flags
    require((not missing) == MODELS[model], 'Unexpected CPU feature set')
    count = text.count('NumPy was built with baseline optimizations')
    require(count == (len(MODULES) if missing else 0), 'Unexpected NumPy diagnostics')
    return sorted(missing)


def exercises(c, model):
    c.login('root')
    c.test('cpuctl identify 0 | grep features')
    c.test('pkg_info -e py313-numpy-2.5.5')
    c.test("su -l student -c 'Rscript --vanilla -e \"stopifnot(6*7==42)\"'")
    c.test("su -l student -c 'python3.13 -c \"import sympy\"'")
    supported = MODELS[model]
    for module in MODULES:
        cmd = f"su -l student -c 'MPLBACKEND=Agg python3.13 -c \"import {module}\"'"
        c.test(cmd, None if supported else r'\(X86_V2\)', status=0 if supported else 1)
    c.enter('poweroff')
    c.finish()


def run(args):
    with overlay['session'](args) as (qa,disk,work,keys):
        marker = disk.parent/'optional.passed'
        qa['plain'](marker,41,True)
        require(marker.read_bytes()==(qa['REV']+'\n').encode(),'Complete the optional phase first')
        module = qa['terminal'](work/'terminal')
        base,env = overlay['machine'](qa,work,args.qemu_root)
        for model in MODELS:
            cmd = base+overlay['drive'](disk)
            cmd[cmd.index('-cpu')+1] = model
            log = work/(model+'.log')
            with log.open('xb') as output,(work/(model+'.err')).open('xb') as err:
                with overlay['guest'](work,cmd,env,err) as proc:
                    c = qa['Console'](proc,module,work,keys,output,model)
                    try:
                        exercises(c,model)
                    finally:
                        c.close()
            require(not any(diagnostics['read'](log).values()),'Review guest disk and kernel diagnostics')
            missing = verify(log.read_text(encoding='ascii',errors='ignore'),model)
            result = 'expected X86_V2 refusal, missing '+','.join(missing) if missing else 'all imports succeeded'
            print('PASS',model,result,flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tools',type=Path)
    parser.add_argument('guest',type=Path)
    parser.add_argument('--qemu-root',type=Path)
    run(parser.parse_args())
