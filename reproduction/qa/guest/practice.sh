#!/bin/sh
# Additional functional checks as the ordinary user of a disconnected QA guest.
set -eu
umask 077
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/pkg/bin:/usr/pkg/sbin:/usr/X11R7/bin LC_ALL=C
[ "$(id -un)" = student ] && [ "$(uname -srm)" = 'NetBSD 11.1 amd64' ] || exit 2
[ "$(cat /mnt/QA_ID)" = netbsd-cs-disconnected-qa ] && [ -d "$HOME/computation" ] || exit 2
mount | grep -q '/dev/cd0[a-z] on /mnt type cd9660' || exit 2
base=/usr/local/share/netbsd-cs/offline
[ -s "$base/REVISION" ] || exit 2
work=$(mktemp -d "$HOME/practice.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
cd "$work"
export HOME="$work" TMPDIR="$work" XDG_CACHE_HOME="$work/cache" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export GIT_ALLOW_PROTOCOL=file GIT_TERMINAL_PROMPT=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PKG_CONFIG_PATH=/usr/pkg/lib/pkgconfig:/usr/pkg/share/pkgconfig:/usr/X11R7/lib/pkgconfig
pass() { printf 'PASS %s\n' "$1"; }
answer() { actual=$("$@"); if [ "$actual" != 42 ]; then echo 'Expected an exact result of 42' >&2; exit 1; fi; }
case "${1:-}" in
foundation)
    printf 'answer = 42\n' > lesson
    git init -q
    git add lesson
    git -c user.name=student -c user.email=student@netbsd-cs.invalid commit -qm 'Record the first lesson'
    git show HEAD:lesson > copy
    cmp lesson copy
    rg -Fqx 'answer = 42' copy
    git fsck --full --no-progress
    tmux -V
    bash --noprofile --norc -c 'test "$((6 * 7))" = 42'
    pass 'offline Git history, ripgrep, tmux version and Bash'
    cat >event.c <<'C'
#include <event2/event.h>
#include <stdio.h>
static void mark(evutil_socket_t fd, short what, void *result) {
    (void)fd;
    if (what & EV_TIMEOUT) *(int *)result = 42;
}
int main(void) {
    struct event_base *base = event_base_new();
    struct timeval t = { 0, 1000 };
    int result = 0;
    if (!base || event_base_once(base, -1, EV_TIMEOUT, mark, &result, &t) != 0) return 1;
    if (event_base_dispatch(base) < 0) return 1;
    event_base_free(base);
    printf("%d\n", result);
    return 0;
}
C
    cat > CMakeLists.txt <<'CMAKE'
cmake_minimum_required(VERSION 3.16)
project(lesson C)
find_package(PkgConfig REQUIRED)
pkg_check_modules(EVENT REQUIRED IMPORTED_TARGET libevent)
add_executable(example event.c)
target_link_libraries(example PRIVATE PkgConfig::EVENT)
CMAKE
    cmake -S . -B build -G 'Unix Makefiles' -DCMAKE_MAKE_PROGRAM=/usr/pkg/bin/gmake >configure.log 2>&1 || { tail -15 configure.log; exit 1; }
    cmake --build build >build.log 2>&1 || { tail -12 build.log; exit 1; }
    answer ./build/example
    pass 'CMake, pkg-config, GNU make and a libevent timer'
    ;;
languages)
    printf '(lang dune 2.9)\n' >dune-project
    printf '(executable (name big) (libraries zarith))\n' >dune
    printf 'let () = print_endline (Z.to_string (Z.mul (Z.of_int 6) (Z.of_int 7)))\n' >big.ml
    ocamlfind query zarith
    dune build big.exe
    answer ./_build/default/big.exe
    pass 'OCaml, Dune, Findlib and Zarith'
    ;;
extended)
    cat > score.lp <<'LP'
Maximize
 score: 6 x + 7 y
Subject To
 budget: x + y <= 6
End
LP
    glpsol --lp score.lp -o answer.txt >solve.log || { tail -10 solve.log; exit 1; }
    grep -Eq '^Status: +OPTIMAL' answer.txt
    grep -Eq '^Objective: +score = 42 ' answer.txt
    pass 'GLPK optimum'
    cat > dot.c <<'C'
