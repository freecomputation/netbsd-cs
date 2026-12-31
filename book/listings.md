# Source listings

Run python3 build.py to extract these, or use the release archive.

## Makefile

```
CFLAGS=-g -O0 -Wall -Wextra -std=c99
LABS=hello number count copy offset identity entries private buffer limits child launch session tty relay signal ready local mapping threads lock loop clock frame supervise journal position flags empty broken fifo half tcp pipeline
all: $(LABS)
threads: threads.c
	$(CC) $(CFLAGS) -pthread -o threads threads.c
events: events.c
	$(CC) -g -Wall -Wextra -o events events.c
check: all
	sh check.sh
clean:
	rm -f $(LABS) events
```

## broken.c

```c
#define _POSIX_C_SOURCE 200809L
#include <signal.h>
#include <errno.h>
#include <unistd.h>
#include <stdio.h>
int main(void)
{
    struct sigaction action = {0};
    action.sa_handler = SIG_IGN;
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGPIPE, &action, NULL)) return 1;
    int p[2];
    if (pipe(p) || close(p[0])) return 1;
    ssize_t n = write(p[1], "x", 1);
    if (n != -1 || errno != EPIPE) return 1;
    puts("no readers");
    return close(p[1]) != 0;
}
```

## buffer.c

```c
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv)
{
    (void)argv;
    if (setvbuf(stdout, NULL, _IOFBF, BUFSIZ)) return 1;
    if (fputs("waiting", stdout) == EOF) return 1;
    if (argc > 1) _Exit(0);
    return fflush(stdout) == EOF;
}
```

## check.sh

```
#!/bin/sh
set -eu
export LC_ALL=C
root=$PWD
t=$(mktemp -d /tmp/unixlab.XXXXXXXX)
trap 'rm -rf "$t"' EXIT
trap 'exit 1' INT HUP TERM
reject() { if "$@" 2>/dev/null; then echo "unexpected success: $*"; exit 1; fi; }
./hello A 'B C' | grep -F '[2] <B C>'
./number 12
reject ./number 12x
reject ./number 0
test "$(printf 'X\nY' | ./count)" = '3 bytes, 1 newlines'
dd if=/dev/zero of="$t/data" bs=8193 count=1 2>/dev/null
./copy <"$t/data" >"$t/out"
cmp "$t/data" "$t/out"
./offset
./identity offset.c | grep 'regular file'
./entries "$t" | grep '^2 entries$'
./private "$t/new" | grep 'mode 600'
reject ./private "$t/new"
test "$(./buffer)" = waiting
test -z "$(./buffer skip)"
./limits
test "$(./child)" = 'parent 7, child 12'
./launch /usr/bin/env | grep '^LESSON=exec$'
reject ./launch /this/path/does/not/exist
./session </dev/null
./tty </dev/null
test "$(./relay)" = 'hello from the child'
./signal
./ready >"$t/r"
grep '^end$' "$t/r"
./local
./mapping
./threads
./lock
./clock
printf '\003A\000B' | ./frame >"$t/r"
grep '^3: 41 00 42$' "$t/r"
printf '\002Z' >"$t/short"
reject ./frame <"$t/short"
./supervise /bin/sh -c 'exit 0'
reject ./supervise /bin/sh -c 'exit 1'
if [ "$(uname -s)" = NetBSD ]; then
    make events
    ./events
    ktrace -i -f "$t/trace" ./relay
    kdump -f "$t/trace" >"$t/log"
    test -s "$t/log"
fi
if [ "${SKIP_LOOP:-0}" != 1 ]; then ./loop; fi
test "$(./position)" = 'peek ef, next b'
test "$(./flags)" = 'alias cloexec=0 nonblock=1'
./empty
test "$(./broken)" = 'no readers'
test "$(./fifo)" = 'after unlink F'
test "$(./half)" = 'reply !'
if [ "${SKIP_LOOP:-0}" != 1 ]; then ./tcp; fi
dd if=/dev/zero of="$t/large" bs=65536 count=32 2>/dev/null
test "$(./pipeline <"$t/large")" = '2097152 bytes, 0 newlines'
test "$(printf 'a\nb\n' | ./pipeline)" = '4 bytes, 2 newlines'
test "$(./pipeline </dev/null)" = '0 bytes, 0 newlines'
mkdir "$t/absent"
cp pipeline count "$t/absent/"
(cd "$t/absent" && reject ./pipeline </dev/null > /dev/null)
echo "Advanced checks passed."
cd "$t"
printf 'X\nY' | "$root/journal"
printf 'bytes=3\nlines=1\n' >want
cmp report.txt want
rm report.txt
mkdir report.txt
reject "$root/journal" </dev/null
test -d report.txt
echo "All selected tests passed."
```

