"""Load the shared build reference for recovery and disconnected guest checks."""
import json
from pathlib import Path
import re

FILES = {'root/usr/sbin/sysinst','root/sbin/mount_mfs','root/sbin/newfs','offline/packages.builds',
         'offline.tar','root/etc/netbsd-cs/INSTALL.SHA256','netbsd-cs.img'}
DIGESTS = {'bundle','native_bundle','cache','seed','reports'}


def load(folder):
    def read(name):
        file = folder/name
        if file.is_symlink() or not file.is_file() or file.stat().st_size > 8192:
            raise ValueError('Unsafe reference file '+name)
        return file.read_bytes().decode('ascii')
    text = read('build-info.json')
    data = json.loads(text)
    if (not isinstance(data,dict) or data.keys()!=DIGESTS|{'revision','objects','outputs'} or
            not isinstance(data['outputs'],dict) or data['outputs'].keys()!=FILES or
            json.dumps(data,sort_keys=True,indent=2)+'\n'!=text):
        raise ValueError('Unexpected build reference format')
    if type(data['objects']) is not int or data['objects']<=0:
        raise ValueError('Invalid Git object count')
    rev = data['revision']
    if not isinstance(rev,str) or not re.fullmatch('[0-9a-f]{40}',rev) or read('REVISION')!=rev+'\n':
        raise ValueError('Inconsistent distribution revision')
    for value in [*(data[name] for name in DIGESTS),*data['outputs'].values()]:
        if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{64}',value):
            raise ValueError('Invalid reference digest')
    if read('SHA256.raw')!='SHA256 (netbsd-cs.img) = '+data['outputs']['netbsd-cs.img']+'\n':
        raise ValueError('Inconsistent image digest')
    return data


REFERENCE = load(Path(__file__).resolve().parents[1]/'artifacts')
