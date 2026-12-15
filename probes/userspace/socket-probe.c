#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
static long raw(long n, long a, long b, long c, long d) {
    register long x16 __asm__("x16") = n;
    register long x0 __asm__("x0") = a;
    register long x1 __asm__("x1") = b;
    register long x2 __asm__("x2") = c;
    register long x3 __asm__("x3") = d;
    __asm__ volatile("svc #0x80" : "+r"(x0) : "r"(x16), "r"(x1), "r"(x2), "r"(x3) : "memory");
    return x0;
}
int main(void) {
    int sv[2] = {-1, -1};
    long r = raw(135, 1, 1, 0, (long)sv); // socketpair(AF_UNIX, SOCK_STREAM)
    printf("SOCKETPAIR r=%ld fds=%d,%d errno=%d\n", r, sv[0], sv[1], errno);
    if (r != 0) return 1;
    char out[] = "SOCKET_DATA";
    char in[32] = {0};
    ssize_t w = write(sv[0], out, sizeof(out));
    ssize_t rd = read(sv[1], in, sizeof(in));
    printf("SOCKET io w=%zd r=%zd data=%s\n", w, rd, in);
    if (w == (ssize_t)sizeof(out) && rd == (ssize_t)sizeof(out) && strcmp(in, out) == 0) {
        printf("SOCKET PASS\n"); return 0;
    }
    printf("SOCKET FAIL\n"); return 1;
}
