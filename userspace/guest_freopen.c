/* Compatibility shim for shell_cmds/hexdump's single freopen(*argv,"r",stdin). */
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

FILE *
guest_freopen(const char *path, const char *mode, FILE *stream)
{
    int fd;

    (void)mode;
    if (stream != stdin)
        return NULL;
    fd = open(path, O_RDONLY);
    if (fd < 0)
        return NULL;
    if (fd != 0) {
        if (dup2(fd, 0) < 0) {
            close(fd);
            return NULL;
        }
        close(fd);
    }
    clearerr(stdin);
    return stdin;
}
