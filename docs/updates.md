# Security, maintenance and recovery

NetBSD-CS manages three distinct things. Keep a verified backup and a working local console before administrative changes.

| Area | Inspect | Change |
|---|---|---|
| NetBSD base, kernel and firmware | `csupdate verify-base`, `csupdate system`, `uname -srm`, official security notices | Follow the NetBSD upgrade guide. Keep GENERIC and recovery media available. |
| Installed packages | `csupdate doctor`, `csupdate security`, `csupdate offline`, `csupdate audit` | Select an offline profile or use the configured package service deliberately. |
| NetBSD-CS resources and commands | `csupdate status`, `csupdate check` | Review an authenticated project upgrade or switch to the preceding local revision. |

## Fresh installation defaults

The native image uses a locked installer account and requires a separate root password and ordinary login on the target. Wheel membership defaults to No. Use a local root login when the ordinary account cannot use `su`. No user key or password is supplied. Initial startup disables SSH, automatic DHCP, inetd, postfix, rpcbind, multicast DNS, xdm, ntpd and printing services. Choose a unique host name and review the [network settings](network.md) before connecting.

The target requests securelevel 1, process visibility restrictions, global PaX ASLR and memory protection, disabled set-ID core dumps and disabled IPv4 and IPv6 forwarding. A lower securelevel or missing protection needs investigation. Test applications that need executable memory individually and avoid lowering global protections as a shortcut.

```sh
csupdate status
csupdate security
csupdate doctor
csupdate verify-base
csupdate offline verify
```

Run the security check again from the root console to check entropy and see all sockets. It checks the configured kernel settings, non-loopback TCP listeners in both Internet families and the installation advisory snapshot. It cannot audit all services or establish the security of the base system. Review UDP services, firewall policy and current [NetBSD notices](https://www.netbsd.org/support/security/) separately. BIOS boot and checksums alone cannot protect against physical replacement of the disk.

The [base system comparison](base-check.md) checks the GENERIC kernel file, 16 release records and 45,446 static file contents. `csupdate verify-base --quick` checks only the kernel file and release records. Expect differences on patched systems and custom kernels. Review those differences against your maintenance records. Use `pkg_admin check` separately to check installed package files against the local package database. Keep [trusted recovery media](rebuild.md) available offline.

## Packages and advisories

The frozen catalog stays separate from online updates. `csupdate offline show NAME` lists dependencies and advisory matches. Read the [profile guide](software.md) before installing. As root, `csupdate audit` fetches a signed advisory database over HTTPS and audits installed packages. The verifier uses a trusted root-owned `/etc/netbsd-cs/pkgsrc-security.gpg` or the pinned key from the native image. A Git-only installation needs its own independently verified public key. Investigate signature errors instead of disabling verification.

`csupdate packages` requires root and confirmation. Review the one-per-line HTTPS repository entries in `/usr/pkg/etc/pkgin/repositories.conf` first. Confirm the repository matches your architecture and OS. Check pkgin's proposed additions, removals and version changes. Recheck the audit afterward. Online packages may differ from the frozen package lock. An offline installation stops on an existing version conflict. Use backups for package recovery. `csupdate rollback` cannot revert pkgsrc changes.

## Project updates

`csupdate check` contacts GitHub and reports the development head of main. Review the source and the upstream identity. A different head can be older than a local integration branch. An installation from an unmerged branch may have no forward path to main until that history is integrated.

- `csupdate upgrade` and `csupdate upgrade --signed` require a Git SSH signature on the fetched main commit and a protected `/etc/netbsd-cs/allowed_signers` file. Obtain maintainer identities and keys independently. Scope the allowed signers to the Git namespace. No signing identity is supplied by this development image. Without a policy the command stops before fetching.
- `csupdate upgrade REV` is an explicit alternative for an independently reviewed 40-character commit ID. It pins content without asserting a signing identity. Use a trusted second channel to confirm the revision. Symbols such as `latest` and abbreviated IDs are rejected.
- Both paths require the installed revision to be an ancestor of the requested revision, and the requested revision to be on main's history. They show the change summary and ask for confirmation. The existing package profile is retained. Missing prerequisites stop the update before switching the active revision. Install any needed package separately after review.

The managed launcher lives at `/usr/local/bin/csupdate`. It selects a revision under `/var/db/netbsd-cs/revisions` using a root-owned state file. `csupdate rollback` requires confirmation and a valid previous local revision. It switches project resources and commands. It does not undo a system upgrade, restore home files, change the original offline catalog or remove packages. Use `csupdate desktop restore` or `csupdate chalk disable` as appropriate for the user session.

## Optional Git installation on an existing system

The Git route expects NetBSD 11.1 amd64 with the compiler and X11 sets, Git and a working package repository. A first-time Git installation uses the broader core package selection, with different security and package review needs from the offline foundation. It leaves network and boot settings alone. Use the native installer for the offline books, archives and initial system policy.

Review the exact desired revision as an ordinary user first. Run `sh install.sh --plan` to inspect the planned package roots. For installation use a separate root-owned clone in a protected directory such as `/root`, with a clean working tree. Verify `git rev-parse HEAD` against the independently reviewed revision there and inspect the scripts before executing them. Do not run a writable user checkout as root.

```sh
sh install.sh --plan
sh install.sh --apply
```

After logging back into your ordinary account, run `/usr/local/bin/csupdate init` and `csupdate doctor`. The initializer creates the study directories and preserves existing personal files. See the [desktop guide](desktop.md) for session choices and the [NetBSD upgrade guide](https://www.netbsd.org/docs/guide/en/chap-upgrading.html) for the base system.
