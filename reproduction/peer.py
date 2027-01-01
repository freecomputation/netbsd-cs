"""Prepare a disposable Linux Communicator peer with private, per-trial keys."""
from pathlib import Path
import argparse
import hashlib
import io
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
BASE = 'alpine-minirootfs-3.25.1-x86_64.tar.gz'
URL = 'https://dl-cdn.alpinelinux.org/alpine/v3.25/'
SOURCES = 'c951f09bba791cf61e190cd476c76db503ab32fcd0c71eca7f91422656fee0c6'
CLIENT = '0120ac399a30b76e4b2972067485a08f82ea7f89bc8880737629d04f501e2c5e'
KERNEL = 'd451c18382697c9c004c51b47f3123ad74c3c3cac9eb381768262f6e08bde413'
PACKAGES = """
acl-libs-2.3.2-r1 binutils-2.45.1-r1 coreutils-9.11-r3 coreutils-env-9.11-r3
coreutils-fmt-9.11-r3 coreutils-sha512sum-9.11-r3 gcc-15.2.0-r9 gmp-6.3.0-r4 isl26-0.26-r2
jansson-2.15.1-r0 kmod-34.4-r0 libatomic-15.2.0-r9 libattr-2.5.2-r2 libbz2-1.0.8-r6
libedit-20260512.3.1-r0 libexpat-2.11.0-r0 libffi-3.8.3-r0 libgcc-15.2.0-r9
libgcc-static-15.2.0-r9 libgomp-15.2.0-r9 libncursesw-6.6_p20261114-r0
libpanelw-6.6_p20261114-r0 libstdc++-15.2.0-r9 linux-virt-7.3.11-r0 make-4.4.1-r4
mpc1-1.3.1-r1 mpdecimal-4.0.1-r0 mpfr4-4.2.2-r0 musl-1.2.6-r9 musl-dev-1.2.6-r9
ncurses-terminfo-base-6.6_p20261114-r0 openssh-client-common-10.6_p2-r0
openssh-client-default-10.6_p2-r0 openssh-keygen-10.6_p2-r0 openssh-server-10.6_p2-r0
openssh-server-common-10.6_p2-r0 python3-3.14.11-r0 python3-pycache-pyc0-3.14.11-r0
readline-8.3.3-r1 skalibs-libs-2.16.0.0-r0 sqlite-libs-3.54.1-r2 utmps-libs-0.1.3.4-r1
xz-libs-5.8.5-r0 zstd-libs-1.6.0-r1
""".split()
SERVER = """ListenAddress 192.0.2.2
Port 22
HostKey /server-key
AllowUsers lctest
PermitRootLogin no
PermitEmptyPasswords no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
AuthenticationMethods publickey
DisableForwarding yes
AllowAgentForwarding no
PermitTTY no
PermitUserRC no
X11Forwarding no
ForceCommand /usr/local/libexec/lc-guest
LogLevel ERROR
"""
CONFIG = """Host lc-linux
    HostName 192.0.2.2
    User lctest
    IdentitiesOnly yes
    IdentityFile ~/.ssh/id_ed25519
    StrictHostKeyChecking yes
    UpdateHostKeys no
    ClearAllForwardings yes
"""
ENV = dict(HOME='/nonexistent',PATH='/usr/pkg/bin:/usr/bin:/bin',LC_ALL='C',TZ='UTC')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def acquire(cache, saved):
    checks = []
    for name in [BASE]+[n+'.apk' for n in PACKAGES]:
        dest = cache/name if name==BASE else cache/'repo/x86_64'/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        if saved:
            path = saved/dest.relative_to(cache)
            require(path==path.resolve() and path.is_file() and path.stat().st_size<70000000,'Missing or unsafe '+name)
            shutil.copyfile(path,dest)
        else:
            url = URL+('releases/x86_64/' if name==BASE else 'main/x86_64/')+name
            subprocess.run(['curl','-q','-fsSL','--proto','=https','--proto-redir','=https','--retry','3',
                            '--max-time','300','--max-filesize','70000000','-o',dest,url],check=True,env=ENV)
        with dest.open('rb') as f:
            checks.append(hashlib.file_digest(f,'sha256').hexdigest()+'  '+name+'\n')
    data = ''.join(checks).encode('ascii')
    require(hashlib.sha256(data).hexdigest()==SOURCES,'Alpine inputs differ')
    (cache/'inputs.txt').write_bytes(data)
    print('Verified Alpine root and 44 packages.',flush=True)


