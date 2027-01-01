#!/bin/sh
# Repeat the four historical NetBSD regression groups on the installed GENERIC kernel.
. /mnt/guard.sh
[ "$(cksum -q -a SHA256 /netbsd)" = dab2ca37f505ecb3a4834a7eeab3f7c98c0c02021fdd92193bc8c99d4b370a0e ] || fail 'Unexpected GENERIC kernel'
case "$(sysctl -n kern.root_device)" in
    dk0)
        dkctl wd0 listwedges |grep -Eq '^dk0: .* type: ffs$' || fail 'Wrong parent disk for the FFS wedge'
        mount | grep -q '^/dev/dk0 on / type ffs' || fail 'Unexpected root wedge';;
    wd0) mount | grep -q '^/dev/wd0a on / type ffs' || fail 'Unexpected root disk';;
    *) fail 'Unexpected root device';;
esac
work=$(mktemp -d /var/tmp/qa-atf.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
export HOME=$work
ping -n -c 3 127.0.0.1 >"$work/ping"
grep -q '0.0% packet loss' "$work/ping" || grep -q ' 0% packet loss' "$work/ping" || fail 'Loopback check failed'
echo 'Installed GENERIC, FFS and loopback checked'
run_group() (
    group=$1;shift
    cd "/usr/tests/$group"
    echo "ATF $group"
    rc=0
    atf-run "$@" >"$work/out" || rc=$?
    atf-report <"$work/out" >"$work/report"
    grep -iE 'skipped|expected fail|known bug' "$work/report" | grep -v 'test cases' |head -30
    tail -9 "$work/report"
    [ "$rc" = 0 ] || { grep -iE 'failed|error|timeout' "$work/report" |tail -7; exit 1; }
)
run_group bin cat cp dd expr
run_group lib/libc/sys t_fork t_pipe t_pipe2 t_poll t_select t_socketpair t_dup t_mmap
run_group lib/libpthread t_barrier t_join t_equal t_once
run_group kernel t_fcntl t_fdpass t_filedesc
printf 'All four ATF groups completed.\n'
