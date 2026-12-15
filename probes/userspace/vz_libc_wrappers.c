#include <stdarg.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <stdio.h>
#include <time.h>
#include <fcntl.h>
#include <unistd.h>
#include <signal.h>
#include <termios.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <glob.h>
#include <sys/select.h>

extern int *__error(void);
extern long write(int, const void *, size_t);
extern long read(int, void *, size_t);
extern int pipe(int[2]);
extern int unlink(const char *);
extern int rmdir(const char *);
extern void *malloc(size_t);
extern void free(void *);
extern int real_vsnprintf(char *, size_t, const char *, va_list) __asm__("_vsnprintf");

void arc4random_addrandom(unsigned char *d, int n) { (void)d; (void)n; }
int bootstrap_get_root(void *bp) { (void)bp; return 1100; }
int bootstrap_look_up_per_user(void *bp, const char *s, unsigned int uid, unsigned int *p) { (void)bp; (void)s; (void)uid; if (p) *p = 0; return 1100; }
unsigned int bootstrap_port = 0;
char *ctime_r(const time_t *t, char *b) { (void)t; if (b) { b[0]='?'; b[1]=0; } return b; }
int forkpty(int *amaster, char *name, void *termp, void *winp) {
    int master = open("/dev/ptmx", O_RDWR | O_NOCTTY);
    if (master < 0) return -1;
    if (ioctl(master, TIOCPTYGRANT) != 0 || ioctl(master, TIOCPTYUNLK) != 0) { close(master); return -1; }
    char path[128];
    if (ioctl(master, TIOCPTYGNAME, path) != 0) { close(master); return -1; }
    int slave = open(path, O_RDWR | O_NOCTTY);
    if (slave < 0) { close(master); return -1; }
    if (termp) tcsetattr(slave, TCSANOW, (struct termios *)termp);
    if (winp) ioctl(slave, TIOCSWINSZ, winp);
    if (name) strcpy(name, path);
    pid_t pid = fork();
    if (pid == 0) {
        close(master);
        setsid();
        ioctl(slave, TIOCSCTTY, 0);
        dup2(slave, 0); dup2(slave, 1); dup2(slave, 2);
        if (slave > 2) close(slave);
        return 0;
    }
    close(slave);
    if (pid < 0) { close(master); return -1; }
    if (amaster) *amaster = master; else close(master);
    return pid;
}
int freeaddrinfo(void *p) { (void)p; return 0; }
int freeifaddrs(void *p) { (void)p; return 0; }
const char *gai_strerror(int e) { (void)e; return "unavailable"; }
int getaddrinfo(const char *n, const char *s, const void *h, void **r) { (void)n; (void)s; (void)h; if (r) *r = 0; return -2; }
int getifaddrs(void **p) { if (p) *p = 0; return -1; }
void *getprotobynumber(int p) { (void)p; return 0; }
void *getservbyname(const char *n, const char *p) { (void)n; (void)p; return 0; }
int glob(const char *pat, int flags, int (*err)(const char *, int), glob_t *g) { (void)pat; (void)flags; (void)err; (void)g; return GLOB_NOMATCH; }
void globfree(glob_t *g) { (void)g; }
struct tm *gmtime_r(const time_t *t, struct tm *r) { (void)t; if (r) { memset(r, 0, sizeof(*r)); } return r; }
unsigned int if_nametoindex(const char *n) { (void)n; return 0; }
int mallctl(const char *n, void *o, size_t *ol, void *i, size_t il) { (void)n; (void)o; (void)ol; (void)i; (void)il; return -1; }
int pipe2(int f[2], int flags) { (void)flags; return pipe(f); }
int proc_pidinfo(int pid, int flavor, uint64_t arg, void *buf, int len) { (void)pid; (void)flavor; (void)arg; (void)buf; (void)len; return 0; }
int remove(const char *p) { if (unlink(p) == 0) return 0; return rmdir(p); }
int sendfile(int from, int to, off_t off, off_t *len, struct sf_hdtr *hdr, int flags) { (void)from; (void)to; (void)off; (void)len; (void)hdr; (void)flags; *__error() = 45; return -1; }
char *strcasestr(const char *h, const char *n) { if (!*n) return (char *)h; for (; *h; h++) { const char *a=h,*b=n; while (*a && *b) { char ca=*a, cb=*b; if (ca>='A'&&ca<='Z') ca+=32; if (cb>='A'&&cb<='Z') cb+=32; if (ca!=cb) break; a++; b++; } if (!*b) return (char *)h; } return 0; }
char *strndup(const char *s, size_t n) { size_t l=0; while (l<n && s[l]) l++; char *r=malloc(l+1); if (!r) return 0; memcpy(r,s,l); r[l]=0; return r; }
int task_set_special_port(unsigned int t, int which, unsigned int p) { (void)t; (void)which; (void)p; return 1000; }
void *tdelete(const void *k, void **r, int (*c)(const void *, const void *)) { (void)k; (void)r; (void)c; return 0; }
void *tfind(const void *k, void **r, int (*c)(const void *, const void *)) { (void)k; (void)r; (void)c; return 0; }
void *tsearch(const void *k, void **r, int (*c)(const void *, const void *)) { (void)k; (void)r; (void)c; return 0; }
void twalk(const void *r, void (*a)(const void *, int, int)) { (void)r; (void)a; }
int vasprintf(char **strp, const char *fmt, va_list ap) { char tmp[512]; int n=real_vsnprintf(tmp,sizeof(tmp),fmt,ap); if (n<0) return -1; char *b=malloc((size_t)n+1); if (!b) return -1; memcpy(b,tmp,(size_t)n+1); *strp=b; return n; }
int vsscanf(const char *s, const char *f, va_list ap) { (void)s; (void)f; (void)ap; return 0; }
size_t wcsrtombs(char *d, const void *s, size_t n, void *st) { (void)d; (void)s; (void)n; (void)st; return 0; }
size_t wcstombs(char *d, const wchar_t *s, size_t n) { (void)d; (void)s; (void)n; return 0; }
void vz_dyld_stub_binder(void) __asm__("dyld_stub_binder");
void vz_dyld_stub_binder(void) { }
void *fdopen_darwin_extsn(int fd, const char *m) __asm__("_fdopen$DARWIN_EXTSN");
void *fdopen_darwin_extsn(int fd, const char *m) { return (void *)fdopen(fd, m); }
int select_darwin_extsn(int n, void *r, void *w, void *e, void *t) __asm__("_select$DARWIN_EXTSN");
int select_darwin_extsn(int n, void *r, void *w, void *e, void *t) { return select(n, (fd_set *)r, (fd_set *)w, (fd_set *)e, (struct timeval *)t); }
