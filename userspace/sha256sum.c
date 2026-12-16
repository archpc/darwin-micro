/* Minimal SHA-256 file/stdin digest using the pinned BearSSL SHA-2 core. */
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include "bearssl_hash.h"

static int
digest(FILE *f, unsigned char out[32])
{
    br_sha256_context c;
    unsigned char buf[8192];
    size_t n;

    br_sha256_init(&c);
    while ((n = fread(buf, 1, sizeof buf, f)) > 0)
        br_sha256_update(&c, buf, n);
    if (ferror(f))
        return 1;
    br_sha256_out(&c, out);
    return 0;
}

static void
print_hex(const char *name, const unsigned char out[32])
{
    static const char hx[] = "0123456789abcdef";
    int i;

    for (i = 0; i < 32; i++) {
        putchar(hx[out[i] >> 4]);
        putchar(hx[out[i] & 15]);
    }
    printf("  %s\n", name);
}

int
main(int argc, char **argv)
{
    unsigned char out[32];
    int i, rc = 0;

    if (argc == 1) {
        if (digest(stdin, out)) {
            fprintf(stderr, "sha256sum: stdin: %s\n", strerror(errno));
            return 1;
        }
        print_hex("-", out);
        return 0;
    }
    for (i = 1; i < argc; i++) {
        FILE *f = fopen(argv[i], "rb");
        if (f == NULL) {
            fprintf(stderr, "sha256sum: %s: %s\n", argv[i], strerror(errno));
            rc = 1;
            continue;
        }
        if (digest(f, out)) {
            fprintf(stderr, "sha256sum: %s: %s\n", argv[i], strerror(errno));
            rc = 1;
        } else {
            print_hex(argv[i], out);
        }
        fclose(f);
    }
    return rc;
}
