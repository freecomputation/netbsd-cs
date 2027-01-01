#!/bin/sh
# Add the integers 1 through 100. Run as an ordinary user with the languages profile.
set -eu
export PATH=/bin:/usr/bin:/usr/pkg/bin:/usr/pkg/java/openjdk21/bin LC_ALL=C
[ "$(id -u)" != 0 ] || { echo 'Run this lab as an ordinary user.' >&2; exit 2; }
if [ "$#" = 0 ]; then set -- ruby tcl ocaml sml prolog hare idris java haskell go; fi
for name do
    case "$name" in ruby|tcl|ocaml|sml|prolog|hare|idris|java|haskell|go) ;;
        *) echo 'Choose ruby, tcl, ocaml, sml, prolog, hare, idris, java, haskell or go.' >&2; exit 2;;
    esac
done
umask 077
work=$(mktemp -d /tmp/cs-compare.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
export HOME=$work TMPDIR=$work GOCACHE=$work/cache GOPATH=$work/go GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local GOMAXPROCS=1
cd "$work"
# Give each compiler its own directory. Do not let a later success hide a failure.
passed=0
for name do
    mkdir -p "$name"
    if sh -eu -s "$name" <<'TEST'
cd "$1"
case "$1" in
ruby)
    ruby34 -e 'puts (1..100).sum' >result;;
tcl)
    cat >sum.tcl <<'SRC'
set total 0
for {set i 1} {$i <= 100} {incr i} {incr total $i}
puts $total
SRC
    tclsh sum.tcl >result;;
ocaml)
    cat >sum.ml <<'SRC'
let rec sum n = if n = 0 then Z.zero else Z.add (Z.of_int n) (sum (n - 1))
let () = print_endline (Z.to_string (sum 100))
SRC
    ocamlfind ocamlopt -package zarith -linkpkg sum.ml -o sum
    ./sum >result;;
sml)
    cat >sum.sml <<'SRC'
fun sum 0 = 0 | sum n = n + sum (n-1);
val _ = print ("Sum=" ^ Int.toString(sum 100) ^ "\n");
SRC
    sml sum.sml </dev/null >output
    sed -n 's/^Sum=//p' output >result;;
prolog)
    cat >sum.pl <<'SRC'
sum(0, 0).
sum(N, S) :- N > 0, M is N-1, sum(M, T), S is M+1+T.
:- initialization((sum(100, X), write(X), nl, halt)).
SRC
    gplc -o sum sum.pl
    ./sum </dev/null >result;;
hare)
    cat >sum.ha <<'SRC'
use fmt;
export fn main() void = {
    let total: int = 0;
    for (let i: int = 1; i <= 100; i += 1) {
        total += i;
    };
    fmt::println(total)!;
};
SRC
    hare build -o sum sum.ha
    ./sum >result;;
idris)
    cat >Main.idr <<'SRC'
module Main
addUp : Nat -> Nat
addUp Z = Z
addUp (S k) = S k + addUp k
main : IO ()
main = printLn (addUp 100)
SRC
    idris -o sum Main.idr
    ./sum >result;;
java)
    cat >Sum.java <<'SRC'
class Sum {
    public static void main(String[] args) {
        System.out.println(java.util.stream.IntStream.rangeClosed(1, 100).sum());
    }
}
SRC
    openjdk21-javac Sum.java
    openjdk21-java -cp . Sum >result;;
haskell)
    echo 'main = print (sum [1..100] :: Integer)' >Sum.hs
    ghc -v0 -o sum Sum.hs
    ./sum >result;;
go)
    cat >sum.go <<'SRC'
package main
func main() {
    total := 0
    for i := 1; i <= 100; i++ { total += i }
    println(total)
}
SRC
    go126 build -trimpath -o sum sum.go
    ./sum >result 2>&1;;
esac
[ "$(cat result)" = 5050 ] || { echo 'Expected 5050. Observed output follows.' >&2; cat result >&2; exit 1; }
TEST
    then
        printf '%s  5050\n' "$name"
        passed=$((passed + 1))
    else
        printf '%s  FAILED\n' "$name" >&2
    fi
done
printf '%d of %d language checks passed.\n' "$passed" "$#"
[ "$passed" = "$#" ]
