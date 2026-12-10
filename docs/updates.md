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

Review the full commit SHA reported by check. From a root shell:

    /usr/local/bin/csupdate upgrade FULL_REVIEWED_COMMIT_SHA
    /usr/local/bin/csupdate packages
    /usr/local/bin/csupdate audit

The development channel deliberately requires an explicit full reviewed commit hash; HTTPS and a hash identify the content but do not establish maintainer signing identity. The alternative upgrade --signed verifies the latest commit against /etc/netbsd-cs/allowed_signers using Git SSH signatures. This file must be created and maintained by root using a maintainer public key obtained through an independently trusted channel. No signing key or signed release is currently distributed. Do not trust a signing key merely because it is in the repository being updated.

## Rollback and limitations

Project commands, templates, documentation and labs are stored in root-owned version directories under /var/db/netbsd-cs. Activation uses an atomic current pointer. csupdate rollback switches to the previous project revision only. It does not roll back pkgin changes, personal files, the NetBSD kernel or base system. Back up the machine before major package upgrades. Existing personal configuration is never automatically replaced; run csupdate init to create missing defaults. csupdate resources prints the active lab directory.

csupdate system prints upstream instructions rather than performing untested kernel upgrades. Use official NetBSD release instructions to update the base system, then validate the matching pkgsrc ABI before using package updates. This development profile currently accepts only 11.1.

A failed package operation may leave partial package changes; the active project revision is not changed. No unattended root updates or automatic firmware updates are performed.

The currently running image build predates this implementation. After booting that image, run the Git installer once to obtain csupdate. A subsequent image build can embed the same deployment code.

References:
- https://www.netbsd.org/docs/guide/en/chap-upgrading.html
- https://www.netbsd.org/docs/pkgsrc/pkgsrc.html
- https://www.netbsd.org/support/security/