#include <openblas/cblas.h>
#include <gdbm.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(void) {
    double x[] = {1, 2, 3}, y[] = {3, 6, 9};
    double result = cblas_ddot(3, x, 1, y, 1);
    datum key = {"answer", 6}, value = {(char *)&result, sizeof result};
    GDBM_FILE db = gdbm_open("answers", 0, GDBM_NEWDB, 0600, NULL);
    if (!db || gdbm_store(db, key, value, GDBM_INSERT)) return 1;
    gdbm_close(db);
    db = gdbm_open("answers", 0, GDBM_READER, 0, NULL);
    if (!db) return 1;
    value = gdbm_fetch(db, key);
    if (!value.dptr || value.dsize != sizeof result || memcmp(value.dptr, &result, sizeof result)) return 1;
    free(value.dptr);
    gdbm_close(db);
    printf("%.0f\n", result);
    return result == 42 ? 0 : 1;
}
C
    cc -std=c99 -I/usr/pkg/include -L/usr/pkg/lib -Wl,-R/usr/pkg/lib -o dot dot.c -lopenblas -lgdbm
    answer ./dot
    mkdir backup
    rsync -a answers backup/
    cmp answers backup/answers
    pass 'OpenBLAS dot product, GDBM reopen and local rsync copy'
    ;;
workstation)
    answer perl -e 'print 6*7'
    printf 'db 6*7\n' > constant.asm
    nasm -f bin -o constant constant.asm
    [ "$(cat constant)" = '*' ]
    printf 'msgid "example"\nmsgstr "42"\n' > lesson.po
    msgfmt -o lesson.mo lesson.po
    msgunfmt lesson.mo | grep -Fqx 'msgstr "42"'
    bindgen --version
    pkg-config --modversion pango
    pass 'Perl, NASM data declaration, gettext round trip and development tools'
    if [ -s "$base/guide/index.html" ]; then
        lynx -dump -nolist -width=76 "$base/guide/index.html" >guide
        grep -Fq 'NetBSD-CS' guide && grep -Fq 'python313-' guide || exit 1
        pass 'installed catalog in Lynx'
    fi
    ;;
mathematics)
    python3.13 - <<'PY'
from reportlab.pdfgen import canvas
from pathlib import Path
page = canvas.Canvas('report.pdf', pagesize=(360,240))
page.drawString(20,120,'6 times 7 equals 42')
page.showPage()
page.save()
data=Path('report.pdf').read_bytes()
if not data.startswith(b'%PDF-') or not data.rstrip().endswith(b'%%EOF'):
    raise ValueError('incomplete PDF')
PY
    printf 'set term dumb 60 15\nset title "NetBSD-CS"\nplot [0:4] x*x\n' >formula.gp
    gnuplot formula.gp >graph.txt
    grep -Fq 'NetBSD-CS' graph.txt
    pass 'ReportLab PDF generation and gnuplot terminal graph'
    ;;
systems)
    cat > calc.y <<'YACC'
%{
#include <stdio.h>
int yylex(void);
void yyerror(const char *s) { fprintf(stderr, "%s\n",s); }
%}
%token NUMBER
%%
input: NUMBER '*' NUMBER { printf("%d\n", $1 * $3); };
%%
int main(void) { return yyparse(); }
YACC
    cat > calc.l <<'LEX'
%option noyywrap
%{
#include "calc.tab.h"
%}
%%
[0-9]   { yylval = yytext[0] - '0'; return NUMBER; }
[ \n\t] { }
.       { return yytext[0]; }
%%
LEX
    bison -d calc.y
    flex -o lexer.c calc.l
    printf "project('lesson','c')\nexecutable('calculate', 'calc.tab.c','lexer.c')\n" >meson.build
    CC=clang meson setup --wrap-mode=nodownload obj >config.log 2>&1 || { tail -10 config.log; exit 1; }
    ninja -C obj >build.log 2>&1 || { tail -10 build.log; exit 1; }
    printf '6*7\n' > expr
    answer ./obj/calculate <expr
    pass 'Flex, Bison, Meson, Ninja and Clang calculator'
    printf 'define i32 @answer() { ret i32 42 }\n' >answer.ll
    llvm-as answer.ll -o answer.bc
    llvm-dis answer.bc -o roundtrip.ll
    grep -F 'ret i32 42' roundtrip.ll >/dev/null
    ld.lld --version
    pass 'LLVM bitcode round trip and LLD version'
    ;;
writing)
    printf 'The answer is **42**.\n' >paper.md
    pandoc -f markdown -t latex paper.md >body.tex
    printf '\\documentclass{article}\n\\begin{document}\n\\input{body.tex}\n\\end{document}\n' >report.tex
    pdflatex -no-shell-escape -interaction=nonstopmode -halt-on-error report.tex >tex.log || { tail -10 tex.log; exit 1; }
    test -s report.pdf
    pass 'Markdown through Pandoc and LaTeX to PDF'
    ;;
desktop)
    doc=$base/books/shelf/library/Guide.pdf
    mutool draw -q -r 36 -o page.png "$doc" 1
    [ "$(stat -f %z page.png)" -gt 128 ]
    command -v tint2 && command -v wpa_gui && command -v xfce4-terminal || exit 1
    mplayer -version >player.log 2>&1 || grep -i 'MPlayer' player.log >/dev/null
    pass 'MuPDF rasterization, desktop paths and media player version'
    ;;
*) exit 2;;
esac
printf 'Practice checks passed for %s\n' "$1"
