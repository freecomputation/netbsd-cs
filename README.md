# NetBSD-CS

<p align="center">
  <img src="docs/assets/netbsd-cs-logo.png" alt="NetBSD-CS project logo" width="480" />
</p>

**A workstation for the study of computation itself.**

NetBSD-CS is an independent Free Computation project built on NetBSD. It brings
together a native UNIX desktop, programming languages, mathematics, formal
methods, parallel computing and an offline scientific workspace.

**Development preview — NetBSD 11.1, amd64, BIOS boot.** A community development
installation has been booted on a ThinkPad T420 with its original Lenovo BIOS.
The Libreboot X200 and the integrated offline image are still validation targets.
Chalk, our source-level Window Maker derivative, has run on a development T420
using a private build. There is no stable release yet.

| Start here | Where to go |
|---|---|
| Install on a BIOS machine | [Download an installation image](#download-an-installation-image) |
| Try the native desktop | [Chalk launcher and panel](#chalk-our-native-desktop) |
| Explore the scientific tools | [Reading Room](research/library.html) and [laboratory catalogue](research/README.md) |

## Download an installation image

| Image | Download | Status |
|---|---|---|
| NetBSD-CS integrated USB image (.img.gz) | [Candidate artifact](https://github.com/freecomputation/netbsd-cs/actions/runs/48454667919/artifacts/16366227942) · [Build record](https://github.com/freecomputation/netbsd-cs/actions/runs/48454667919) | Experimental; image build succeeded, installation not certified |
| Latest candidate builds | [Candidate image workflow](https://github.com/freecomputation/netbsd-cs/actions/workflows/candidate.yml) | Choose a successful run with the candidate artifact |
| Official NetBSD 11.1 amd64 BIOS USB image | [Download .img.gz](https://cdn.netbsd.org/pub/NetBSD/images/11.1/NetBSD-11.1-amd64-bios-install.img.gz) · [Official image directory and checksums](https://cdn.netbsd.org/pub/NetBSD/images/11.1/) | Upstream installer; install NetBSD-CS afterward |
| Permanent releases | [GitHub Releases](https://github.com/freecomputation/netbsd-cs/releases) | Permanent downloads appear here when published |

The candidate artifact is a ZIP containing
`NetBSD-CS-11.1-amd64-bios-candidate.img.gz`, `SHA512`, and `packages.lock`.
Sign in to GitHub to download Actions artifacts. The specific candidate above
expires on **2026-12-17 at 04:35 UTC**; newer successful builds can be found in
the workflow linked above. Select **netbsd-cs-UNTESTED-candidate**, not
**offline-bundle**. If no candidate is available, use the official NetBSD image
and the Git installation procedure below. An Actions build passing is not proof
that its image installs and boots successfully.

## 1. Prepare the installation USB

You need an amd64 computer with BIOS boot support, a backup of your data,
a USB drive (at least 16 GB for the integrated candidate), and network access
for the online installation route.

1. Download one of the images above. For the candidate, extract the ZIP first.
2. Verify the compressed image against its accompanying checksum. On Linux,
   in the extracted candidate directory, run `sha512sum -c SHA512`.
   On other systems, calculate the SHA-512 digest with
   `openssl dgst -sha512 NetBSD-CS-11.1-amd64-bios-candidate.img.gz`
   and compare it with SHA512. For the official image, use NetBSD's published
   checksums and signature verification guidance.
3. Decompress the .img.gz using an archive utility or `gzip -dk IMAGE.img.gz`
   (replace IMAGE with the actual filename).
4. Use a raw USB image writer such as [Raspberry Pi Imager](https://www.raspberrypi.com/software/)
   with **Use custom**, and select the decompressed .img file.
   **Writing the image erases the selected USB drive.** Verify its capacity
   and identity before writing. Do not copy the image as an ordinary file.
5. Allow the writer to finish verification, then safely eject the USB.

A checksum shipped alongside an unsigned candidate detects corruption but
does not independently authenticate its publisher. No signed stable image is
currently supplied by this project. Maintainers can follow the [image publication guide](docs/releases.md) to publish a checked, explicitly experimental candidate as a permanent prerelease.

## 2. Install the operating system

For a normal Lenovo BIOS, select the USB in the boot menu (often F12).
For an X200 with Libreboot, read the [SeaBIOS boot guide](docs/libreboot.md)
first. Do not flash or modify your firmware to follow this guide.

1. Boot the installer and choose Install NetBSD.
2. Select the intended internal disk. **Partitioning or using the entire disk
   can destroy existing data.** Do not select a disk that contains files you
   intend to keep.
3. For a dedicated legacy-BIOS test machine, traditional MBR partitioning
   and NetBSD BIOS console bootblocks are a known working configuration on
   the T420. GPT/UEFI and dual-boot configurations require separate planning.
4. Choose **Full installation** to include the compiler and X11 sets.
   Use **CD-ROM / DVD / install image media** as the source when the sets
   are available on the USB.
5. Set a root password; create an ordinary user and authorize administrative
   access only if appropriate (for example, membership in wheel for su).
6. Configure wired or wireless networking and ensure entropy is initialized.
   If the installer cannot obtain entropy, consult
   [entropy(7)](https://man.netbsd.org/entropy.7). Do not use a publicly
   posted random seed or disable security checks.
7. Finish configuration, remove the USB when prompted to reboot, and log in
   to the installed system as your ordinary user.

The candidate is intended to provision its core packages offline. The official
image needs step 3 below. If a candidate fails to install or boot, retain its
build revision and error output and report the problem; do not repeatedly erase
the disk. See the [full installation guide](docs/install.md) and
[official NetBSD guide](https://www.netbsd.org/docs/guide/en/chap-exinst.html).

## 3. Install NetBSD-CS from Git (or initialize an existing candidate)

The current provisioning scripts require NetBSD 11.1 amd64, networking, and
the compiler and X11 sets. Run commands in a terminal.

Check the installed system:

```sh
uname -r
uname -m
git --version
```

If Git is missing, enter a root shell with `su`, then run:

```sh
env PKG_PATH=https://cdn.NetBSD.org/pub/pkgsrc/packages/NetBSD/x86_64/11.1/All pkg_add git
exit
```

As your **ordinary user**:

```sh
cd ~
git clone https://github.com/freecomputation/netbsd-cs.git
cd netbsd-cs
sh install.sh --plan
```

Review the exact checkout, package list and installation scripts before
granting root access. From that same directory:

```sh
su
sh install.sh --apply
exit
```

Enter the root password for su and type yes only when you approve the
displayed revision. If installation fails, resolve the reported error before
continuing. An existing candidate with a working current csupdate can skip
the Git bootstrap and proceed to initialization:

```sh
/usr/local/bin/csupdate init
/usr/local/bin/csupdate status
/usr/local/bin/csupdate doctor
/usr/local/bin/csupdate lab
```

These commands create your workspace, report the deployed revision, check
installed tools and run small functional experiments. Existing personal
configuration is preserved by init.

If csupdate is not on your PATH, use its full path `/usr/local/bin/csupdate`
throughout this guide.

## 4. Start the desktop

If you are logged into a text console, as your ordinary user run:

```sh
startx
```

If you use XDM, its session startup file is ~/.xsession rather than ~/.xinitrc.
If ~/.xsession does not exist, create it from the initialized configuration:

```sh
if [ ! -e ~/.xsession ] && [ ! -L ~/.xsession ]; then
    cp ~/.xinitrc ~/.xsession
    chmod +x ~/.xsession
fi
```

Log out and back in to XDM. Never start the desktop as root. If a personal
session file already exists, review it rather than overwrite it.

Once Window Maker is running:

```sh
csupdate desktop apply
csupdate controls apply
```

Restart Window Maker or log out and back in. Use **Windows+Space** or
right-click the desktop to open the application menu. Use Alt+F4 to close,
Alt+F10 to maximize, and Alt+F8 to enter keyboard move/resize (Ctrl+arrow to resize on stock Window Maker).
The R/M persistent resize/move mode belongs to the experimental Chalk source
derivative, not the stock binary. See [desktop conventions](docs/desktop.md).

## 5. Optional everyday applications

These are separately installed so missing packages cannot block the core
workstation. In a root shell:

```sh
su
csupdate browser firefox
csupdate browser dillo
csupdate browser lynx
csupdate terminal
csupdate network install
csupdate desktop install
exit
```

Choose only the applications you need. Approve each package transaction after
review. Firefox, Dillo and Lynx are available as optional browsers.
Ledger uses native XTerm and Bash. Press **Tab** to complete commands and
paths. Try typing `csupdate chalk bu` or `csupdate lab ins` and pressing Tab.
The workstation includes Bash completion scripts for tools such as Git.
On an older installation, run `csupdate terminal` as root to add them.
The optional tint2 panel and PCManFM file manager are transitional components,
not the final Chalk desktop architecture.

As your ordinary user, use `csupdate desktop menu` to refresh the application
menu. Open **Files** for PCManFM or run `tint2` from a terminal if you installed
the optional desktop tools. The Wi-Fi manager uses existing NetBSD services.
See [network setup](docs/network.md) for control-socket permissions and
connection recovery.

## 6. Use your scientific workstation

Your personal files are organized under `~/computation`:

```text
algorithms/         architecture/       operating-systems/
languages/          mathematics/        formal-methods/
parallel-computing/ networking/         cryptography/
papers/
```

The installed scientific profile includes C/C++, Git, Emacs, Python, Rust,
OCaml, Common Lisp, Scheme, Lua, Maxima, Octave, PARI/GP, Z3, Open MPI,
Graphviz and SQLite. Package availability depends on the configured repository.
Open **Research → Reading Room** from the desktop menu, or run
`csupdate launch reading-room`. With Dillo, Firefox or Lynx installed, the
Reading Room opens locally and links to the handbook, source examples and
online references. Without a browser, Ledger opens the text catalogue.

```sh
csupdate lab --list
csupdate lab insertion invariant
csupdate lab
```

The runner reports passed and failed experiments and missing tools. Run
`csupdate resources` to locate the bundled sources, then copy exercises into
your personal workspace before editing.

## 7. Update and maintain NetBSD-CS

Check for an update as an ordinary user:

```sh
csupdate check
```

Apply a reviewed update as root:

```sh
su
csupdate upgrade
exit
```

No manual commit hash is needed with the current updater. It displays the exact
revision, commit history and changed-file summary before asking for approval.
Review the source before typing yes: this is an unsigned development channel.
Explicit full-SHA and signed update modes remain available; see
[update security and maintenance](docs/updates.md).

If an older updater requires a SHA, refresh a trusted existing Git checkout
with `git pull --ff-only` as your ordinary user (or clone it as in step 3),
review the code, then run `sh install.sh --apply` as root from the checkout.
This installs the newer updater without manually entering a hash.

Useful commands:

| Command | Run as | Purpose |
|---|---|---|
| csupdate status | User | Active revision and base OS |
| csupdate doctor | User | Installed tools and hardware |
| csupdate lab [LAB ...] | User | Run all or selected scientific experiments |
| csupdate graphics | User | Read-only X11 graphics diagnostics |
| csupdate network status | User | Interfaces, routes and Wi-Fi status |
| csupdate controls safe | User | Conservative outline move/resize |
| csupdate controls restore | User | Restore original Window Maker controls |
| csupdate desktop restore | User | Restore original desktop menu/style |
| csupdate packages | Root | Review and upgrade pkgsrc packages |
| csupdate audit | Root | Check installed packages for known vulnerabilities |
| csupdate rollback | Root | Switch to previous project revision |
| csupdate system | User | Base NetBSD update instructions |
| csupdate help | User | Complete command list |

Project rollback does not downgrade packages, the base OS, or personal desktop
settings. Back up before major changes. Never disable TLS verification,
clear a TPM, or flash firmware to work around a package or installer failure.

## Chalk: our native desktop

Use **Windows+Space** for the application menu. In the Chalk build, the dash
button minimizes a window and the square beside Close maximizes it or restores
its previous size. Open **Image Viewer** from the menu or run
`csupdate launch images "/path/to/image.png"` to open a local image in Viewnior.

The workstation includes DejaVu and Noto fonts with wide script coverage,
CJK glyphs, and color emoji. Chalk uses Pango for text layout and font fallback
in title bars and the panel. Emoji appearance in other apps depends on their
renderers.

From a running Window Maker session, run `csupdate chalk ui` as your ordinary
user to build the X11 components. Open the launcher with
`csupdate launch launcher` or with **Ctrl+Alt+Space** after applying the Chalk
menu. Try searching for `research`, `number theory`, or `wifi`. Run
`csupdate panel` to open the task and status panel.

Chalk is a maintained source-level derivative of Window Maker 0.96.0.
Its first C changes add larger resize targets, predictable double-click
maximize and persistent keyboard resize. The patched source can be prepared
with `csupdate chalk source` by an ordinary user. The experimental
`csupdate chalk build` command attempts a native build into a private directory
without altering the running desktop. Use `csupdate chalk enable` to select a
completed private build for the next login and `csupdate chalk disable` to
return to stock. Existing Chalk users should rebuild with `csupdate chalk build`,
run `csupdate chalk ui`, then run `csupdate chalk enable` and log back in.
Use `csupdate desktop menu` for the refreshed menu and `csupdate controls apply`
to set Windows+Space in existing preferences. This is experimental; do not
overwrite the system Window Maker.
See the [Chalk architecture and validation plan](docs/chalk.md).

We aim to own the desktop interaction model, task switcher, launcher, settings,
session and status interfaces while preserving native UNIX interoperability.
No browser engine, Electron or unrelated desktop environment is required by
the core desktop. Modern browsers are available by choice.

## Development and support

- [Report an issue](https://github.com/freecomputation/netbsd-cs/issues/new):
  include hardware model, relevant build revision, steps to reproduce,
  and sanitized diagnostic output. Never include passwords or Wi-Fi secrets.
- [CI and image builds](https://github.com/freecomputation/netbsd-cs/actions)
- [Integrated image builder](docs/integrated.md) and [offline bundle](docs/offline.md)
- [Image build design](docs/image.md) and [Libreboot compatibility](docs/libreboot.md)

Release gates include offline VM installation, boot from the installed disk,
scientific toolchain tests, real hardware networking/graphics, and suspend/resume.
The X200 Libreboot path and Chalk desktop integration on NetBSD hardware remain
validation targets. Host CI also exercises launcher interaction in a virtual
X11 display.

## License

Independent NetBSD-CS code and original documentation: [BSD-2-Clause](LICENSE).
Chalk's Window Maker derivative patches: GPL-2.0-or-later, with upstream
copyright notices preserved; see [Chalk notice](config/chalk/NOTICE).
NetBSD, pkgsrc and third-party software retain their respective licenses.
NetBSD-CS is an independent project, not affiliated with the NetBSD Foundation.
