/* Minimal portable base64 encoder/decoder (stdin or named files). */
#include <errno.h>
#include <stdio.h>
#include <string.h>

static int
b64val(int c)
{
    if (c >= 'A' && c <= 'Z') return c - 'A';
    if (c >= 'a' && c <= 'z') return c - 'a' + 26;
    if (c >= '0' && c <= '9') return c - '0' + 52;
    if (c == '+') return 62;
    if (c == '/') return 63;
    return -1;
}

static int
encode(FILE *f)
{
    static const char tbl[] =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    int c, col = 0;
    unsigned int val = 0;
    int bits = 0;

    while ((c = fgetc(f)) != EOF) {
        val = (val << 8) | (unsigned int)(unsigned char)c;
        bits += 8;
        while (bits >= 6) {
            bits -= 6;
            putchar(tbl[(val >> bits) & 0x3f]);
            if (++col == 76) {
                putchar('\n');
                col = 0;
            }
        }
    }
    if (ferror(f))
        return 1;
    if (bits > 0) {
        int pad = (bits == 2) ? 2 : 1;
        putchar(tbl[(val << (6 - bits)) & 0x3f]);
        if (++col == 76) {
            putchar('\n');
            col = 0;
        }
        while (pad--) {
            putchar('=');
            if (++col == 76) {
                putchar('\n');
                col = 0;
            }
        }
    }
    if (col > 0)
        putchar('\n');
    return 0;
}

static int
decode(FILE *f)
{
    int c, v, pad = 0, ndec = 0;
    unsigned int val = 0;
    int bits = 0;

    while ((c = fgetc(f)) != EOF) {
        if (c == '\r' || c == '\n' || c == ' ' || c == '\t')
            continue;
        if (c == '=') {
            pad++;
            continue;
        }
        if (pad) {
            fprintf(stderr, "base64: data after padding\n");
            return 1;
        }
        v = b64val(c);
        if (v < 0) {
            fprintf(stderr, "base64: invalid character 0x%02x\n", c);
            return 1;
        }
        val = (val << 6) | (unsigned int)v;
        bits += 6;
        if (bits >= 8) {
            bits -= 8;
            putchar((val >> bits) & 0xff);
            ndec++;
        }
    }
    if (ferror(f))
        return 1;
    if (bits >= 6 || (bits > 0 && (val & ((1u << bits) - 1)))) {
        fprintf(stderr, "base64: truncated or invalid input\n");
        return 1;
    }
    if (pad > 2) {
        fprintf(stderr, "base64: invalid padding\n");
        return 1;
    }
    return 0;
}

int
main(int argc, char **argv)
{
    int decode_mode = 0, i = 1, rc = 0;

    while (i < argc && (strcmp(argv[i], "-d") == 0 ||
                        strcmp(argv[i], "--decode") == 0)) {
        decode_mode = 1;
        i++;
    }
    if (i >= argc) {
        rc = decode_mode ? decode(stdin) : encode(stdin);
        return rc ? 1 : 0;
    }
    for (; i < argc; i++) {
        FILE *f = fopen(argv[i], "rb");
        if (f == NULL) {
            fprintf(stderr, "base64: %s: %s\n", argv[i], strerror(errno));
            rc = 1;
            continue;
        }
        if (decode_mode ? decode(f) : encode(f))
            rc = 1;
        fclose(f);
    }
    return rc;
}
