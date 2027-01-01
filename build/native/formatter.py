"""Build the installer's newfs from the same checked NetBSD 11.1 sources as sysinst."""
import os
from pathlib import Path
import struct
import subprocess
import tempfile

from disk import EPOCH


def patch(path):
    # mkfs keeps UFS2 internally for geometry. Set the on-disk tag on BOTH
    # copies after any byte swap, without changing the in-memory filesystem.
    text = path.read_text()
    swap = '\tif (needswap)\n\t\tffs_sb_swap(&sblock, (struct fs *)iobuf);\n'
    tag = '\tif (eaflag)\n\t\t((struct fs *)iobuf)->fs_magic = FS_UFS2EA_MAGIC;\n'
    if text.count(swap)!=2 or text.count(tag)!=1 or text.count(swap+tag)!=1:
        raise ValueError('unexpected NetBSD newfs source')
    new = tag.replace('= FS_UFS2EA_MAGIC;', '= needswap ?\n\t\t    FS_UFS2EA_MAGIC_SWAPPED : FS_UFS2EA_MAGIC;')
    path.write_text(text.replace(tag,'').replace(swap,swap+new))


def check(binary):
    """Use only new, private regular files. Verify the format and all alternate tags."""
    binary = binary.resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=binary.parent) as directory:
        for fmt, magic in [('2',0x19540119),('2ea',0x19012038)]:
            for order, endian in [('le','<'),('be','>')]:
                name = fmt+'-'+order+'.ffs'
                subprocess.run([binary,'-F','-V0','-B',order,'-O',fmt,'-s','262144',name],
                               cwd=directory,check=True)
                with (Path(directory)/name).open('rb') as fs:
                    fs.seek(65536)
                    sb = fs.read(8192)
                    def field(offset):
                        return struct.unpack_from(endian+'I',sb,offset)[0]
                    groups, frag, stride = field(44),field(52),field(188)
                    if field(1372)!=magic or not 2<=groups<=256 or not frag or not stride:
                        raise ValueError('unexpected test filesystem')
                    for i in range(groups):
                        fs.seek((i*stride+field(8))*frag+1372)
                        if fs.read(4)!=sb[1372:1376]:
                            raise ValueError('alternate superblock format differs')
                result = subprocess.run(['/sbin/fsck_ffs','-F','-f','-n',name],cwd=directory,
                                        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
                if result.returncode or '?' in result.stdout or 'UNRESOLVED' in result.stdout or \
                        any(f'Phase {n}' not in result.stdout for n in range(1,6)):
                    raise ValueError('newfs check failed for '+name+'\n'+result.stdout)
                print('Checked',fmt,order,groups,'alternate superblocks')


def build(src):
    directory = src/'sbin/newfs'
    patch(directory/'mkfs.c')
    subprocess.run(['make','-j2','MAKECONF=/dev/null',f'NETBSDSRCDIR={src}',
                    'MKREPRO=yes',f'MKREPRO_TIMESTAMP={EPOCH}','BUILDSEED=netbsd-cs-11.1','all'],
                   cwd=directory,check=True,
                   env=dict(os.environ,SOURCE_DATE_EPOCH=str(EPOCH),TZ='UTC',LC_ALL='C'))
    binary = directory/'newfs'
    if str(src).encode() in binary.read_bytes():
        raise ValueError('build path embedded in newfs')
    check(binary)
    return binary
