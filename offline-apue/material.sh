#!/bin/sh
# Assemble the offline APUE material in a fresh cache directory.
set -eu
cd "$1"
mkdir docs labs
cat >README.txt <<'APUE_FILE_END'
NetBSD-CS | Offline UNIX workstation | NetBSD 11.1 amd64
For an existing Full install with compiler, X11 and manual sets.
No repartitioning. No desktop, shell, display manager or boot changes.

On the connected machine download the archive and SHA512 into a new folder.
Verify with sha512sum -c SHA512 there. Copy both onto a FAT32 flash drive as
ordinary files. This is not boot media. Do not use dd. Eject cleanly.
The checksums detect transfer damage. This release is not digitally signed.
Use only the trusted GitHub release and check the published build log.

On the EliteDesk use su - and identify the stick with dmesg and disklabel sd0
(substitute the detected disk). Locate its MSDOS partition. ONLY if sd0e is
that partition and /mnt is unused, run as root:

    mount -t msdos -o ro /dev/sd0e /mnt
    ls /mnt
    mkdir -m 700 /root/apue-kit
    cd /root/apue-kit
    cp /mnt/apue.tgz /mnt/SHA512 .
    umount /mnt
    test "$(cksum -a SHA512 -q apue.tgz)" = "$(awk '{print $1}' SHA512)" && tar xzf apue.tgz

Stop on errors. Use a new empty root-owned folder each time. Check /usr
and /var free space. Review the package list and any reported advisories.

    cd apue
    sh update.sh plan
    sh update.sh

Default core includes GNU Make, tmux, Bash, SQLite, pkgconf, development
libraries and all labs. The full option adds Emacs, Git, Python and other
packages with outstanding advisories in the official NetBSD repository.
Read docs/advisories.txt first. Use trusted local files only. A nonzero
full plan is expected when advisories exist. For this optional profile run
sh update.sh plan full and sh update.sh install full. Only proceed if you
accept the listed risks. Use check full or upgrade full for that profile.
Type yes only after review. The install reads local packages only. When
finished type exit, then run the printed start.sh command as your regular
user. A fresh home workspace is created and tested. No existing labs are
overwritten. Use export PATH=/usr/pkg/bin:/usr/pkg/sbin:$PATH if needed.
Use sh update.sh check to recheck the packages and sh update.sh audit for
installed packages against this bundle's dated advisory snapshot.

UPDATES AND LIMITS
Use a fresh bundle for newer tools. If older package versions are detected,
review plan, back up the system and /usr/pkg/etc, then use sh update.sh upgrade.
This opts into pkg_add -u for the listed packages. Package operations are
not atomic. A failed installation may leave some packages installed. Correct
the cause and rerun plan. /var/db/apue-usb records inventories, not backups.
No forced conflicts, removal of unrelated packages or automatic downgrades.
The offline audit covers pkgsrc only and cannot detect newly published issues.
If the EliteDesk already has different packages, test on a copy before upgrading.
The package cache and manuals can be kept for later offline use.

Base system security fixes require their own NetBSD advisories, signed sets
or patches. No kernel or system configuration is overwritten by this kit.
Use uname -a and read /etc/release. Check https://www.netbsd.org/support/security/
on the connected machine and compare the affected branches and fix dates.
Use the matching official upgrade media for a new release after backup.
Do not extract replacement base sets onto a running system by hand.
APUE_FILE_END
cat >docs/GUIDE.txt <<'APUE_FILE_END'
UNIX systems programming on NetBSD 11.1                    APUE / 1992

Use the first edition alongside these original labs. Work in your personal
labs directory. Start with make check. Make one change, predict the result,
then record both the result and your explanation. The master copy under
/usr/local/share is there if you need a clean source file.

01  File I/O | chapter 3 | copy.c
    printf 'one\ntwo\n' | ./copy > sample
    ./copy < sample | wc -c
    Expect eight bytes. Reduce the buffer to three bytes and repeat.
    Why is a loop necessary even if write succeeds? Compare man 2 read,
    man 2 write and man 3 fread. Try an empty file and a binary file.

02  Open files | chapters 3 and 4 | offset.c
    ./offset
    Predict which position moves after lseek. Replace dup with a second
    open. Explain the difference between descriptors and open file
    descriptions. Read man 2 dup, man 2 open and man 2 lseek.

03  Processes and pipes | chapters 8 and 15 | relay.c
    make trace
    Locate pipe, fork, dup2, execve, read and wait in kdump output.
    NetBSD may use versioned syscall names. Which process writes each
    byte? Why must the parent close the write end before reading EOF?
    Change /bin/echo to a nonexistent path. Run ./relay and echo $?.
    Expect 127. Restore the path before continuing.
    gdb ./relay
    Inside GDB use break main, run, next, print fd, continue, quit.
    The descriptor values matter only after pipe succeeds.

