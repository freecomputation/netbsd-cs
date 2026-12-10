#!/usr/bin/env python3
"""Patch a dedicated NetBSD source checkout, failing closed on source drift."""
import pathlib
import sys

ANCHOR = "\troot_pw_setup();"
HOOK = r'''	/* NetBSD-CS: complete offline workstation setup before account setup. */
	if (access("/amd64/netbsd-cs-bundle.tar", R_OK) != 0)
		goto error;
	make_target_dir("/var/tmp/netbsd-cs");
	if (cp_to_target("/amd64/netbsd-cs-bundle.tar",
	    "/var/tmp/netbsd-cs/bundle.tar") != 0)
		goto error;
	if (run_program(RUN_DISPLAY | RUN_CHROOT,
	    "/usr/bin/tar -xf /var/tmp/netbsd-cs/bundle.tar -C /var/tmp/netbsd-cs") != 0)
		goto error;
	if (run_program(RUN_DISPLAY | RUN_CHROOT,
	    "/bin/sh /var/tmp/netbsd-cs/finish-install.sh") != 0)
		goto error;
	/* End NetBSD-CS hook. */
'''

def patch(path):
    s = path.read_text()
    if HOOK in s:
        return
    if s.count(ANCHOR) != 1 or "NetBSD-CS:" in s:
        raise SystemExit("Unexpected sysinst install.c; refusing to patch")
    path.write_text(s.replace(ANCHOR, HOOK + ANCHOR, 1))

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: patch-sysinst.py /path/to/netbsd-src")
    patch(pathlib.Path(sys.argv[1]) / "usr.sbin/sysinst/install.c")
