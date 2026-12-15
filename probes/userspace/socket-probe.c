#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <sys/un.h>
#include <stdint.h>
#ifndef AF_UNIX
#define AF_UNIX 1
#endif
static long raw(long n, long a, long b, long c, long d) {
    register long x16 __asm__("x16") = n;
    register long x0 __asm__("x0") = a;
    register long x1 __asm__("x1") = b;
    register long x2 __asm__("x2") = c;
    register long x3 __asm__("x3") = d;
    __asm__ volatile("svc #0x80" : "+r"(x0) : "r"(x16), "r"(x1), "r"(x2), "r"(x3) : "memory");
    return x0;
}

static int pathname_test(void) {
    const char *path = "/tmp/vz.sock";
    unlink(path);
    int lfd = (int)raw(97, 1, 1, 0, 0); // socket(AF_UNIX, SOCK_STREAM, 0)
    printf("PATH socket lfd=%d\n", lfd);
    if (lfd < 0) return 1;
    struct sockaddr_un addr;
    memset(&addr, 0, sizeof(addr));
    addr.sun_family = AF_UNIX;
    strcpy(addr.sun_path, path);
    addr.sun_len = (uint8_t)(sizeof(addr.sun_len) + sizeof(addr.sun_family) + strlen(path) + 1);
    long br = raw(104, lfd, (long)&addr, sizeof(addr), 0); // bind
    long lr = raw(106, lfd, 1, 0, 0); // listen
    printf("PATH bind=%ld listen=%ld\n", br, lr);
    if (br != 0 || lr != 0) return 1;
    int cfd = (int)raw(97, 1, 1, 0, 0);
    long cr = raw(98, cfd, (long)&addr, sizeof(addr), 0); // connect
    int afd = (int)raw(30, lfd, 0, 0, 0); // accept
    printf("PATH connect=%ld cfd=%d afd=%d\n", cr, cfd, afd);
    if (cr != 0 || afd < 0) return 1;
    char msg[] = "PATH_OK";
    char rb[16] = {0};
    ssize_t w = write(cfd, msg, sizeof(msg));
    ssize_t r = read(afd, rb, sizeof(rb));
    printf("PATH io w=%zd r=%zd data=%s\n", w, r, rb);
    close(cfd); close(afd); close(lfd); unlink(path);
    return (w == (ssize_t)sizeof(msg) && r == (ssize_t)sizeof(msg) && strcmp(rb, msg) == 0) ? 0 : 1;
}

int main(void) {
    int sv[2] = {-1, -1};
    long r = raw(135, 1, 1, 0, (long)sv);
    printf("SOCKETPAIR r=%ld fds=%d,%d errno=%d\n", r, sv[0], sv[1], errno);
    if (r != 0) return 1;
    char out[] = "SOCKET_DATA";
    char in[32] = {0};
    ssize_t w = write(sv[0], out, sizeof(out));
    ssize_t rd = read(sv[1], in, sizeof(in));
    printf("SOCKET io w=%zd r=%zd data=%s\n", w, rd, in);
    int pair_ok = (w == (ssize_t)sizeof(out) && rd == (ssize_t)sizeof(out) && strcmp(in, out) == 0);
    printf("SOCKETPAIR %s\n", pair_ok ? "PASS" : "FAIL");
    int path_ok = (pathname_test() == 0);
    printf("PATHNAME %s\n", path_ok ? "PASS" : "FAIL");
    return (pair_ok && path_ok) ? 0 : 1;
}