## child.c

```c
#define _POSIX_C_SOURCE 200809L
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>
#include <errno.h>
int main(void)
{
    int value = 7, status;
    pid_t p = fork();
    if (p == -1) { perror("fork"); return 1; }
    if (p == 0) { value += 5; _exit(value); }
    while (waitpid(p, &status, 0) < 0) {
        if (errno != EINTR) { perror("wait"); return 1; }
    }
    if (!WIFEXITED(status)) return 1;
    printf("parent %d, child %d\n", value, WEXITSTATUS(status));
    return 0;
}
```

## clock.c

```c
#define _POSIX_C_SOURCE 200809L
#include <time.h>
#include <errno.h>
#include <stdio.h>
int main(void)
{
    struct timespec begin, end, delay = {0, 20000000L};
    if (clock_gettime(CLOCK_MONOTONIC, &begin)) return 1;
    while (nanosleep(&delay, &delay) < 0)
        if (errno != EINTR) return 1;
    if (clock_gettime(CLOCK_MONOTONIC, &end)) return 1;
    double ms = 1000.0 * (end.tv_sec - begin.tv_sec)
              + (end.tv_nsec - begin.tv_nsec) / 1e6;
    printf("%.3f ms elapsed\n", ms);
    return 0;
}
```

## copy.c

```c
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
```

## count.c

```c
#include <stdio.h>
#include <stdint.h>
#include <inttypes.h>

int main(void)
{
    uintmax_t bytes = 0, lines = 0;
    int c;
    while ((c = getchar()) != EOF) {
        if (bytes == UINTMAX_MAX) return 2;
        ++bytes;
        if (c == '\n') ++lines;
    }
    if (ferror(stdin)) { perror("stdin"); return 1; }
    printf("%" PRIuMAX " bytes, %" PRIuMAX " newlines\n",
           bytes, lines);
    return fflush(stdout) == EOF;
}
```

## empty.c

```c
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
int main(void)
{
    int p[2];
    char byte;
    if (pipe(p)) return 1;
    int s = fcntl(p[0], F_GETFL);
    if (s < 0 || fcntl(p[0], F_SETFL, s | O_NONBLOCK) < 0)
        return 1;
    if (read(p[0], &byte, 1) != -1 || errno != EAGAIN)
        return 1;
    puts("temporarily empty");
    if (write(p[1], "x", 1) != 1 || close(p[1])) return 1;
    if (read(p[0], &byte, 1) != 1) return 1;
    printf("last byte %c\n", byte);
    if (read(p[0], &byte, 1) != 0) return 1;
    puts("end of input");
    return close(p[0]) != 0;
}
```

## entries.c

```c
#define _POSIX_C_SOURCE 200809L
#include <dirent.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    DIR *d = opendir(argv[1]);
    if (!d) { perror("opendir"); return 1; }
    size_t count = 0;
    for (;;) {
        errno = 0;
        struct dirent *e = readdir(d);
        if (!e) break;
        if (strcmp(e->d_name, ".") && strcmp(e->d_name, ".."))
            ++count;
    }
    if (errno) { perror("readdir"); closedir(d); return 1; }
    if (closedir(d)) { perror("closedir"); return 1; }
    printf("%zu entries\n", count);
    return 0;
}
```

## events.c

```c
#include <sys/types.h>
#include <sys/event.h>
#include <sys/time.h>
#include <unistd.h>
#include <stdio.h>
int main(void)
{
    int fd[2], q = kqueue();
    if (q < 0 || pipe(fd)) { perror("setup"); return 1; }
    struct kevent add, ev;
    EV_SET(&add, fd[0], EVFILT_READ, EV_ADD | EV_ONESHOT,
           0, 0, NULL);
    if (kevent(q, &add, 1, NULL, 0, NULL) < 0) {
        perror("register"); return 1;
    }
    if (write(fd[1], "Q", 1) != 1) return 1;
    struct timespec timeout = {1, 0};
    if (kevent(q, NULL, 0, &ev, 1, &timeout) != 1 ||
        (ev.flags & EV_ERROR) || ev.filter != EVFILT_READ)
        return 1;
    char c;
    if (read(fd[0], &c, 1) != 1) return 1;
    printf("event delivered %c\n", c);
    close(fd[0]); close(fd[1]); close(q);
    return 0;
}
```

