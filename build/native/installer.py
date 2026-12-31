"""Build the fresh-install-only sysinst frontend from verified NetBSD sources."""
from pathlib import Path
import os
import re
import subprocess
from disk import EPOCH, digest

HERE = Path(__file__).resolve().parent
SETUP = r'''	/* NetBSD-CS requires a separately mounted, fresh target. */
	if (strcmp(target_prefix(), "/targetroot") != 0 ||
	    run_program(RUN_DISPLAY | RUN_PROGRESS,
	    "/bin/sh /etc/netbsd-cs/target.sh install") != 0) {
		hit_enter_to_continue(MSG_abort_inst, NULL);
		goto error;
	}
#if CHECK_ENTROPY
	do_add_entropy();
#endif
	root_pw_setup();
	for (;;) {
		do_configmenu(&install);
		if (run_program(RUN_DISPLAY | RUN_PROGRESS,
		    "/bin/sh /etc/netbsd-cs/target.sh accounts") == 0)
			break;
		if (ask_yesno(MSG_cs_retry) != 1) {
			hit_enter_to_continue(MSG_abort_inst, NULL);
			goto error;
		}
	}
'''
MESSAGES = {
    'hello': '''NetBSD-CS for @@MACHINE@@ | NetBSD @@VERSION@@

Fresh installation only. Back up your files before changing any disk.
Use a separate target disk. Allow at least 16 GiB for the system and
48 GiB for the extended collection. No network connection is needed.

Use the arrow keys or the letter next to a choice, then press Enter.''',
    'distset': '''Select Full installation for NetBSD-CS. This includes the compiler,
manuals and X11. Packages and study material are on the installer.
The additional profiles can be installed later from the local catalog.''',
    'force_rootpw': '''Choose a strong, unique password for root. Empty passwords cannot
complete setup. Next, select Add a user for your everyday account.''',
    'configmenu': 'Use Add a user before finishing. Both accounts need passwords.',
    'instcomplete': '''The installation of NetBSD-CS is now complete.

Exit the installer. Wait for power off, remove the installation medium
and boot from the installed disk. Log in with your everyday account.
Read START-HERE.txt, then run csupdate doctor and csupdate lab.

See afterboot(8) for NetBSD administration.''',
}


def substitute(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'unexpected sysinst source near {old!r}')
    return text.replace(old, new)


def patch(directory):
    install = directory/'install.c'
    source = substitute(install.read_text(), '#include <stdio.h>',
                        '#include <stdio.h>\n#include <string.h>')
    install.write_text(substitute(source, '''	root_pw_setup();
#if CHECK_ENTROPY
	do_add_entropy();
#endif
	do_configmenu(&install);
''', SETUP))
    # Keep the native partition editor, explicit last-chance confirmation,
    # entropy checks and cleanup path. Replace the historical 128 MiB default.
    md = directory/'arch/amd64/md.h'
    md.write_text(substitute(md.read_text(), 'DEFROOTSIZE\t128', 'DEFROOTSIZE\t12288'))
    language = directory/'msg.mi.en'
    text = language.read_text()
    for key, value in MESSAGES.items():
        text, count = re.subn(r'(?m)^message ' + key + r'\s+\{[^{}]*\}',
                              'message ' + key + '\n{' + value + '\n}', text)
        if count != 1:
            raise ValueError(f'unexpected sysinst message {key}')
    language.write_text(text + '''
message cs_retry {Account setup incomplete. Return to configuration?}
message cs_baduser {Use a new login starting with a lowercase letter, followed by lowercase
letters, digits or underscores. Use at most 16 characters.}
''')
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
    config = directory/'configmenu.c'
    text = substitute(config.read_text(), '\t\t*ce = conf;', '''		/* Keep network, service and package setup out of the offline install. */
		if (opt != CONFIGOPT_TZ && opt != CONFIGOPT_ROOTSH &&
		    opt != CONFIGOPT_ROOTPW && opt != CONFIGOPT_ADDUSER &&
		    opt != CONFIGOPT_ADD_ENTROPY && opt != CONFIGOPT_CGD &&
		    opt != CONFIGOPT_LVM && opt != CONFIGOPT_RAIDFRAME)
			continue;
		*ce = conf;''')
    text = substitute(text, 'inwheel = ask_yesno(MSG_addusertowheel);', '''if (username[0] < 'a' || username[0] > 'z' || strlen(username) > 16 ||
	    strspn(username, "abcdefghijklmnopqrstuvwxyz0123456789_") != strlen(username)) {
		hit_enter_to_continue(MSG_cs_baduser, NULL);
		return 0;
	}
	inwheel = ask_noyes(MSG_addusertowheel) == 1;''')
    # Never run passwd on an existing login after a failed useradd.
    text = substitute(text, '''	if (inwheel)
		run_program(RUN_PROGRESS | RUN_CHROOT,
		    "/usr/sbin/useradd -m -s %s -G wheel %s",
		    ushell, username);
	else
		run_program(RUN_PROGRESS | RUN_CHROOT,
		    "/usr/sbin/useradd -m -s %s %s", ushell, username);''', '''	if (run_program(RUN_PROGRESS | RUN_CHROOT,
	    inwheel ? "/usr/sbin/useradd -m -s %s -G wheel %s" :
	    "/usr/sbin/useradd -m -s %s %s", ushell, username) != 0) {
		hit_enter_to_continue(MSG_cs_baduser, NULL);
		return 0;
	}''')
    config.write_text(text)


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
                    'USE_XZ_SETS=yes', 'LANGUAGES=en', 'MKREPRO=yes', f'MKREPRO_TIMESTAMP={EPOCH}',
                    'BUILDSEED=netbsd-cs-11.1', 'all'], cwd=arch, check=True,
                   env=dict(os.environ, SOURCE_DATE_EPOCH=str(EPOCH), TZ='UTC', LC_ALL='C'))
    binary = arch/'sysinst'
    if str(work.resolve()).encode() in binary.read_bytes():
        raise ValueError('build path embedded in sysinst')
    return binary
