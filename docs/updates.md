# Git installation and maintenance

NetBSD-CS supports a fresh offline image and conversion of an existing NetBSD 11.1 amd64 installation with compiler and X11 sets. The Git installer is also the supported way to add csupdate to older candidate images.

As a normal user with Git installed:

    git clone https://github.com/freecomputation/netbsd-cs.git
    cd netbsd-cs
    git log -1
    sh install.sh --plan

Inspect the exact checkout and its scripts before granting root permission. From that directory, enter a root shell with su (ensure you remain in the checkout), then:

    sh install.sh --apply
    exit
    /usr/local/bin/csupdate init

If Git is not installed, as root use the matching official binary repository:

    env PKG_PATH=https://cdn.NetBSD.org/pub/pkgsrc/packages/NetBSD/x86_64/11.1/All pkg_add git

Add /usr/local/bin and /usr/pkg/bin to your shell PATH if needed. No changes to disk partitioning, firmware, network configuration or existing personal dotfiles are made. Install requires working networking, except when using the integrated offline image.

## Updates

    csupdate status
    csupdate check

Review the remote revision reported by check. From a root shell:

    /usr/local/bin/csupdate upgrade

The current updater shows the full SHA, commit log and changed-file summary for explicit review. To pin a specific reviewed revision instead:

    /usr/local/bin/csupdate upgrade FULL_REVIEWED_COMMIT_SHA

Optional package maintenance, also as root:
    /usr/local/bin/csupdate packages
    /usr/local/bin/csupdate audit

The development channel deliberately requires explicit approval of the fetched revision; HTTPS and a hash identify the content but do not establish maintainer signing identity. The alternative upgrade --signed verifies the latest commit against /etc/netbsd-cs/allowed_signers using Git SSH signatures. This file must be created and maintained by root using a maintainer public key obtained through an independently trusted channel. No signing key or signed release is currently distributed. Do not trust a signing key merely because it is in the repository being updated.

## Rollback and limitations

Project commands, templates, documentation and labs are stored in root-owned version directories under /var/db/netbsd-cs. Activation uses an atomic current pointer. csupdate rollback switches to the previous project revision only. It does not roll back pkgin changes, personal files, the NetBSD kernel or base system. Back up the machine before major package upgrades. Existing personal configuration is never automatically replaced; run csupdate init to create missing defaults. csupdate resources prints the active lab directory.

csupdate system prints upstream instructions rather than performing untested kernel upgrades. Use official NetBSD release instructions to update the base system, then validate the matching pkgsrc ABI before using package updates. This development profile currently accepts only 11.1.

A failed package operation may leave partial package changes; the active project revision is not changed. No unattended root updates or automatic firmware updates are performed.

The currently running image build predates this implementation. After booting that image, run the Git installer once to obtain csupdate. A subsequent image build can embed the same deployment code.

References:
- https://www.netbsd.org/docs/guide/en/chap-upgrading.html
- https://www.netbsd.org/docs/pkgsrc/pkgsrc.html
- https://www.netbsd.org/support/security/

## Workstation preview

As a normal user within Window Maker:

    /usr/local/bin/csupdate desktop apply
    /usr/local/bin/csupdate doctor
    /usr/local/bin/csupdate lab

Log out and in if the menu does not refresh. The desktop command backs up the
original root menu and style in ~/.netbsd-cs-desktop-backup; restore with
csupdate desktop restore. Project rollback alone does not restore home settings.
The menu uses the active version through csupdate. The handbook and exercises
are original local resources; external books are links, not offline copies.

Optional, from a root shell:

    /usr/local/bin/csupdate browser dillo
    /usr/local/bin/csupdate browser lynx

Dillo is graphical and has no JavaScript implementation; Lynx is text-only and
has no JavaScript engine. Package availability for NetBSD 11.1 is not guaranteed.
The browsers are not part of core deployment and sites requiring JS may fail.
Dillo and Lynx installation do not install Firefox or Chromium. No claim is made that
all transitive dependencies of the general scientific toolchain lack JS code.

## Optional compatibility tools

As root, after upgrading:

    /usr/local/bin/csupdate browser firefox
    /usr/local/bin/csupdate terminal
    /usr/local/bin/csupdate network install

As your ordinary user, reapply the desktop menu with csupdate desktop apply.
Firefox opens ordinary web pages including your existing ChatGPT account;
there is no API key or custom account integration. Enter your organization's
Chatto URL in Firefox; no server address or credentials are bundled.
Compatibility and binary package availability require on-device testing.
Use an up-to-date browser and do not disable TLS or browser security features.
Xfce Terminal is preferred when present; xterm remains a fallback. The network
manager uses the existing system wpa_supplicant and dhcpcd services, not a new
network daemon. Read docs/network.md before changing any network settings.

## Short updates and desktop conventions

As root, csupdate upgrade now fetches main, shows the exact commit, commit log
and changed-file summary, and asks for explicit approval. The full SHA and
--signed forms remain supported. No unattended updates or signature bypass.
For an old updater that requires a hash, refresh the existing Git checkout as
your normal user, review it, then use sh install.sh --apply as root in that
checkout. Alternatively pass the verified full hash once.

The desktop stays Window Maker. See docs/desktop.md for the optional panel,
file manager, keyboard controls, display diagnostics and rollback procedures.