04  Signals | chapter 10 | signal.c
    Block SIGUSR1, send it to this process and consume it with sigwait.
    Predict what happens if a second identical signal arrives before
    sigwait. Ordinary signals can coalesce. Read man 2 sigprocmask and
    man 2 kill. Use man -k sigwait to find the local manual.

05  Memory mapping | chapter 12 | mapping.c
    Compare MAP_SHARED and MAP_PRIVATE with this temporary file.
    Predict whether the first byte is X or a. Explain why the test
    intentionally fails for a private mapping. Read man 2 mmap.

06  Local IPC | chapter 15 | local.c
    No internet connection is needed. Change the length passed to recv
    to 4 and print the return value. Why is the rest of the message lost?
    Compare datagram and stream semantics in man 2 socketpair and man 2 recv.

WORKBENCH
    export PATH=/usr/pkg/bin:/usr/pkg/sbin:$PATH
    export MANPATH=/usr/share/man:/usr/X11R7/man:/usr/pkg/man:/usr/pkg/share/man
    emacs -nw relay.c           C-x C-s saves, C-x C-c exits
    git init                    use inside your personal labs directory
    git add *.c Makefile
    git diff --cached
    tmux new -s apue            Ctrl-b d detaches, tmux attach resumes
    make clean && gmake check   compare BSD make with GNU make
    pkg-config --cflags --libs libevent sqlite3
    cc -std=c99 -Wall -Wextra -g -O0 -o copy copy.c
    nm copy | more
    objdump -d copy | more
    sh network.sh               local diagnostics, may expose device IDs

Read man 1 cc, man 1 make, man 1 ktrace, man 1 kdump, man 1 gdb,
man 1 git, man 1 tmux and the Emacs tutorial (C-h t). Some manual
names vary. To browse a section directly use ls /usr/share/man/man2.
The packaged manuals and this guide are available without Wi-Fi.
Use the book for the historical BSD/SVR4 comparison. These programs
target contemporary POSIX interfaces, not the original author's code.
APUE_FILE_END
cat >labs/Makefile <<'APUE_FILE_END'
PROGS=copy offset relay signal local mapping
CFLAGS=-std=c99 -Wall -Wextra -g -O0
all: ${PROGS}
check: all
	sh check.sh
trace: relay
	ktrace -i -f relay.trace ./relay
	kdump -f relay.trace | more
clean:
	rm -f ${PROGS} relay.trace
APUE_FILE_END
cat >labs/check.sh <<'APUE_FILE_END'
#!/bin/sh
set -eu
t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
dd if=/dev/zero of="$t/input" bs=8193 count=1 2>/dev/null
./copy < "$t/input" > "$t/output"
cmp "$t/input" "$t/output"
./offset
./relay > "$t/output"
printf '%s\n' 'hello from the child' | cmp - "$t/output"
./signal
./local
./mapping
echo 'All six exercises passed.'
APUE_FILE_END
cat >labs/copy.c <<'APUE_FILE_END'
#define _POSIX_C_SOURCE 200809L
#include <unistd.h>
#include <errno.h>
#include <stdio.h>