## fifo.c

```c
#define _POSIX_C_SOURCE 200809L
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
int main(void)
{
    char dir[] = "/tmp/channel.XXXXXX";
    if (!mkdtemp(dir)) return 1;
    char name[64];
    snprintf(name, sizeof name, "%s/data", dir);
    if (mkfifo(name, 0600)) { rmdir(dir); return 1; }
    int r = open(name, O_RDONLY | O_NONBLOCK);
    int w = open(name, O_WRONLY | O_NONBLOCK);
    int bad = unlink(name) || r < 0 || w < 0;
    char c;
    if (!bad && write(w, "F", 1) == 1 && read(r, &c, 1) == 1)
        printf("after unlink %c\n", c);
    else bad = 1;
    if (r >= 0) close(r);
    if (w >= 0) close(w);
    return rmdir(dir) != 0 || bad;
}
```

## flags.c

```c
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <fcntl.h>
#include <unistd.h>
int main(void)
{
    int p[2];
    if (pipe(p)) return 1;
    int other = dup(p[0]);
    if (other < 0) return 1;
    int d = fcntl(p[0], F_GETFD);
    int s = fcntl(p[0], F_GETFL);
    if (d < 0 || s < 0) return 1;
    if (fcntl(p[0], F_SETFD, d | FD_CLOEXEC) < 0 ||
        fcntl(p[0], F_SETFL, s | O_NONBLOCK) < 0) return 1;
    int a = fcntl(other, F_GETFD);
    int b = fcntl(other, F_GETFL);
    if (a < 0 || b < 0) return 1;
    printf("alias cloexec=%d nonblock=%d\n",
           !!(a & FD_CLOEXEC), !!(b & O_NONBLOCK));
    close(other); close(p[0]); close(p[1]);
    return 0;
}
```

## frame.c

```c
#include <stdio.h>
#include <stdlib.h>

int main(void)
{
    int n;
    unsigned char buf[255];
    while ((n = getchar()) != EOF) {
        if (fread(buf, 1, (size_t)n, stdin) != (size_t)n) {
            fputs("incomplete record\n", stderr); return 1;
        }
        printf("%d:", n);
        for (int i = 0; i < n; ++i)
            printf(" %02x", (unsigned)buf[i]);
        putchar('\n');
    }
    return ferror(stdin) || ferror(stdout) || fflush(stdout);
}
```

## half.c

```c
#define _POSIX_C_SOURCE 200809L
#include <sys/socket.h>
#include <unistd.h>
#include <stdio.h>
int main(void)
{
    int s[2];
    char c;
    if (socketpair(AF_UNIX, SOCK_STREAM, 0, s)) return 1;
    alarm(4);
    if (write(s[0], "?", 1) != 1 ||
        shutdown(s[0], SHUT_WR)) return 1;
    if (read(s[1], &c, 1) != 1 || c != '?') return 1;
    if (read(s[1], &c, 1) != 0) return 1;
    if (write(s[1], "!", 1) != 1) return 1;
    if (read(s[0], &c, 1) != 1) return 1;
    alarm(0);
    printf("reply %c\n", c);
    close(s[0]); close(s[1]);
    return 0;
}
```

## hello.c

```c
#include <stdio.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    printf("process %ld received %d words\n",
           (long)getpid(), argc - 1);
    for (int i = 1; i < argc; ++i)
        printf("[%d] <%s>\n", i, argv[i]);
    return fflush(stdout) == EOF;
}
```

## identity.c

```c
#define _POSIX_C_SOURCE 200809L
#include <sys/stat.h>
#include <stdio.h>
#include <stdint.h>

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    struct stat s;
    if (lstat(argv[1], &s) < 0) {
        perror(argv[1]); return 1;
    }
    printf("device %ju inode %ju links %ju\n",
           (uintmax_t)s.st_dev, (uintmax_t)s.st_ino,
           (uintmax_t)s.st_nlink);
    printf("mode %03o, %s\n", (unsigned)s.st_mode & 0777,
           S_ISLNK(s.st_mode) ? "symbolic link" :
           S_ISREG(s.st_mode) ? "regular file" : "other");
    return 0;
}
```

