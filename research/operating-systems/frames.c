/* One-byte lengths over a local stream. A read need not fill the buffer. */
#include <sys/types.h>
#include <sys/socket.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

enum result { complete, end, truncated, oversized, failed };

static enum result
receive(int fd, unsigned char *buf, size_t capacity, size_t *length)
{
    unsigned char n;
    ssize_t got;
    do {
        got = read(fd, &n, 1);
    } while (got < 0 && errno == EINTR);
    if (got <= 0)
        return got == 0 ? end : failed;
    if (n > capacity)
        return oversized;
    for (size_t pos = 0; pos < n; ) {
        /* Limit reads to two bytes so the first message always spans reads. */
        size_t want = n - pos;
        got = read(fd, buf + pos, want > 2 ? 2 : want);
        if (got < 0 && errno == EINTR)
            continue;
        if (got <= 0)
            return got == 0 ? truncated : failed;
        pos += (size_t)got;
    }
    *length = n;
    return complete;
}

static int
stream(const unsigned char *data, size_t n)
{
    int fd[2];
    if (socketpair(AF_UNIX, SOCK_STREAM, 0, fd) < 0)
        return -1;
    for (size_t i = 0; i < n; i++) {
        ssize_t sent;
        do {
            sent = write(fd[0], data + i, 1);
        } while (sent < 0 && errno == EINTR);
        if (sent != 1) {
            close(fd[0]);
            close(fd[1]);
            return -1;
        }
    }
    close(fd[0]);
    return fd[1];
}

int
main(void)
{
    const unsigned char data[] = { 4, 'N', 0, 255, 'B', 0, 3, 'x' };
    const unsigned char large[] = { 5 };
    unsigned char buf[4];
    size_t n = 0;
    int fd = stream(data, sizeof data);
    if (fd < 0 || receive(fd, buf, sizeof buf, &n) != complete || n != 4 ||
        memcmp(buf, data + 1, n) != 0 ||
        receive(fd, buf, sizeof buf, &n) != complete || n != 0 ||
        receive(fd, buf, sizeof buf, &n) != truncated ||
        receive(fd, buf, sizeof buf, &n) != end)
        return 1;
    close(fd);
    fd = stream(large, sizeof large);
    if (fd < 0 || receive(fd, buf, sizeof buf, &n) != oversized)
        return 1;
    close(fd);
    puts("binary empty truncated end oversized");
    return 0;
}
