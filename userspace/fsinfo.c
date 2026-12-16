/* Tiny statfs probe for measuring HFS+ root free blocks in disposable fixtures. */
#include <sys/param.h>
#include <sys/mount.h>
#include <stdio.h>

int
main(void)
{
    struct statfs s;

    if (statfs("/", &s) != 0) {
        perror("statfs /");
        return 1;
    }
    printf("blocks=%llu bsize=%u bfree=%llu bavail=%llu free_bytes=%llu\n",
           (unsigned long long)s.f_blocks, (unsigned)s.f_bsize,
           (unsigned long long)s.f_bfree, (unsigned long long)s.f_bavail,
           (unsigned long long)s.f_bfree * (unsigned long long)s.f_bsize);
    return 0;
}