## journal.c

```c
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <stdint.h>

static int collect(FILE *out)
{
    uintmax_t bytes = 0, lines = 0;
    int c;
    while ((c = getchar()) != EOF) {
        if (bytes == UINTMAX_MAX) return 1;
        ++bytes;
        if (c == '\n') ++lines;
    }
    if (ferror(stdin)) return 1;
    return fprintf(out, "bytes=%ju\nlines=%ju\n",
                   bytes, lines) < 0;
}

int main(void)
{
    char path[] = ".report.XXXXXX";
    int fd = mkstemp(path);
    if (fd == -1) { perror("mkstemp"); return 1; }
    FILE *fp = fdopen(fd, "w");
    if (!fp) { close(fd); unlink(path); return 1; }
    int bad = collect(fp) || fflush(fp) || fsync(fd);
    if (fclose(fp)) bad = 1;
    if (!bad && rename(path, "report.txt") == 0) return 0;
    if (!bad) perror("rename");
    else fputs("input or output failed\n", stderr);
    unlink(path);
    return 1;
}
```

## launch.c

```c
#define _POSIX_C_SOURCE 200809L
#include <unistd.h>
#include <stdio.h>
#include <errno.h>

int main(int argc, char **argv)
{
    if (argc < 2 || argv[1][0] != '/') {
        fprintf(stderr, "usage: launch /path [args...]\n");
        return 2;
    }
    char *env[] = { "LESSON=exec", "PATH=/bin:/usr/bin", NULL };
    execve(argv[1], argv + 1, env);
    int e = errno;
    perror("execve");
    return e == ENOENT ? 127 : 126;
}
```

## limits.c

```c
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <stdio.h>
#include <unistd.h>
#include <sys/resource.h>

int main(void)
{
    struct rlimit lim;
    if (getrlimit(RLIMIT_NOFILE, &lim)) {
        perror("getrlimit"); return 1;
    }
    if (lim.rlim_cur == RLIM_INFINITY) puts("no soft limit");
    else printf("open file limit %llu\n",
                (unsigned long long)lim.rlim_cur);
    errno = 0;
    long n = pathconf(".", _PC_NAME_MAX);
    if (n < 0 && errno) { perror("pathconf"); return 1; }
    if (n < 0) puts("no fixed name bound reported");
    else printf("name limit %ld\n", n);
    return 0;
}
```

## local.c

```c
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
```

## lock.c

```c
#define _POSIX_C_SOURCE 200809L
#include <fcntl.h>
#include <unistd.h>
#include <sys/wait.h>
#include <stdio.h>
#include <errno.h>
int main(void)
{
    FILE *fp = tmpfile();
    if (!fp) return 1;
    int fd = fileno(fp);
    struct flock l = {0};
    l.l_type = F_WRLCK;
    l.l_whence = SEEK_SET;
    if (fcntl(fd, F_SETLK, &l) < 0) return 1;
    pid_t pid = fork();
    if (pid < 0) return 1;
    if (pid == 0) {
        if (fcntl(fd, F_SETLK, &l) == 0) _exit(1);
        _exit((errno == EAGAIN || errno == EACCES) ? 0 : 2);
    }
    int s;
    if (waitpid(pid, &s, 0) != pid ||
        !WIFEXITED(s) || WEXITSTATUS(s)) return 1;
    puts("second owner excluded");
    return fclose(fp) != 0;
}
```

## loop.c

```c
#define _POSIX_C_SOURCE 200809L
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>
#include <stdio.h>

int main(void)
{
    int a = socket(AF_INET, SOCK_DGRAM, 0);
    int b = socket(AF_INET, SOCK_DGRAM, 0);
    if (a < 0 || b < 0) return 1;
    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    struct sockaddr *sa = (struct sockaddr *)&addr;
    socklen_t len = sizeof addr;
    if (bind(a, sa, len) || getsockname(a, sa, &len)) {
        perror("bind/name"); return 1;
    }
    printf("127.0.0.1 port %u\n", (unsigned)ntohs(addr.sin_port));
    if (sendto(b, "U", 1, 0, sa, len) != 1) return 1;
    alarm(3);
    char c;
    if (recv(a, &c, 1, 0) != 1 || c != 'U') return 1;
    alarm(0);
    close(a); close(b);
    puts("local delivery");
    return 0;
}
```

