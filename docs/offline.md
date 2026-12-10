# Offline bundle prototype

On a disposable clean NetBSD 11.1 amd64 VM with compiler/X11 sets and pkgin, run as root:

    sh build/offline-bundle.sh --disposable-vm /tmp/netbsd-cs-bundle

This installs candidate packages in the VM and downloads exact versions of the installed package closure. A changing mirror or absent package causes the build to fail. The repository URL and package manifest need validation. Override PKG_REPOSITORY with a trusted matching snapshot if necessary. Do not run this builder on the X200.

Transfer the bundle through separate media to an installed clean NetBSD VM with networking disabled. Verify the bundle from a trusted source, inspect the script, then run:

    sh install-offline.sh --plan
    sh install-offline.sh --apply

Apply as root. Run workspace.sh as the ordinary user. Checksums provide integrity, not authenticity; releases require an independently authenticated digest. Review third-party package licenses and advisories before redistributing binaries.

The prototype is not a single integrated bootable image. Integration with sysinst, pinned package snapshot, disconnected installation test and physical hardware validation remain blockers.
