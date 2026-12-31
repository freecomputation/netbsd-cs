# Software on the native image

The BIOS image carries all 20 selected NetBSD sets, five source sets and 792 distinct pkgsrc archives. These include dependencies shared across profiles. A fresh system installs the foundation. Additional profiles can be selected independently. Packages are stored under `/usr/local/share/netbsd-cs/offline/All`.

## Choosing tools

Start as an ordinary user. No network connection is needed for these commands.

```sh
csupdate offline
csupdate offline find ocaml
csupdate offline find math/ | less
csupdate offline show languages
csupdate offline show workstation | less
csupdate doctor
csupdate security
```

`find` searches package names and pkgsrc paths for a literal word or fragment, ignoring case. For instance, `ocaml` also finds Findlib and Dune. Each result lists the profiles providing it. A star marks a profile containing at least one package with an advisory. The separate `[package advisory]` label applies to that exact version. The catalog describes what is available on the medium. Check `pkg_info -a` for what is already installed.

The table counts **distinct package versions with advisory matches** against the signed database dated 24 December 2026. `csupdate offline` counts individual advisory lines, so its numbers can be larger. There are 31 distinct affected versions across all profiles. An empty report is a point-in-time result. New advisories and base-system updates need separate review.

| Profile | Packages | With matches | Examples |
|---|---:|---:|---|
| foundation | 46 | 0 | Git, Bash, tmux, ripgrep, GNU Make, CMake, Lua, Guile, SBCL, SQLite, Maxima, Z3 |
| languages | 123 | 0 | Go 1.26, Ruby 3.4, Tcl, GHC, OpenJDK 21, OCaml, Dune, Findlib, Zarith, GNU Prolog, SML/NJ, Idris, Hare |
| extended | 226 | 0 | Pandoc, GMP, OpenBLAS, GLPK, Ninja, rsync, protobuf, xdotool, Unicode fonts, rlwrap, Bochs |
| workstation | 243 | 13 | Python 3.13, Coq, Rust, Emacs, NASM, PARI/GP, Octave, Graphviz, Open MPI, Window Maker, Lynx, Viewnior, Chalk build tools |
| mathematics | 84 | 8 | R, NumPy, SciPy, Matplotlib, SymPy, ReportLab, gnuplot |
| systems | 165 | 14 | QEMU, Clang, LLVM, LLD, Zig, Meson, flex, Bison, Ninja and systems utilities |
| writing | 391 | 3 | Pandoc, TeX Live basic and LaTeX collections |
| desktop | 144 | 16 | Dillo, Firefox, tint2, PCManFM, Xfce Terminal, Wi-Fi manager, MuPDF, Poppler utilities, MPlayer |

The foundation, languages and extended profiles together provide 300 distinct packages. The NetBSD base provides C, C++, the native debugger and assembler, BSD make, shell utilities, manual pages, X11, twm and xterm. `csupdate launch scheme` finds Guile in its version-specific pkgsrc directory. The initial console and laboratory work without a graphical session.

With the workstation profile installed, run `csupdate lab checkpoint` as an ordinary user. It checks a live worker handoff, replays the computation in Python and checks the Coq continuity model. The proofs cover the model. The implementation still needs runtime tests.

## Installing additional tools

Use the local root console for package changes. Verify free space with `df -h /`. Keep a backup before adding a profile. Run these commands separately and inspect each result.

```sh
csupdate offline verify
csupdate offline install languages
csupdate offline install extended
csupdate security
```

The installer checks file integrity, the advisory signature and the exact saved report. It refuses a package version conflict. An interrupted `pkg_add` can leave some dependencies installed. Correct the failure and repeat the command on the same versions. A profile is recorded only after every expected package is present.

For profiles with advisory matches, use `csupdate offline show NAME` to review the warnings first. Prefer corrected packages. On an isolated disposable test system the explicit `--accept-advisories` argument allows the matching saved report for that one install. It cannot override a signature failure, changed report or checksum mismatch. Do not treat the frozen package set as a current update service.

## Package records

`packages.tsv` records exact versions, pkgsrc paths, archive sizes, installed sizes and declared license identifiers. The source of each profile is listed in [foundation.txt](../packages/foundation.txt), [core.txt](../packages/core.txt) and [profiles.txt](../packages/profiles.txt).

```sh
cd /usr/local/share/netbsd-cs/offline
less packages.tsv
awk -F '\t' '$2 ~ /^(lang|math|devel)\// { print $1, $2 }' packages.tsv
pkg_info -a | less
```

`csupdate books` lists printable guides, text editions and exercises. `csupdate projects` describes the local project source, the two optional kernels, the Theseus command and the optional Codex archive. `csupdate lab --list` lists the [hands-on experiments](../research/README.md).
