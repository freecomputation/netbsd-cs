#!/bin/sh
# Run as the student in a disconnected NetBSD-CS installation, with QA CD mounted.
set -eu
umask 077
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/pkg/bin:/usr/pkg/sbin:/usr/X11R7/bin:/usr/pkg/java/openjdk21/bin LC_ALL=C
[ "$(id -u)" != 0 ] && [ "$(cat /mnt/QA_ID)" = netbsd-cs-disconnected-qa ] && [ "$(uname -srm)" = 'NetBSD 11.1 amd64' ] || exit 2
base=/usr/local/share/netbsd-cs/offline
[ -s "$base/REVISION" ] && [ -d "$HOME/computation" ] || exit 2
work=$(mktemp -d "$HOME/qa.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
cd "$work"
export TMPDIR="$work" HOME="$work" GOCACHE="$work/go-cache" GOPATH="$work/go" GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local GOMAXPROCS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
pass() { printf 'PASS %s\n' "$1"; }
exact() { label=$1; shift; result=$("$@"); if [ "$result" != 42 ]; then printf 'Unexpected %s result\n' "$label" >&2; exit 1; fi; pass "$label"; }
case "${1:-}" in
foundation)
    printf '#include <iostream>\nint main(){std::cout << 6*7 << "\\n";}\n' > cxx.cc
    c++ -std=c++17 -Wall -Wextra -Werror cxx.cc -o cxx
    exact 'C++' ./cxx
    csupdate offline find ocaml > tools
    grep -Fq 'extended languages workstation*' tools
    csupdate offline find python313 > tools
    grep -Fq '[package advisory]' tools
    csupdate offline find / > tools
    [ "$(grep -c '^   Profiles ' tools)" -eq "$(awk 'END {print NR-1}' "$base/packages.tsv")" ]
    [ "$(grep -Fc '[package advisory]' tools)" -eq 31 ]
    pass 'catalog search'
    mkdir -m 700 kit
    tar -xzf "$base/projects/codex-media.tar.gz" -C kit
    (cd kit/codex-netbsd && cksum -a SHA256 -c SHA256 >/dev/null && [ "$(cat PORT_COMMIT)" = "$(awk '$1=="codex-netbsd" {print $2}' "$base/projects/REVISIONS")" ])
    kit/codex-netbsd/codex --version > version
    grep -F '0.180.0' version
    pass 'Codex optional kit, no model session'
    (cd "$base/projects/mt7921u" && sh tools/install-firmware.sh --check >/dev/null)
    pass 'wireless firmware check'
    for n in Guide Internals bgc bgipc bgnet bgnet0; do
        [ "$(dd if="$base/books/shelf/library/$n.pdf" bs=5 count=1 2>/dev/null)" = '%PDF-' ]
    done
    pass 'six shelf PDFs'
    ;;
languages)
    csupdate lab --extra languages
    dune --version
    pass 'Ten languages and Dune'
    ;;
extended)
    echo '# NetBSD-CS' > paper.md
    pandoc -f markdown -t html paper.md > paper.html
    grep -Fq 'NetBSD-CS' paper.html
    pass Pandoc
    printf 'syntax = "proto3";\nmessage Sample {uint32 n = 1;}\n' > sample.proto
    protoc --descriptor_set_out=sample.pb sample.proto
    test -s sample.pb
    pass Protobuf
    printf 'rule copy\n  command = cp $in $out\nbuild report.html: copy paper.html\n' >build.ninja
    ninja >/dev/null
    cmp report.html paper.html
    pass Ninja
    rlwrap --version
    bochs -help > bochs.txt 2>&1 || grep -iq 'usage' bochs.txt
    grep -iq 'bochs' bochs.txt
    pass 'rlwrap and Bochs'
    echo '#include <gmp.h>' > big.c
    echo 'int main(void) { mpz_t z; mpz_init_set_ui(z,7); mpz_mul_ui(z,z,6); gmp_printf("%Zd\n",z); mpz_clear(z); return 0; }' >> big.c
    cc -I/usr/pkg/include -L/usr/pkg/lib -Wl,-R/usr/pkg/lib -o big big.c -lgmp
    exact GMP ./big
    ;;
workstation)
    exact Python python3.13 -c 'print(6*7)'
    exact Emacs emacs -Q --batch --eval '(princ (* 6 7))'
    printf 'fn main(){println!("{}",6*7);}\n' > answer.rs
    rustc --edition=2024 -o rust answer.rs
    exact Rust ./rust
    exact Octave octave-cli --no-init-file --quiet --eval 'disp(6*7)'
    printf 'digraph G { a -> b }\n' | dot -Tsvg >graph.svg
    grep '<svg' graph.svg >/dev/null
    pass Graphviz
    csupdate lab --extra mpi
    pass 'Open MPI single process'
    csupdate chalk source
    test -d "$HOME/computation/operating-systems/chalk"
    pass 'offline Chalk tree'
    ;;
mathematics)
    exact R Rscript --vanilla -e 'cat(6*7)'
    exact 'NumPy SciPy SymPy' python3.13 -c 'import numpy as np, scipy.linalg, sympy; print(int(round(scipy.linalg.det(np.diag([6.,7.])))) + int(sympy.sin(0)))'
    MPLBACKEND=Agg python3.13 -c 'import matplotlib.pyplot as p; p.plot([1,2],[3,4]); p.savefig("plot.png")'
    test -s plot.png
    pass 'Matplotlib headless plot'
    ;;
systems)
    echo '#include <stdio.h>' > answer.c
    echo 'int main(void){ printf("%d\n",6*7); return 0; }' >>answer.c
    clang -Wall -Werror answer.c -o clang-test
    exact Clang ./clang-test
    zig version
    bison --version >/dev/null
    flex --version
    qemu-system-x86_64 --version
    pass 'Zig, Bison, flex and QEMU versions'
    ;;
writing)
    printf '\\documentclass{article}\n\\begin{document}\nNetBSD-CS\\end{document}\n' > paper.tex
    pdflatex -interaction=nonstopmode -halt-on-error paper.tex >latex.log || { tail -12 latex.log; exit 1; }
    test -s paper.pdf
    pass 'LaTeX to PDF'
    ;;
desktop)
    pdftotext -f 1 -l 2 "$base/books/shelf/library/Guide.pdf" text
    [ -s text ]
    pass 'Poppler book extraction'
    browser=$(command -v firefox)
    [ -x "$browser" ] && command -v dillo && command -v pcmanfm && command -v viewnior
    pass 'desktop application paths'
    ;;
*) exit 2;;
esac
printf 'Course checks passed for %s\n' "$1"
