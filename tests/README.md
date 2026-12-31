# Checking a native candidate

## In the checkout

Run `sh tests/check.sh` as an ordinary user in a clean checkout. The suite covers the launcher, deployment choices, lab results, help, reading menu, archive filters, content pins and disk geometry. It does not exercise a real installer. Use an isolated X server with private authentication for the optional Chalk tests.

## After building

Use the exact checkout that produced the candidate. From its root, set `build` to the completed output directory. The inspection pass reads several GiB. It does not unpack software or run anything in the archive.

```sh
build=$(cd ../first && pwd -P)
python3.13 -B tests/inspect-catalog.py "$build/offline.tar" "$(git rev-parse HEAD)"
(cd "$build" && cksum -a SHA256 -c SHA256)
```

Inspect both independent builds and compare the image files with `cmp` as described in [the native build guide](../docs/integrated.md). Archive inspection covers entry types, ownership, timestamps, package and book checksums, project pins and all profile lists. Build-time verification authenticates the signed inputs. Verify an image obtained from another system against an independently trusted digest before booting it.

## On the installed guest

Follow [the installation test](../docs/install.md) on a blank virtual disk. Remove the installation medium. Boot that disk with networking disabled. Log in as the new ordinary user before adding packages or updating the project. Run the following command in the guest.

```sh
sh /usr/local/share/netbsd-cs/offline/dist/tests/installed.sh
```

The check compares the exact installed package list and project revision with the medium, tests access to protected paths, reads all ten menu choices and runs the foundation experiments. Record the printed package digest and lab totals. Repeat on a second fresh installation. Use separate passwords. Do not copy password databases, random seeds or machine identities between machines.

Log out and check `csupdate security` and `csupdate offline verify` from the guest root account. Review the entropy, memory protections, services, checksums and advisory report. Check the refusal paths and optional profiles separately. A warned profile can deliberately change the security result. Keep these tests on disposable systems. Check graphics and real hardware separately before changing the [release status](../docs/releases.md).
