extern int *__error(void);
static long sys6(long n, long a0, long a1, long a2, long a3, long a4, long a5) {
    register long x0 __asm__("x0") = a0;
    register long x1 __asm__("x1") = a1;
    register long x2 __asm__("x2") = a2;
    register long x3 __asm__("x3") = a3;
    register long x4 __asm__("x4") = a4;
    register long x5 __asm__("x5") = a5;
    register long x16 __asm__("x16") = n;
    unsigned long c;
    __asm__ volatile("svc #0x80\n cset %w[c], cs"
        : "+r"(x0), [c] "=&r"(c)
        : "r"(x16), "r"(x1), "r"(x2), "r"(x3), "r"(x4), "r"(x5)
        : "memory");
    if (c) { *__error() = (int)x0; return -1; }
    return x0;
}
int socket(int d, int t, int p) { return (int)sys6(97, d, t, p, 0, 0, 0); }
int bind(int s, const void *a, unsigned int l) { return (int)sys6(104, s, (long)a, l, 0, 0, 0); }
int connect(int s, const void *a, unsigned int l) { return (int)sys6(98, s, (long)a, l, 0, 0, 0); }
int listen(int s, int b) { return (int)sys6(106, s, b, 0, 0, 0, 0); }
int accept(int s, void *a, void *l) { return (int)sys6(30, s, (long)a, (long)l, 0, 0, 0); }
int getpeername(int s, void *a, void *l) { return (int)sys6(31, s, (long)a, (long)l, 0, 0, 0); }
int getsockname(int s, void *a, void *l) { return (int)sys6(32, s, (long)a, (long)l, 0, 0, 0); }
int getsockopt(int s, int lvl, int n, void *v, void *l) { return (int)sys6(118, s, lvl, n, (long)v, (long)l, 0); }
int setsockopt(int s, int lvl, int n, const void *v, unsigned int l) { return (int)sys6(105, s, lvl, n, (long)v, l, 0); }
int shutdown(int s, int h) { return (int)sys6(134, s, h, 0, 0, 0, 0); }
long sendmsg(int s, const void *m, int f) { return sys6(28, s, (long)m, f, 0, 0, 0); }
long recvmsg(int s, void *m, int f) { return sys6(27, s, (long)m, f, 0, 0, 0); }
long readv(int fd, const void *i, int c) { return sys6(120, fd, (long)i, c, 0, 0, 0); }
long writev(int fd, const void *i, int c) { return sys6(121, fd, (long)i, c, 0, 0, 0); }
int getpeereid(int s, unsigned int *uid, unsigned int *gid) { (void)s; if(uid)*uid=0; if(gid)*gid=0; return 0; }
