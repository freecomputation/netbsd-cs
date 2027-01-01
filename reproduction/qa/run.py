#!/usr/pkg/bin/python3.13
"""Rehearse NetBSD-CS offline using a new private QEMU disk. Never attach a host disk."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import secrets
import selectors
import shutil
import socket
import stat
import subprocess
import sys
import tarfile
import tempfile
import time

HERE = Path(__file__).resolve().parent
KIT = HERE.parent / 'artifacts'
REFERENCE = runpy.run_path(str(HERE/'record.py'))['REFERENCE']
REV = REFERENCE['revision']
RAW = REFERENCE['outputs']['netbsd-cs.img']
# A QA kit reconstructed from Git has a canonical pack. The original offline
# seed has a separate pin. Both must identify exactly REV at HEAD.
SOURCE = HERE/'inputs/netbsd-cs.bundle'
if os.path.lexists(SOURCE):
    BUNDLE = REFERENCE['bundle']
else:
    SOURCE = KIT/'seed/netbsd-cs.bundle'
    BUNDLE = REFERENCE['native_bundle']
BASE = 'db3d6a3724f500ff5bdac04e0fcec4e674ed1f6a823c34e7382a7b9811501010'
FOUNDATION = 'b2f51541a118fe85164a8324b884a85801588efcfe6aa599db91fd1c7edaeeeb'
TERMINAL = {
    'py313-pyte-0.8.2nb2.tgz': '5faa4829372bee51dbda33252afb1296c9697eefc8fffe42c6dbcf730ee09371',
    'py313-wcwidth-0.9.6.tgz': '973a8657021794689b13542e4a104befc1ffcd5f27f5b3304ef00425e1864245',
}
GIB = 1024**3
ENV = {'PATH': '/bin:/sbin:/usr/bin:/usr/sbin:/usr/pkg/bin:/usr/pkg/sbin', 'LC_ALL': 'C', 'TZ': 'UTC',
       'HOME':'/nonexistent', 'GIT_CONFIG_NOSYSTEM':'1', 'GIT_CONFIG_GLOBAL':'/dev/null', 'GIT_ALLOW_PROTOCOL':'file'}
STEPS = ('install', 'foundation', 'cold', 'courses', 'optional', 'practice', 'rebuild', 'refusal')


def require(test, message):
    if not test:
        raise ValueError(message)


def plain(path, size=None, private=False):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode), 'Expected a regular file at '+str(path))
    require(size is None or st.st_size == size, 'Unexpected file size for '+str(path))
    if private:
        require(st.st_uid == os.geteuid() and not st.st_mode & 0o077 and st.st_nlink == 1,
                'Expected a private file at '+str(path))
    return st


def digest(path):
    plain(path)
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def owned(path):
    st = path.lstat()
    require(stat.S_ISDIR(st.st_mode) and st.st_uid == os.geteuid() and not st.st_mode & 0o077,
            'Use a private directory you own')


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data.encode('utf-8'))
    os.replace(tmp.name, path)


def terminal(folder):
    # No package hooks, bytecode or arbitrary archive paths. Import in isolation.
    for name, expected in TERMINAL.items():
        source = HERE/'inputs'/name
        require(digest(source) == expected, 'Terminal package differs from the lock')
        with tarfile.open(source, 'r:*') as archive:
            for entry in archive:
                found = re.fullmatch(r'lib/python3\.13/site-packages/((?:pyte|wcwidth)/(?:[A-Za-z0-9_]+/)*[A-Za-z0-9_]+\.py)', entry.name)
                if not found:
                    continue
                require(entry.isfile() and 0 <= entry.size <= 2**22, 'Invalid Python module')
                target = folder/found[1]
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with archive.extractfile(entry) as src, target.open('xb') as dest:
                    shutil.copyfileobj(src, dest)
    sys.path.insert(0, str(folder))
    import pyte
    return pyte


def disc(folder):
    source = SOURCE
    require(digest(source) == BUNDLE, 'Wrong source bundle')
    listing = subprocess.check_output(['git', 'bundle', 'list-heads', source, 'HEAD'], cwd=folder, env=ENV, text=True)
    require(listing.strip() == REV+' HEAD', 'Wrong source revision')
    tree = folder/'disc'
    tree.mkdir(mode=0o755)
    for name in ('guard', 'integrity', 'upgrades', 'profiles', 'baseline', 'persist', 'security', 'safety', 'courses',
                 'pkgcheck', 'practice', 'reproduce', 'student-repeat', 'chalk'):
        script = HERE/'guest'/(name+'.sh')
        plain(script)
        subprocess.run(['/bin/sh', '-n', script], env=ENV, check=True)
        shutil.copyfile(script, tree/script.name)
    (tree/'QA_ID').write_text('netbsd-cs-disconnected-qa\n')
    (tree/'revision').write_text(REV+'\n')
    (tree/'raw.SHA256').write_text('SHA256 (netbsd-cs.img) = '+RAW+'\n')
    shutil.copyfile(source, tree/'source.bundle')
    (tree/'SHA256').write_text(''.join(f'SHA256 ({p.name}) = {digest(p)}\n' for p in sorted(tree.iterdir())))
    tree.chmod(0o755)
    for item in tree.iterdir():
        item.chmod(0o644)
    subprocess.run(['cksum', '-a', 'SHA256', '-c', 'SHA256'], cwd=tree, check=True, env=ENV)
    iso = folder/'checks.iso'
    subprocess.run(['makefs', '-t', 'cd9660', '-o', 'rockridge', '-T', '1796083200', iso, tree], check=True, env=ENV)
    iso.chmod(0o400)
    return iso


def check_image(image):
    require(re.fullmatch(r'/[A-Za-z0-9./_+-]+', str(image)) and image.resolve() == image, 'Use a canonical image path with no special characters')
    plain(image, 7*GIB)
    require(digest(image) == RAW, 'Image differs from the pinned SHA-256')
    print('Verified the raw image for', REV, flush=True)


def damaged_image(image, folder):
    # Damage a distinct test file. Confirm a unique, aligned match in the raw bytes.
    base = KIT/'seed/cache/sets/base.tar.xz'
    require(digest(base) == BASE, 'Base set differs')
    with base.open('rb') as src:
        prefix = src.read(256)
    target = folder/'damaged.img'
    original = hashlib.sha256()
    count = 0
    zeros = bytes(2**20)
    with image.open('rb') as src, target.open('xb') as out:
        while data := src.read(len(zeros)):
            original.update(data)
            index = data.find(prefix)
            if index != -1:
                count += data.count(prefix)
                require(index % 512 == 0 and count == 1, 'Ambiguous base set location')
                pos = index+128
                data = data[:pos]+bytes([data[pos] ^ 1])+data[pos+1:]
            if data == zeros:
                out.seek(len(zeros), os.SEEK_CUR)
            else:
                out.write(data)
        out.truncate()
    require(count == 1 and original.hexdigest() == RAW, 'Wrong original medium')
    target.chmod(0o400)
    return target


def qemu(args, scratch):
    env = dict(ENV, HOME=str(scratch), TMPDIR=str(scratch))
    if args.qemu_root:
        root = args.qemu_root.resolve(strict=True)
        require(re.fullmatch(r'/[A-Za-z0-9./_+-]+', str(root)), 'Invalid QEMU prefix')
        exe = root/'bin/qemu-system-x86_64'
        plain(exe)
        env['LD_LIBRARY_PATH'] = str(root/'lib')+':/usr/X11R7/lib'
        command = [str(exe), '-L', str(root/'share/qemu')]
    else:
        command = ['qemu-system-x86_64']
    version = subprocess.check_output(command+['-version'], env=env, text=True).splitlines()[0]
    print(version, 'CPU', args.cpu, 'RAM', args.memory, 'MiB, TCG, no NIC', flush=True)
    command += ['-no-user-config', '-accel', 'tcg', '-machine', 'pc', '-cpu', args.cpu, '-m', str(args.memory),
                '-nic', 'none', '-display', 'none', '-monitor', 'unix:monitor,server=on,wait=off', '-parallel', 'none',
                '-serial', 'stdio', '-no-reboot', '-object', 'rng-random,filename=/dev/urandom,id=rng0',
                '-device', 'virtio-rng-pci,rng=rng0', '-drive', 'file=target.raw,format=raw,if=ide,index=0,cache=writeback']
    return command, env


class Console:
    def __init__(self, process, module, vm, keys, log, phase):
        self.vm, self.proc, self.keys, self.log = vm, process, keys, log
        self.display = module.Screen(80, 24)
        self.stream = module.ByteStream(self.display)
        self.watch = selectors.DefaultSelector()
        self.watch.register(process.stdout, selectors.EVENT_READ)
        self.start = time.monotonic()
        self.pending, self.text = b'', ''
        self.phase = phase
        self.last_screen = 0

    def note(self, msg):
        print('%05d' % (time.monotonic()-self.start), self.phase, msg, flush=True)

    def record(self, data, final=False):
        # Retain enough bytes between reads to redact a credential split across buffers.
        self.pending += data
        for value in self.keys.values():
            self.pending = self.pending.replace(value.encode(), b'[private]')
        split = len(self.pending) if final else max(len(self.pending)-128, 0)
        if split:
            self.log.write(self.pending[:split])
            self.log.flush()
            self.pending = self.pending[split:]

    def screen(self):
        txt = '\n'.join(row.rstrip() for row in self.display.display).rstrip()
        for value in self.keys.values():
            txt = txt.replace(value, '[private]')
        return re.sub(r'(?m)^netbsd-cs(?:\.invalid)?([$#])(?= |$)', r'\1', txt)

    def poll(self, interval=0.32):
        if not self.watch.select(interval):
            return self.proc.poll() is None
        chunk = os.read(self.proc.stdout.fileno(), 65536)
        if not chunk:
            return False
        self.record(chunk)
        self.stream.feed(chunk)
        self.text = self.screen()
        now = time.monotonic()
        if now-self.last_screen >= 0.4:
            atomic(self.vm/'screen', self.text+'\n')
            self.last_screen = now
        return True

    def wait(self, pattern, timeout=240, context=()):
        end = time.monotonic()+timeout
        while True:
            if re.search(r'(?m)^(?:\[[^]]+\] )?(?:panic:|fatal trap|Login incorrect|Install aborted\.)', self.text):
                raise RuntimeError('Stopped by the QA guest')
            if self.phase != 'refusal' and 'Installer stopped.' in self.text:
                raise RuntimeError('Unexpected installer failure')
            # A serial read can end between the question and its selected default.
            if re.search(pattern, self.text) and all(re.search(x, self.text) for x in context):
                return self.text
            if time.monotonic() >= end or not self.poll():
                raise RuntimeError('Expected this console prompt in '+self.phase+' '+pattern)

    def enter(self, text=''):
        self.proc.stdin.write((text+'\r').encode('ascii'))
        self.proc.stdin.flush()

    def answer(self, pattern, text='', timeout=240, required=None):
        view = self.wait(pattern, timeout, (re.escape(required),) if required else ())
        self.enter(text)
        return view

    def monitor(self, command):
        with socket.socket(socket.AF_UNIX) as m:
            m.settimeout(10)
            m.connect('monitor')
            def read():
                response = bytearray()
                while b'(qemu)' not in response:
                    data = m.recv(16384)
                    require(data and len(response) < 1000000, 'Lost QEMU monitor')
                    response.extend(data)
                return bytes(response)
            read()
            m.sendall(command.encode('ascii')+b'\n')
            return read()

    def serial(self):
        deadline = time.monotonic()+60
        while time.monotonic()<deadline and self.proc.poll() is None:
            if (self.vm/'monitor').is_socket():
                self.monitor('pmemsave 0xb8000 4000 bios')
                if (self.vm/'bios').is_file() and b'Serial console' in (self.vm/'bios').read_bytes()[::2]:
                    self.monitor('sendkey 2')
                    self.note('Selected serial console at the installation menu')
                    return
            time.sleep(0.2)
        raise RuntimeError('Could not identify the BIOS menu')

    def login(self, user):
        require(user in ('student', 'root'), 'Unexpected test account')
        self.answer(r'(?:^|\n)(?:[a-zA-Z0-9.-]+ )?login:$', user, 900)
        self.answer('login: '+user+r'\nPassword:$', self.keys['@admin' if user=='root' else '@student'])
        self.wait(r'\n#$' if user=='root' else r'\n\$$')
        self.note('Logged in as '+user)

    def test(self, command, expect=None, status=0, timeout=1800):
        tag = 'QA'+secrets.token_hex(6)
        if re.search(r'\n[$#] (?:[A-Z][a-z]{2} +[0-9]+ |\[ *[0-9]+\.)', self.text) and not re.search(r'\n[$#]$', self.text):
            self.enter()
        self.wait(r'\n[$#]$')
        self.enter(command+'; echo '+tag+'-$?')
        result = self.wait(r'\n'+tag+r'-[0-9]+\n[$#]$', timeout)
        code = int(re.search(r'\n'+tag+r'-([0-9]+)\n', result)[1])
        try:
            require(code == status, 'Unexpected status '+str(code)+' for '+command)
            if expect:
                require(re.search(expect, result), 'Expected output absent for '+command)
        except ValueError:
            # Only send a command after the tagged reply and a fresh root prompt.
            # An abrupt emulator exit can lose recent package writes.
            if self.phase in ('foundation','cold','courses','optional','practice','rebuild') and result.endswith('\n#'):
                self.note('Check failed. Requesting guest shutdown.')
                try:
                    self.enter('poweroff')
                    self.finish()
                except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
                    self.note('Shutdown unconfirmed. Use a new guest.')
            raise
        self.note('status '+str(code)+' '+command)

    def check(self, name, timeout=3600):
        self.test('sh /mnt/'+name+'.sh --disposable-guest', timeout=timeout)

    def course(self, name):
        self.test("su -l student -c 'sh /mnt/courses.sh "+name+"'", 'Course checks passed for '+name, timeout=3600)

    def finish(self):
        end = time.monotonic()+600
        while self.proc.poll() is None and time.monotonic()<end:
            if not self.poll():
                break
        require(self.proc.wait(timeout=30) == 0, 'QEMU reported a failure')
        self.note('QEMU exited')

    def close(self):
        self.watch.close()
        self.record(b'', final=True)
        atomic(self.vm/'screen', self.screen()+'\n')


def verify_zero(disk, mib):
    zeros = bytes(1024**2)
    for index in range(mib):
        require(disk.read(len(zeros)) == zeros, f'Nonblank or truncated target at MiB {index}')
    require(not disk.read(1), 'Unexpected target length')


def blank_disk(path):
    # ftruncate on FFS can reserve blocks at the end of a sparse file. The
    # installed guest must not have changed a single byte, regardless of st_blocks.
    plain(path, 48*GIB, True)
    with path.open('rb') as disk:
        verify_zero(disk, 48*1024)


def untouched(stats):
    rows = [line.split() for line in stats.replace(b'\r',b'').splitlines()]
    indexes = [i for i, cols in enumerate(rows) if cols[:1] == [b'ide0-hd0:']]
    require(len(indexes)==1, 'Expected one virtual target')
    device = rows[indexes[0]+1:indexes[0]+4]
    require(len(device)==3 and device[0][:2]==[b'bytes',b'operations'] and
            device[1][:1]==[b'Read:'] and device[2][:3]==[b'Write:',b'0',b'0'],
            'Unexpected target I/O or missing write counters')


def refuse(c):
    c.serial()
    c.wait('Press Enter to power off.', 7200)
    require('Installer stopped.' in c.text and 'base.tar.xz: FAILED' in c.text, 'Missing damaged set diagnostic')
    untouched(c.monitor('info blockstats'))
    c.enter()
    c.finish()
    c.record(b'', final=True)
    text = Path(c.log.name).read_bytes()
    for word in (b'Checks passed.',b'Press Enter to start sysinst',b'Install NetBSD to hard disk',b'Available disks',b'panic:'):
        require(word not in text, 'Damaged installer reached an unexpected state')
    blank_disk(c.vm/'target.raw')
    c.note('Damaged base set refused before disk selection with zero target writes')


def acknowledge(c, reason):
    # sysinst can discard a response sent while printing the message.
    c.answer('Hit enter to continue',required=reason)


def install(c):
    c.serial()
    c.answer('Press Enter to start sysinst', timeout=7200)
    if 'Installation messages in English' in c.wait('Install NetBSD to hard disk|Installation messages in English'):
        c.enter()
    c.answer('Install NetBSD to hard disk')
    c.answer(r'Shall we continue\?', 'b', required='>a: No')
    view = c.wait(r'>a: wd0 \(48G, QEMU HARDDISK\)', context=('Available disks','x: Exit'))
    require('sd0 (' not in view and 'Available disks' in view, 'Unexpected list of drives')
    c.enter('a')
    c.answer('Guid Partition Table', 'a')
    c.answer('correct geometry')
    c.answer('Use default partition sizes', 'b')
    view = c.wait('Partition sizes ok', context=('FFSv2','swap'))
    require('FFSv2' in view and 'swap' in view, 'Check partition summary')
    c.enter('x')
    view = c.wait('last chance to quit', context=(r'hard disk \(wd0\)','>a: No'))
    require('hard disk (wd0)' in view and '>a: No' in view, 'Unexpected installer destination')
    c.enter('b')
    c.note('Approved only the fresh 48 GiB wd0 virtual disk')
    c.answer('Selected bootblock: Serial port com0 at 115200 baud', 'x', 1500)
    c.answer('a: Full installation', 'a')
    c.answer('extraction of the selected sets.*is complete', timeout=7200)
    c.note('Full system sets extracted')
    c.answer('New password:', timeout=10800, required='password for root')
    c.wait('Finished configuring', context=('Change root password +required',))
    c.enter('x')
    acknowledge(c,'Account setup incomplete. Set both')
    c.answer('Return to configuration','a',required='>a: Yes')
    c.answer('c: Change root password','c',required='Finished configuring')
    c.answer('Set or change the root password','a',required='>a: Yes')
    c.answer('New password:', c.keys['@admin'], required='passwd -l root')
    c.answer('Retype new password:', c.keys['@admin'], required='passwd -l root')
    c.wait('Finished configuring', context=('Change root password +password set',))
    c.enter('x')
    acknowledge(c,'Account setup incomplete. Set both')
    c.answer('Return to configuration','a',required='>a: Yes')
    c.answer('Finished configuring','g')
    c.answer('Username to add','invalid-name')
    acknowledge(c,'Use a new login starting with')
    c.wait('Finished configuring', context=('Change root password +password set',))
    c.note('Blank password, missing user and invalid login were rejected')
    c.enter('g')
    c.answer('Username to add','student')
    c.answer('user to group wheel', required='>a: No')
    c.answer('User shell','a',required='>a: /bin/sh')
    c.answer('New password:', c.keys['@student'], required='passwd -l student')
    c.answer('Retype new password:', c.keys['@student'], required='passwd -l student')
    c.answer('Finished configuring','x')
    acknowledge(c,'installation of NetBSD-CS is now complete')
    c.answer('Exit Install System','x',1500)
    c.finish()
    c.note('Fresh installation completed')


def first_boot(c):
    c.login('student')
    c.test('id -Gn | grep -w wheel', status=1)
    c.test('sh /usr/local/share/netbsd-cs/offline/dist/tests/installed.sh', 'First-boot foundation checks passed', timeout=3600)
    c.test('csupdate offline install languages', 'Installation requires root', status=1)
    c.test('csupdate upgrade', status=1)
    c.test("pkg_info -e '*' | sort | cksum -q -a SHA256", FOUNDATION)
    c.enter('exit')
    c.login('root')
    c.test('csupdate lab', 'ordinary user', status=1)
    c.test('csupdate upgrade', 'signer policy', status=1)
    c.test('csupdate upgrade latest', 'reviewed full commit', status=2)
    c.test('csupdate offline verify', 'All offline checksums passed', timeout=5400)
    c.test('csupdate offline install workstation', 'Installation stopped', status=1, timeout=3600)
    c.test('test ! -f /var/db/netbsd-cs/workstation.lock')


def installed(c, phase):
    if phase == 'foundation':
        first_boot(c)
    else:
        c.login('root')
    c.test('mount -t cd9660 -o ro /dev/cd0a /mnt')
    c.test('cmp /mnt/revision /usr/local/share/netbsd-cs/offline/REVISION')
    c.check('profiles')
    c.check('safety')
    if phase in ('foundation','practice'):
        c.test("su -l student -c 'csupdate offline programs'", 'Verified contents, permissions and PaX exceptions', timeout=5400)
    if phase == 'foundation':
        c.check('security')
        c.course('foundation')
        c.test('csupdate verify-base', 'All 45446 checked static files match', timeout=5400)
        for name in ('pkgcheck', 'baseline', 'upgrades', 'integrity', 'safety', 'persist'):
            c.check(name, timeout=7200)
    elif phase == 'cold':
        c.check('persist')
        c.test('csupdate verify-base --quick')
        c.test("su -l student -c 'csupdate lab paths paging threads'", '3 passed, 0 failed, 0 missing tools')
    elif phase == 'rebuild':
        c.check('reproduce', timeout=36000)
        c.check('safety')
        c.check('profiles')
    elif phase == 'practice':
        profiles = ['foundation']
        if (c.vm/'courses.passed').exists():
            profiles.extend(['languages','extended'])
        if (c.vm/'optional.passed').exists():
            profiles.extend(['workstation','mathematics','systems','writing','desktop'])
        for profile in profiles:
            c.test("su -l student -c 'sh /mnt/practice.sh "+profile+"'", 'Practice checks passed for '+profile, timeout=3600)
        if (c.vm/'optional.passed').exists():
            c.test("su -l student -c 'sh /mnt/chalk.sh'", 'Chalk desktop checks passed', timeout=14400)
        c.check('safety')
    else:
        profiles = ('languages', 'extended') if phase=='courses' else ('workstation', 'mathematics', 'systems', 'writing', 'desktop')
        for name in profiles:
            cmd = 'csupdate offline install '+name
            if phase == 'optional':
                c.test(cmd, 'Installation stopped', status=1, timeout=14400)
                cmd += ' --accept-advisories'
            c.test(cmd, 'Installed and verified', timeout=14400)
            c.check('profiles')
            c.course(name)
            if name == 'workstation':
                c.test("su -l student -c 'csupdate lab --all'", '22 passed, 0 failed, 0 missing tools', timeout=3600)
        c.check('safety')
        if phase == 'optional':
            c.test('csupdate offline programs', 'PaX exceptions for 96 installed files', timeout=5400)
        c.check('pkgcheck', timeout=14400)
    c.test('umount /mnt')
    c.wait(r'\n#$')
    c.enter('poweroff')
    c.finish()


def credentials(vm, new):
    path = vm/'ephemeral'
    if new:
        with path.open('x') as out:
            json.dump({key: 'Aa7.'+secrets.token_hex(12) for key in ('@admin','@student')}, out)
    plain(path, private=True)
    keys = json.loads(path.read_text())
    require(keys.keys() == {'@admin','@student'} and len(set(keys.values()))==2 and
            all(re.fullmatch(r'Aa7\.[0-9a-f]{24}', v) for v in keys.values()), 'Invalid QA credentials')
    return keys


def check_selection(args):
    require((args.phase in ('optional','rebuild')) == args.accept_advisories,
            'Use --accept-advisories only for an optional profile or temporary rebuild tools in a disconnected guest')
    require(args.phase!='optional' or args.cpu=='max',
            'NumPy requires x86-64-v2. Use --cpu max for the optional phase.')


def prepare(args):
    require(os.geteuid() != 0 and os.uname().sysname=='NetBSD' and os.uname().machine=='amd64', 'Use an ordinary NetBSD amd64 user')
    require(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode, 'Use python3.13 -IBS run.py')
    require(not os.environ.get('LC_LAB'), 'This test has no network mode')
    vm = args.guest.absolute()
    require(re.fullmatch('vm-[0-9]+', vm.name) and re.fullmatch(r'/[A-Za-z0-9./_+-]+', str(vm)) and vm.resolve()==vm,
            'Choose a simple canonical vm-N path')
    owned(vm.parent)
    check_selection(args)
    new = args.phase in ('install','refusal')
    if new:
        require(not os.path.lexists(vm), 'Installation requires a fresh VM name')
    else:
        owned(vm)
        plain(vm/'target.raw', 48*GIB, True)
        prev = {'foundation':'install','cold':'foundation','rebuild':'cold','courses':'cold','optional':'courses','practice':'cold'}[args.phase]
        done = vm/(prev+'.passed')
        plain(done, private=True)
        require(done.read_text() == REV+'\n', 'Unexpected earlier test revision')
        if args.phase=='rebuild':
            require(not (vm/'courses.passed').exists(), 'Rebuild uses the original foundation only')
        require(args.phase=='practice' or not (vm/(args.phase+'.passed')).exists(), 'This stage already passed')
        for path in ('monitor', 'control'):
            require(not os.path.lexists(vm/path), 'The guest must be powered off')
    if new or args.phase=='rebuild':
        check_image(args.image)
    if new:
        vm.mkdir(mode=0o700)
        with (vm/'target.raw').open('xb') as disk:
            disk.truncate(48*GIB)
    return vm, credentials(vm, new)


def run(args):
    vm, keys = prepare(args)
    with (vm/'target.raw').open('rb') as disk, tempfile.TemporaryDirectory(dir=vm, prefix='run.') as tmp:
        fcntl.flock(disk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        scratch = Path(tmp)
        module = terminal(scratch/'terminal')
        command, env = qemu(args, scratch)
        setup = args.phase in ('install','refusal')
        if not setup:
            optical = disc(scratch)
            command += ['-boot', 'order=c,strict=on', '-drive', f'file={optical},format=raw,if=ide,index=2,media=cdrom,readonly=on']
        if setup or args.phase=='rebuild':
            source = damaged_image(args.image, scratch) if args.phase=='refusal' else args.image
            boot = ',bootindex=1' if setup else ''
            command += ['-drive', f'file={source},format=raw,if=none,id=usb,readonly=on',
                        '-device','qemu-xhci,id=xhci', '-device','usb-storage,bus=xhci.0,drive=usb,removable=true'+boot]
        os.chdir(vm)
        tag = args.phase+'-'+time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())
        print('Private logs in', vm, tag, flush=True)
        with (vm/(tag+'.log')).open('xb') as log, (vm/(tag+'.err')).open('xb') as err:
            proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, env=env, bufsize=0)
            con = Console(proc, module, vm, keys, log, args.phase)
            try:
                if args.phase == 'refusal':
                    refuse(con)
                elif args.phase == 'install':
                    install(con)
                else:
                    installed(con, args.phase)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=90)
                con.close()
        atomic(vm/(args.phase+'.passed'), REV+'\n')
        con.note('PASS')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=STEPS)
    parser.add_argument('guest', type=Path, help='vm-N under an owned private directory')
    parser.add_argument('--image', type=Path, default=KIT/'netbsd-cs.img')
    parser.add_argument('--cpu', choices=('core2duo','max'), default='core2duo')
    parser.add_argument('--memory', type=int, choices=(1536,2048,3072,4096), default=1536, help='RAM in MiB')
    parser.add_argument('--qemu-root', type=Path, help='private QEMU prefix with bin, lib and share/qemu')
    parser.add_argument('--accept-advisories', action='store_true', help='only for the isolated optional or rebuild phase')
    args = parser.parse_args()
    args.image = args.image.absolute()
    run(args)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit('QA stopped. '+str(exc))
