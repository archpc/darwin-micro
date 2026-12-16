/* Minimal byte-exact cmp: compares two files; reports first difference. */
#include <errno.h>
#include <stdio.h>
#include <string.h>

static int
compare(const char *n1, const char *n2, int silent, FILE *a, FILE *b)
{
    unsigned char ba[4096], bb[4096];
    long long off = 0;
    long line = 1;

    for (;;) {
        size_t na = fread(ba, 1, sizeof ba, a);
        size_t nb = fread(bb, 1, sizeof bb, b);
        size_t i, n = na < nb ? na : nb;

        for (i = 0; i < n; i++) {
            if (ba[i] != bb[i]) {
                if (!silent)
                    printf("%s %s differ: byte %lld, line %ld\n",
                           n1, n2, off + (long long)i + 1, line);
                return 1;
            }
            if (ba[i] == '\n')
                line++;
        }
        off += (long long)n;
        if (na != nb) {
            if (ferror(a) || ferror(b)) {
                fprintf(stderr, "cmp: read error: %s\n", strerror(errno));
                return 2;
            }
            if (!silent) {
                if (na < nb)
                    printf("%s %s differ: byte %lld, line %ld (EOF on %s)\n",
                           n1, n2, off + 1, line, n1);
                else
                    printf("%s %s differ: byte %lld, line %ld (EOF on %s)\n",
                           n1, n2, off + 1, line, n2);
            }
            return 1;
        }
        if (na == 0) {
            if (ferror(a) || ferror(b)) {
                fprintf(stderr, "cmp: read error: %s\n", strerror(errno));
                return 2;
            }
            return 0;
        }
    }
}

int
main(int argc, char **argv)
{
    int i = 1, silent = 0;
    FILE *a, *b;
    int rc;

    if (i < argc && (strcmp(argv[i], "-s") == 0 ||
                     strcmp(argv[i], "--silent") == 0 ||
                     strcmp(argv[i], "--quiet") == 0)) {
        silent = 1;
        i++;
    }
    if (argc - i != 2) {
        fprintf(stderr, "usage: cmp [-s] file1 file2\n");
        return 2;
    }
    a = fopen(argv[i], "rb");
    if (a == NULL) {
        fprintf(stderr, "cmp: %s: %s\n", argv[i], strerror(errno));
        return 2;
    }
    b = fopen(argv[i + 1], "rb");
    if (b == NULL) {
        fprintf(stderr, "cmp: %s: %s\n", argv[i + 1], strerror(errno));
        fclose(a);
        return 2;
    }
    rc = compare(argv[i], argv[i + 1], silent, a, b);
    fclose(a);
    fclose(b);
    return rc;
}