int main(void) {
    char buf[4096];
    for (;;) {
        ssize_t n = read(STDIN_FILENO, buf, sizeof buf);
        if (n < 0 && errno == EINTR) continue;
        if (n < 0) { perror("read"); return 1; }
        if (!n) return 0;
        for (ssize_t i = 0; i < n;) {
            ssize_t m = write(STDOUT_FILENO, buf+i, (size_t)(n-i));
            if (m < 0 && errno == EINTR) continue;
            if (m <= 0) { perror("write"); return 1; }
            i += m;
        }
    }
}
APUE_FILE_END
cat >labs/local.c <<'APUE_FILE_END'
#define _POSIX_C_SOURCE 200809L
#include <sys/socket.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>
int main(void) {
    int fd[2];
    char data[32];
    const char msg[] = "local datagram";
    if (socketpair(AF_UNIX, SOCK_DGRAM, 0, fd) ||
        send(fd[0], msg, sizeof msg, 0) != (ssize_t)sizeof msg ||
        recv(fd[1], data, sizeof data, 0) != (ssize_t)sizeof msg) {
        perror("socketpair/send/recv"); return 1;
    }
    close(fd[0]); close(fd[1]);
    if (memcmp(data, msg, sizeof msg)) return 1;
    puts(data);
    return 0;
}
APUE_FILE_END
cat >labs/mapping.c <<'APUE_FILE_END'
#define _POSIX_C_SOURCE 200809L
#include <sys/mman.h>
#include <unistd.h>
#include <stdio.h>
int main(void) {
    FILE *f = tmpfile();
    if (!f || fputs("abc", f) == EOF || fflush(f)) { perror("tmpfile/write"); return 1; }
    char *p = mmap(NULL, 3, PROT_READ | PROT_WRITE, MAP_SHARED, fileno(f), 0);
    if (p == MAP_FAILED) { perror("mmap"); return 1; }
    p[0] = 'X';
    if (msync(p, 3, MS_SYNC) || munmap(p, 3)) { perror("sync/unmap"); return 1; }
    rewind(f);
    int first = fgetc(f);
    fclose(f);
    printf("first byte %c\n", first);
    return first != 'X';
}
APUE_FILE_END
cat >labs/network.sh <<'APUE_FILE_END'
#!/bin/sh
echo 'Attached network interfaces'
ifconfig -l
echo 'USB vendor and product IDs'
usbdevs -v || echo 'Run usbdevs -v as root if access was denied.'
echo 'Kernel attachment messages'
dmesg | grep -Ei 'netgear|ethernet|wireless|802\.11|ugen[0-9]|^wm[0-9]|realtek|mediatek|ralink' || :
echo 'A USB device listing alone does not confirm Wi-Fi support.'
APUE_FILE_END
cat >labs/offset.c <<'APUE_FILE_END'
#define _POSIX_C_SOURCE 200809L
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
int main(void) {
    int a = open("offset.c", O_RDONLY);
    int b = dup(a);
    int c = open("offset.c", O_RDONLY);
    if (a < 0 || b < 0 || c < 0) { perror("open/dup"); return 1; }
    if (lseek(a, 7, SEEK_SET) < 0) { perror("lseek"); return 1; }
    off_t shared = lseek(b, 0, SEEK_CUR), own = lseek(c, 0, SEEK_CUR);
    printf("duplicate %lld, independent %lld\n", (long long)shared, (long long)own);
    close(c); close(b); close(a);
    return shared != 7 || own != 0;
}
APUE_FILE_END
cat >labs/relay.c <<'APUE_FILE_END'
#define _POSIX_C_SOURCE 200809L
#include <sys/wait.h>
#include <stdio.h>
#include <unistd.h>
#include <errno.h>
#include <stdlib.h>

static void fail(const char *why) { perror(why); exit(EXIT_FAILURE); }

int main(void)
{
    int fd[2], status;
    char buf[128];
    if (pipe(fd) < 0) fail("pipe");
    pid_t child = fork();
    if (child < 0) fail("fork");
    if (child == 0) {
        close(fd[0]);
        if (dup2(fd[1], STDOUT_FILENO) < 0) _exit(126);
        if (fd[1] != STDOUT_FILENO) close(fd[1]);
        execl("/bin/echo", "echo", "hello from the child", (char *)NULL);
        _exit(127);
    }
    close(fd[1]);
    for (;;) {
        ssize_t n = read(fd[0], buf, sizeof buf);
        if (n < 0 && errno == EINTR) continue;
        if (n < 0) fail("read");
        if (!n) break;
        if (fwrite(buf, 1, (size_t)n, stdout) != (size_t)n) fail("fwrite");
    }
    close(fd[0]);
    while (waitpid(child, &status, 0) < 0)
        if (errno != EINTR) fail("waitpid");
    if (fflush(stdout) != 0) fail("fflush");
    return WIFEXITED(status) ? WEXITSTATUS(status) : EXIT_FAILURE;
}
APUE_FILE_END
cat >labs/signal.c <<'APUE_FILE_END'
#define _POSIX_C_SOURCE 200809L
#include <signal.h>
#include <stdio.h>
#include <unistd.h>
int main(void) {
    sigset_t set, old;
    int signo = 0;
    sigemptyset(&set);
    sigaddset(&set, SIGUSR1);
    if (sigprocmask(SIG_BLOCK, &set, &old) || kill(getpid(), SIGUSR1)) {
        perror("block/send"); return 1;
    }
    if (sigwait(&set, &signo) || signo != SIGUSR1) return 1;
    puts("consumed pending SIGUSR1");
    return sigprocmask(SIG_SETMASK, &old, NULL) != 0;
}
APUE_FILE_END
cat >start.sh <<'APUE_FILE_END'
#!/bin/sh
set -eu
[ "$(id -u)" != 0 ] || { echo 'Return to your normal login with exit first.'; exit 1; }
unset CDPATH
cd "$(dirname "$0")"
target="$HOME/$(basename "$PWD")"
if ! mkdir "$target"; then echo "Leaving $target untouched. Choose a fresh directory to copy the labs manually."; exit 1; fi
cp -R labs docs "$target/"
cd "$target/labs"
export PATH=/usr/pkg/bin:/usr/pkg/sbin:$PATH
make check
printf 'Read %s/docs/GUIDE.txt\n' "$target"
APUE_FILE_END