def image(out, cache, keys, lc):
    seen = set()
    def entry(name, data=b'', mode=0o100644, major=0, minor=0):
        path = Path(name)
        require(not path.is_absolute() and '..' not in path.parts,'Unexpected path')
        if path==Path('.') or path in seen:
            return
        entry(path.parent,b'',0o040755)
        seen.add(path)
        label = os.fsencode(path)+b'\0'
        fields = (len(seen),mode,0,0,1,1796083200,len(data),0,0,major,minor,len(label),0)
        file.write(b'070701'+b''.join(b'%08x'%n for n in fields)+label)
        file.write(bytes(-file.tell()%4))
        file.write(data)
        file.write(bytes(-file.tell()%4))
    def pack(tar, m):
        if m.isdir():
            entry(m.name,b'',stat.S_IFDIR|m.mode)
        elif m.issym():
            entry(m.name,m.linkname.encode(),stat.S_IFLNK|0o777)
        elif m.isreg() or m.islnk():
            entry(m.name,tar.extractfile(m).read(),stat.S_IFREG|m.mode)
        else:
            raise ValueError(m.name)
    with (out/'guest.cpio').open('xb') as file:
        with tarfile.open(cache/BASE) as tar:
            for m in tar:
                if Path(m.name)!=Path('etc/apk/repositories'):
                    pack(tar,m)
        entry('dev/console',b'',0o020600,5,1)
        entry('dev/null',b'',0o020666,1,3)
        entry('lc-qa')
        entry('init',(HERE/'peer-init.sh').read_bytes(),0o100755)
        entry('server-key',(keys/'server').read_bytes(),0o100600)
        entry('enable.pub',b'restrict,command="/usr/local/libexec/lc-guest" '+(keys/'client.pub').read_bytes())
        entry('sshd.conf',SERVER.encode())
        entry('lc.tar',lc)
        for path in sorted((cache/'repo/x86_64').glob('*.apk')):
            data = path.read_bytes()
            if not path.name.startswith('linux-virt-'):
                entry('repo/'+path.name,data)
                continue
            for _ in range(2):
                stream = zlib.decompressobj(wbits=31)
                stream.decompress(data)
                data = stream.unused_data
            with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as tar:
                kernel = tar.extractfile('boot/vmlinuz-virt').read()
                require(hashlib.sha256(kernel).hexdigest()==KERNEL,'Unexpected Linux kernel')
                (out/'vmlinuz-virt').write_bytes(kernel)
                for m in tar:
                    if m.name.startswith('lib/modules/') and not m.name.endswith('/vmlinuz'):
                        pack(tar,m)
        entry('TRAILER!!!')
        file.write(bytes(-file.tell()%512))
    with tarfile.open(out/'client.tar','x:') as tar:
        for name,data in [('id_ed25519',(keys/'client').read_bytes()),('config',CONFIG.encode()),
                          ('known_hosts',b'192.0.2.2 '+(keys/'server.pub').read_bytes()),('lc.tar',lc)]:
            member = tarfile.TarInfo(name)
            member.mode,member.size = 0o600,len(data)
            tar.addfile(member,io.BytesIO(data))


def build(client, out, saved):
    require(out==out.resolve() and not os.path.lexists(out) and not out.is_relative_to(HERE.parent) and
            not (saved and out.is_relative_to(saved)),'Use a new private output outside Git and the saved inputs')
    require(client.is_file() and client==client.resolve() and client.stat().st_size<2**20,'Supply a regular lc.tar')
    lc = client.read_bytes()
    require(hashlib.sha256(lc).hexdigest()==CLIENT,'Wrong client archive')
    out.mkdir(mode=0o700)
    cache = out/'cache'
    acquire(cache,saved)
    with tempfile.TemporaryDirectory(dir=out) as name:
        for role in ('server','client'):
            subprocess.run(['/usr/bin/ssh-keygen','-q','-t','ed25519','-N','','-C','lc-qa','-f',Path(name)/role],
                           env=ENV,check=True)
        image(out,cache,Path(name),lc)
    print('Prepared private guest and client. Keep both off Git and use only an isolated link.')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('client',type=Path)
    p.add_argument('output',type=Path)
    choice = p.add_mutually_exclusive_group(required=True)
    choice.add_argument('--saved',type=Path)
    choice.add_argument('--download',action='store_true')
    args = p.parse_args()
    if os.geteuid()==0 or not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        p.error('Use an ordinary account with python3.13 -IBS')
    os.umask(0o077)
    try:
        build(args.client.absolute(),args.output.absolute(),args.saved.resolve(strict=True) if args.saved else None)
    except (ValueError,OSError,tarfile.TarError,subprocess.SubprocessError) as exc:
        sys.exit('Peer preparation stopped. '+str(exc))
