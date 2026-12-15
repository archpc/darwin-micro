#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>
#include <errno.h>

int main(void) {
    int master = open("/dev/ptmx", O_RDWR | O_NOCTTY);
    if (master < 0) { printf("PTY_FAIL open_ptmx errno=%d\n", errno); return 1; }
    if (ioctl(master, TIOCPTYGRANT) != 0) { printf("PTY_FAIL grantpt errno=%d\n", errno); return 1; }
    if (ioctl(master, TIOCPTYUNLK) != 0) { printf("PTY_FAIL unlockpt errno=%d\n", errno); return 1; }
    char name[128];
    if (ioctl(master, TIOCPTYGNAME, name) != 0) { printf("PTY_FAIL ptsname errno=%d\n", errno); return 1; }
    int slave = open(name, O_RDWR | O_NOCTTY);
    if (slave < 0) { printf("PTY_FAIL open_slave %s errno=%d\n", name, errno); return 1; }
    printf("PTY_DEVICE %s\n", name);
    pid_t pid = fork();
    if (pid < 0) { printf("PTY_FAIL fork errno=%d\n", errno); return 1; }
    if (pid == 0) {
        close(master);
        setsid();
        ioctl(slave, TIOCSCTTY, 0);
        dup2(slave, 0); dup2(slave, 1); dup2(slave, 2);
        close(slave);
        execl("/bin/sh", "sh", "-c", "echo PTY_CHILD_OK; exit 7", (char *)0);
        _exit(127);
    }
    close(slave);
    char buf[256];
    ssize_t n, total = 0;
    int status = 0;
    while ((n = read(master, buf + total, sizeof(buf) - 1 - total)) > 0) {
        total += n;
        if (total >= (ssize_t)sizeof(buf) - 1) break;
    }
    buf[total] = 0;
    waitpid(pid, &status, 0);
    printf("PTY_OUTPUT %s", buf);
    if (strstr(buf, "PTY_CHILD_OK") && WIFEXITED(status) && WEXITSTATUS(status) == 7) {
        printf("PTY PASS\n"); return 0;
    }
    printf("PTY_FAIL status=0x%x bytes=%zd\n", status, total); return 1;
}
