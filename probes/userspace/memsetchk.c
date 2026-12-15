void *__memset_chk(void *dst, int c, unsigned long n, unsigned long dstlen) {
    unsigned char *p = (unsigned char *)dst;
    (void)dstlen;
    while (n--) *p++ = (unsigned char)c;
    return dst;
}
