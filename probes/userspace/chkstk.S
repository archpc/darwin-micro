.text
.globl ___chkstk_darwin
___chkstk_darwin:
    mov x12, sp
    mov x15, x9
1:
    cmp x15, #4096
    b.lo 2f
    sub x12, x12, #4096
    str xzr, [x12]
    sub x15, x15, #4096
    b 1b
2:
    ret
