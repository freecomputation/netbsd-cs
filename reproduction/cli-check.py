"""Compare clean CLI builds without exporting compiler logs or machine paths."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

RECORDS = {
    'compiler-artifact':(1305,'4a6f610c3529dad317d09817a9240c9cd748cb3993a9dbd3f2a9de84b4d8debc'),
    'build-script-executed':(115,'d8143682202e470ba8cd884109ca6a0c117bae762fc15e84aecf9c488cae6a38'),
}
FILES = {
    'work/upstream/codex-rs/Cargo.lock':'21869f690120fa0e71c95b6cea0b3751b1380eebd21fe5189787c2d7c009a8db',
    'work/target/release/codex':'fde2510d812b93ec7f5bdb8d7b5d5f88442fe75031dc721d9bf767926e1c549f',
    'out/codex-media.tar.gz':'6f98a438a64ee7fdc26e2225b2b29e63061bdc34d929bd4b14c3c5227b0d79f5',
}


def require(test, message):
    if not test:
        raise ValueError(message)


def records(root):
    path = root/'work/artifacts.jsonl'
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<32*1024**2,'Invalid Cargo report')
    groups = {name:[] for name in RECORDS}
    finished = False
    with path.open(encoding='utf-8') as f:
        for line in f:
            require(not finished and line.endswith('\n'),'Unexpected trailing or incomplete record')
            row = json.loads(line.replace(str(root)+'/', '/BUILD/'))
            kind = row['reason']
            if kind=='build-finished':
                require(row['success'] is True,'Compilation failed')
                finished = True
            else:
                require(kind in groups and row.get('fresh',False) is False,'Unexpected event or reused artifact')
                groups[kind].append(json.dumps(row,sort_keys=True,separators=(',',':'))+'\n')
    require(finished,'Build did not finish')
    return {k:(len(v),hashlib.sha256(''.join(sorted(v)).encode()).hexdigest()) for k,v in groups.items()}


def check(roots):
    for root in roots:
        require(root.resolve()==root and root.is_dir(),'Use the original absolute build paths')
        summary = records(root)
        for name,pair in RECORDS.items():
            require(summary[name]==pair,'Different normalized Cargo records for '+name)
            print(pair[0],name,pair[1])
    for key,pin in FILES.items():
        paths = [root/key for root in roots]
        require(all(p.is_file() and not p.is_symlink() for p in paths) and
                (len(paths)==1 or not paths[0].samefile(paths[1])),'Expected independent files for '+key)
        with paths[0].open('rb') as f,paths[-1].open('rb') as other:
            h = hashlib.sha256()
            while True:
                data = f.read(1024**2)
                if len(paths)==2:
                    require(data==other.read(1024**2),'Different bytes for '+key)
                if not data:
                    break
                h.update(data)
        require(h.hexdigest()==pin,'Expected a different digest for '+key)
        print(key,pin)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('first',type=Path)
    p.add_argument('second',nargs='?',type=Path)
    args = p.parse_args()
    try:
        check([x.absolute() for x in (args.first,args.second) if x])
    except (KeyError,OSError,TypeError,ValueError) as exc:
        sys.exit('Check failed. '+str(exc))
