#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <stdint.h>
#include <sys/un.h>
#ifndef AF_UNIX
#define AF_UNIX 1
#endif
extern int socketpair(int, int, int, int *);
extern int socket(int, int, int);
extern int bind(int, const void *, unsigned int);
extern int listen(int, int);
extern int accept(int, void *, void *);
extern int connect(int, const void *, unsigned int);
int main(void) {
    int sv[2] = {-1, -1};
    int r = socketpair(AF_UNIX, 1, 0, sv);
    printf("LIBC socketpair r=%d fds=%d,%d\n", r, sv[0], sv[1]);
    if (r) return 1;
    char m[] = "LIBC_DATA", b[16] = {0};
    write(sv[0], m, sizeof(m)); read(sv[1], b, sizeof(b));
    printf("LIBC roundtrip=%s\n", b);
    const char *path = "/tmp/vz-libc.sock"; unlink(path);
    int lfd = socket(AF_UNIX, 1, 0);
    struct sockaddr_un a; memset(&a, 0, sizeof(a)); a.sun_family = AF_UNIX; strcpy(a.sun_path, path);
    a.sun_len = (uint8_t)(sizeof(a.sun_len) + sizeof(a.sun_family) + strlen(path) + 1);
    int br = bind(lfd, (void *)&a, sizeof(a));
    int lr = listen(lfd, 1);
    int cfd = socket(AF_UNIX, 1, 0);
    int cr = connect(cfd, (void *)&a, sizeof(a));
    int afd = accept(lfd, 0, 0);
    printf("LIBC bind=%d listen=%d connect=%d cfd=%d afd=%d errno=%d\n", br, lr, cr, cfd, afd, errno);
    if (br || lr || cr || afd < 0) return 1;
    char pm[] = "LIBC_PATH", pb[16] = {0};
    write(cfd, pm, sizeof(pm)); read(afd, pb, sizeof(pb));
    printf("LIBC PATH=%s PASS\n", pb);
    close(cfd); close(afd); close(lfd); unlink(path);
    return strcmp(pb, pm) ? 1 : 0;
}
