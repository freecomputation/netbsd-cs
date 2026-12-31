"""Constrain the post-install menu while retaining native passwd and useradd."""


def patch(config, substitute):
    text = substitute(config.read_text(), '\t\t*ce = conf;', '''		/* Configure network services separately after the first boot. */
		if (opt != CONFIGOPT_TZ && opt != CONFIGOPT_ROOTSH &&
		    opt != CONFIGOPT_ROOTPW && opt != CONFIGOPT_ADDUSER &&
		    opt != CONFIGOPT_ADD_ENTROPY && opt != CONFIGOPT_CGD &&
		    opt != CONFIGOPT_LVM && opt != CONFIGOPT_RAIDFRAME)
			continue;
		*ce = conf;''')
    # A locked password is nonempty. Use the same decision for the menu as
    # the final validation, and never ask getent or the log to carry hashes.
    first = text.index('check_root_password(void)\n{')
    end = text.index('\n#if CHECK_ENTROPY', first)
    original = text[first:end]
    if 'getent passwd root' not in original or 'return rval;' not in original:
        raise ValueError('unexpected account status logic')
    text = substitute(text, original, '''check_root_password(void)
{
	return run_program(RUN_SILENT | RUN_ERROR_OK,
	    "/bin/sh /etc/netbsd-cs/target.sh rootcheck") == 0;
}
''')
    text = substitute(text, '"passwd -l root") == 0)',
                      '"passwd -l root") == 0 && check_root_password())')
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
