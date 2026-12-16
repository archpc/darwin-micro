/*
 * Phase 1.5 serial sustained-input gate guest fixture.
 *
 * Sets the console tty to raw mode, reads exactly EXPECTED bytes from stdin,
 * appends them to /tmp/gate-received.bin, and computes SHA-256 over both the
 * received stream and the re-read file using the pinned BearSSL SHA-2 core.
 * Host independently computes the expected SHA-256 and compares the receipt.
 */
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/types.h>
#include <termios.h>
#include <unistd.h>
#include "bearssl_hash.h"

#define RECV_PATH "/tmp/gate-received.bin"

static int write_all(int fd, const void *buf, size_t len)
{
    const unsigned char *p = (const unsigned char *)buf;
    size_t done = 0;
    while (done < len) {
        ssize_t n = write(fd, p + done, len - done);
        if (n < 0) {
            if (errno == EINTR) continue;
            return -1;
        }
        if (n == 0) {
            errno = EIO;
            return -1;
        }
        done += (size_t)n;
    }
    return 0;
}

static void hex32(const unsigned char d[32], char out[65])
{
    static const char hx[] = "0123456789abcdef";
    int i;
    for (i = 0; i < 32; i++) {
        out[i * 2] = hx[d[i] >> 4];
        out[i * 2 + 1] = hx[d[i] & 15];
    }
    out[64] = 0;
}

static int digest_fd(int fd, unsigned char out[32], off_t *size_out)
{
    br_sha256_context c;
    unsigned char buf[4096];
    off_t total = 0;
    br_sha256_init(&c);
    for (;;) {
        ssize_t n = read(fd, buf, sizeof buf);
        if (n < 0) {
            if (errno == EINTR) continue;
            return -1;
        }
        if (n == 0) break;
        br_sha256_update(&c, buf, (size_t)n);
        total += (off_t)n;
    }
    br_sha256_out(&c, out);
    if (size_out) *size_out = total;
    return 0;
}

int main(int argc, char **argv)
{
    unsigned long expected = 0, received = 0, write_errors = 0, read_errors = 0;
    struct termios orig, raw;
    int termios_ok = 1;
    int file_fd = -1;
    int reopen_fd = -1;
    unsigned char stream_digest[32], file_digest[32];
    char stream_hex[65], file_hex[65], line[512];
    extra: ;
    br_sha256_context hc;

    if (argc >= 2) {
        char *s = argv[1];
        while (*s >= '0' && *s <= '9') {
            expected = expected * 10 + (unsigned long)(*s - '0');
            s++;
        }
    }
    if (expected == 0) expected = 1;

    if (tcgetattr(0, &orig) != 0) {
        termios_ok = 0;
    } else {
        raw = orig;
        raw.c_iflag = 0;
        raw.c_oflag = 0;
        raw.c_lflag = 0;
        raw.c_cflag &= ~(CSIZE | PARENB);
        raw.c_cflag |= CS8;
        raw.c_cc[VMIN] = 1;
        raw.c_cc[VTIME] = 0;
        if (tcsetattr(0, TCSAFLUSH, &raw) != 0) termios_ok = 0;
    }
    if (write_all(1, "GATE_FIXTURE_READY\n", 19) != 0) return 1;
    if (!termios_ok) {
        write_all(1, "GATE_FIXTURE_ERROR termios_failed\n", 35);
        return 1;
    }

    file_fd = open(RECV_PATH, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (file_fd < 0) write_errors++;
    br_sha256_init(&hc);

    unsigned char buf[4096];
    while (received < expected) {
        size_t want = sizeof buf;
        unsigned long remain = expected - received;
        if (remain < (unsigned long)want) want = (size_t)remain;
        ssize_t n = read(0, buf, want);
        if (n < 0) {
            if (errno == EINTR) continue;
            read_errors++;
            break;
        }
        if (n == 0) {
            read_errors++;
            break;
        }
        br_sha256_update(&hc, buf, (size_t)n);
        if (file_fd >= 0 && write_all(file_fd, buf, (size_t)n) != 0) write_errors++;
        received += (unsigned long)n;
    }
    br_sha256_out(&hc, stream_digest);
    hex32(stream_digest, stream_hex);

    if (file_fd >= 0) {
        fsync(file_fd);
        close(file_fd);
        file_fd = -1;
    }
    reopen_fd = open(RECV_PATH, O_RDONLY);
    off_t file_size = -1;
    if (reopen_fd < 0 || digest_fd(reopen_fd, file_digest, &file_size) != 0) {
        write_errors++;
        memset(file_digest, 0, sizeof file_digest);
    }
    if (reopen_fd >= 0) close(reopen_fd);
    hex32(file_digest, file_hex);

    int n = snprintf(line, sizeof line,
        "GATE_FIXTURE_RESULT received=%lu expected=%lu stream_sha256=%s "
        "file_bytes=%lld file_sha256=%s write_errors=%lu read_errors=%lu termios_ok=%d\n",
        received, expected, stream_hex, (long long)file_size, file_hex,
        write_errors, read_errors, termios_ok);
    if (n > 0) write_all(1, line, (size_t)n);
    write_all(1, "GATE_FIXTURE_DONE\n", 18);
    tcsetattr(0, TCSANOW, &orig);
    return (received == expected && read_errors == 0) ? 0 : 1;
}