## mapping.c

```c
#define _POSIX_C_SOURCE 200809L
#include <sys/mman.h>
#include <unistd.h>
#include <stdio.h>
int main(void) {
    FILE *f = tmpfile();
    if (!f || fputs("abc", f) == EOF || fflush(f)) {
        perror("tmpfile/write"); return 1; }
    char *p = mmap(NULL, 3, PROT_READ | PROT_WRITE, MAP_SHARED,
                   fileno(f), 0);
    if (p == MAP_FAILED) { perror("mmap"); return 1; }
    p[0] = 'X';
    if (msync(p, 3, MS_SYNC) || munmap(p, 3)) {
        perror("sync/unmap"); return 1; }
    rewind(f);
    int first = fgetc(f);
    fclose(f);
    printf("first byte %c\n", first);
    return first != 'X';
}
```

## number.c

```c
#include <errno.h>
#include <stdlib.h>
#include <stdio.h>

int main(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "usage: number 1..4096\n");
        return 2;
    }
    char *end;
    errno = 0;
    long n = strtol(argv[1], &end, 10);
    if (errno == ERANGE || end == argv[1] || *end != '\0'
        || n < 1 || n > 4096) {
        fprintf(stderr, "invalid length\n");
        return 2;
    }
    printf("accepted %ld\n", n);
    return 0;
}
```

## offset.c

```c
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
    printf("duplicate %lld, independent %lld\n",
           (long long)shared, (long long)own);
    close(c); close(b); close(a);
    return shared != 7 || own != 0;
}
```

## pipeline.c

```c
#define _POSIX_C_SOURCE 200809L
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>
#include <errno.h>

static int failed(pid_t pid)
{
    int s;
    while (waitpid(pid, &s, 0) < 0)
        if (errno != EINTR) return 1;
    return !WIFEXITED(s) || WEXITSTATUS(s) != 0;
}

int main(void)
{
    int p[2];
    if (pipe(p)) return 1;
    pid_t a = fork();
    if (a < 0) return 1;
    if (!a) {
        if (dup2(p[1], 1) < 0) _exit(126);
        close(p[0]); close(p[1]);
        execl("./copy", "copy", (char *)NULL);
        _exit(127);
    }
    pid_t b = fork();
    if (!b) {
        if (dup2(p[0], 0) < 0) _exit(126);
        close(p[0]); close(p[1]);
        execl("./count", "count", (char *)NULL);
        _exit(127);
    }
    close(p[0]); close(p[1]);
    int bad = failed(a);
    if (b < 0) return 1;
    int other = failed(b);
    return bad || other;
}
```

## position.c

```c
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <unistd.h>
int main(void)
{
    FILE *tmp = tmpfile();
    if (!tmp) return 1;
    int fd = fileno(tmp);
    if (write(fd, "abcdef", 6) != 6) return 1;
    if (lseek(fd, 1, SEEK_SET) != 1) return 1;
    char peek[2], next;
    if (pread(fd, peek, 2, 4) != 2) return 1;
    if (read(fd, &next, 1) != 1) return 1;
    printf("peek %c%c, next %c\n", peek[0], peek[1], next);
    return fclose(tmp) != 0;
}
```

## private.c

```c
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    mode_t mask = umask(0077);
    int fd = open(argv[1], O_CREAT | O_EXCL | O_WRONLY, 0666);
    if (fd < 0) { perror("create"); return 1; }
    umask(mask);
    struct stat st;
    if (fstat(fd, &st)) { perror("fstat"); return 1; }
    printf("effective uid %ju, mode %03o\n",
           (uintmax_t)geteuid(), (unsigned)st.st_mode & 0777);
    if (close(fd)) { perror("close"); return 1; }
    return 0;
}
```

## ready.c

```c
#define _POSIX_C_SOURCE 200809L
#include <poll.h>
#include <unistd.h>
#include <stdio.h>
int main(void)
{
    int p[2];
    if (pipe(p)) return 1;
    struct pollfd f = {p[0], POLLIN, 0};
    if (poll(&f, 1, 0) != 0) return 1;
    puts("empty with writer");
    if (write(p[1], "k", 1) != 1) return 1;
    close(p[1]);
    for (;;) {
        if (poll(&f, 1, 1000) != 1) return 1;
        if (!(f.revents & (POLLIN | POLLHUP))) return 1;
        char c;
        ssize_t n = read(p[0], &c, 1);
        if (n < 0) return 1;
        if (n == 0) break;
        printf("read %c\n", c);
    }
    puts("end");
    return close(p[0]) != 0;
}
```

