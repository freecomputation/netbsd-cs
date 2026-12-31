"""Build the fresh-install-only sysinst frontend from verified NetBSD sources."""
from pathlib import Path
import os
import subprocess
from disk import EPOCH, digest

HERE = Path(__file__).resolve().parent
BEFORE = '''\t/* NetBSD-CS media. Require an explicit, separately mounted target. */
\tif (strcmp(target_prefix(), "/targetroot") != 0 ||
\t    run_program(RUN_DISPLAY | RUN_PROGRESS,
\t    "/bin/sh /etc/netbsd-cs/target.sh install") != 0) {
\t\thit_enter_to_continue(MSG_abort_inst, NULL);
\t\tgoto error;
\t}
'''
AFTER = '''\t/* Do not enable multiuser boot with incomplete account setup. */
\tif (run_program(RUN_DISPLAY | RUN_PROGRESS,
\t    "/bin/sh /etc/netbsd-cs/target.sh accounts") != 0) {
\t\thit_enter_to_continue(MSG_abort_inst, NULL);
\t\tgoto error;
\t}
'''


def substitute(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'unexpected sysinst source near {old!r}')
    return text.replace(old, new)


def patch(directory):
    install = directory/'install.c'
    source = substitute(install.read_text(), '#include <stdio.h>',
                        '#include <stdio.h>\n#include <string.h>')
    source = substitute(source, '\troot_pw_setup();', BEFORE + '\troot_pw_setup();')
    source = substitute(source, '\tsanity_check();', AFTER + '\tsanity_check();')
    install.write_text(source)
    # Preserve the stock partition editor, explicit last-chance prompt,
    # credential setup, entropy checks and installation-complete path.
    menus = directory/'menus.mi'
    text = menus.read_text()
    for first, following in [('option MSG_Upgrade_NetBSD_on_a_hard_disk,', 'option MSG_Reboot_the_computer,'),
                             ('option MSG_Utility_menu, sub menu utility;', 'menu utility, title'),
                             ('option MSG_Full_installation_nox,', 'menu ftpsource,')]:
        if text.count(first) != 1 or text.count(following) != 1:
            raise ValueError('unexpected sysinst menu source')
        start = text.index(first)
        stop = text.index(following, start)
        text = text[:start] + '\n' + text[stop:]
    menus.write_text(text)
    util = directory/'util.c'
    util.write_text(substitute(util.read_text(), 'process_menu(MENU_distmedium, &status);',
        'strlcpy(ext_dir_bin, "/amd64/binary/sets", sizeof ext_dir_bin);\n\t\t\t\tstatus = SET_OK;'))


def build(cache, work):
    pins = {name: sha for sha, name in (line.split() for line in
            (HERE.parent/'source-sha512.txt').read_text().splitlines())}
    work.mkdir(mode=0o700)
    parts = {'src.tgz': ['usr.sbin/Makefile.inc', 'usr.sbin/sysinst', 'sbin/gpt', 'sbin/fsck',
                         'distrib/notes/common/legal.common'],
             'syssrc.tgz': ['sys/conf/osrelease.sh', 'sys/sys/param.h']}
    for name, paths in parts.items():
        archive = cache/'src'/name
        if archive.is_symlink() or digest(archive, 'sha512') != pins[name]:
            raise ValueError(f'wrong source archive {name}')
        subprocess.run(['tar', '-xzf', archive, '--exclude', '*/CVS/*', '-C', work,
                        *('usr/src/'+item for item in paths)], check=True)
    src = (work/'usr/src').resolve()
    sysinst = src/'usr.sbin/sysinst'
    patch(sysinst)
    arch = sysinst/'arch/amd64'
    subprocess.run(['make', '-j2', 'MAKECONF=/dev/null', f'NETBSDSRCDIR={src}',
                    'USE_XZ_SETS=yes', 'MKREPRO=yes', f'MKREPRO_TIMESTAMP={EPOCH}',
                    'BUILDSEED=netbsd-cs-11.1', 'all'], cwd=arch, check=True,
                   env=dict(os.environ, SOURCE_DATE_EPOCH=str(EPOCH), TZ='UTC', LC_ALL='C'))
    binary = arch/'sysinst'
    if str(work.resolve()).encode() in binary.read_bytes():
        raise ValueError('build path embedded in sysinst')
    return binary