## relay.c

```c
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
```

## session.c

```c
#define _POSIX_C_SOURCE 200809L
#include <unistd.h>
#include <stdio.h>
int main(void)
{
    printf("pid %ld, parent %ld\n", (long)getpid(), (long)getppid());
    printf("session %ld, group %ld\n", (long)getsid(0),
           (long)getpgrp());
    if (isatty(STDIN_FILENO)) {
        pid_t fg = tcgetpgrp(STDIN_FILENO);
        if (fg < 0) { perror("tcgetpgrp"); return 1; }
        printf("foreground group %ld\n", (long)fg);
    } else puts("stdin is not a terminal");
    return 0;
}
```

## signal.c

```c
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
```

## supervise.c

```c
#define _POSIX_C_SOURCE 200809L
#include <sys/wait.h>
#include <unistd.h>
#include <errno.h>
#include <stdio.h>
#include <signal.h>

int main(int argc, char **argv)
{
    if (argc < 2 || argv[1][0] != '/') return 2;
    for (int attempt = 1; attempt <= 3; ++attempt) {
        pid_t p = fork();
        if (p < 0) { perror("fork"); return 1; }
        if (p == 0) {
            execv(argv[1], argv + 1);
            _exit(127);
        }
        int s;
        while (waitpid(p, &s, 0) < 0)
            if (errno != EINTR) return 1;
        if (WIFEXITED(s) && WEXITSTATUS(s) == 0) return 0;
        fprintf(stderr, "attempt %d failed\n", attempt);
        if (!WIFEXITED(s) || WEXITSTATUS(s) != 75) return 1;
        if (attempt < 3) sleep(1);
    }
    return 75;
}
```

## tcp.c

```c
#define _POSIX_C_SOURCE 200809L
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>
#include <stdio.h>
int main(void)
{
    int listener = socket(AF_INET, SOCK_STREAM, 0);
    int client = socket(AF_INET, SOCK_STREAM, 0);
    if (listener < 0 || client < 0) return 1;
    struct sockaddr_in a = {0};
    a.sin_family = AF_INET;
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    struct sockaddr *sa = (struct sockaddr *)&a;
    socklen_t len = sizeof a;
    alarm(5);
    if (bind(listener, sa, len) || listen(listener, 1) ||
        getsockname(listener, sa, &len) ||
        connect(client, sa, len)) { perror("setup"); return 1; }
    int peer = accept(listener, NULL, NULL);
    if (peer < 0) return 1;
    close(listener);
    char c;
    if (write(client, "T", 1) != 1 ||
        read(peer, &c, 1) != 1 || c != 'T') return 1;
    alarm(0);
    printf("received %c after listener closed\n", c);
    close(client); close(peer);
    return 0;
}
```

## threads.c

```c
#define _POSIX_C_SOURCE 200809L
#include <pthread.h>
#include <stdlib.h>
#include <stdio.h>

static pthread_mutex_t guard = PTHREAD_MUTEX_INITIALIZER;
static unsigned total;
static void *add(void *unused)
{
    (void)unused;
    for (int i = 0; i < 10000; ++i) {
        if (pthread_mutex_lock(&guard)) abort();
        ++total;
        if (pthread_mutex_unlock(&guard)) abort();
    }
    return NULL;
}
int main(void)
{
    pthread_t worker;
    if (pthread_create(&worker, NULL, add, NULL)) return 1;
    add(NULL);
    if (pthread_join(worker, NULL)) return 1;
    printf("total %u\n", total);
    return total != 20000;
}
```

## tty.c

```c
#define _POSIX_C_SOURCE 200809L
#include <termios.h>
#include <unistd.h>
#include <stdio.h>

int main(void)
{
    struct termios t;
    if (!isatty(0)) { puts("no terminal on fd 0"); return 0; }
    if (tcgetattr(0, &t)) { perror("tcgetattr"); return 1; }
    printf("canonical %s, echo %s, signals %s\n",
        t.c_lflag & ICANON ? "on" : "off",
        t.c_lflag & ECHO ? "on" : "off",
        t.c_lflag & ISIG ? "on" : "off");
    return 0;
}
```
