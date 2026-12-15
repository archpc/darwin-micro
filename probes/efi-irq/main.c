// VZGenericPlatform virtio-console probe.
// UEFI app: walks EFI_PCI_IO handles, finds 1af4:1043 (modern virtio console),
// programs the virtio 1.0 TX queue (queue 1), and transmits a marker.
// All progress is also mirrored into an EFI variable for headless diagnosis.

typedef unsigned char UINT8;
typedef unsigned short UINT16;
typedef unsigned int UINT32;
typedef unsigned long long UINT64;
typedef signed long long INT64;
typedef unsigned short CHAR16;
typedef unsigned long long UINTN;
typedef void *EFI_HANDLE;
typedef UINT64 EFI_STATUS;

typedef struct { UINT64 Signature; UINT32 Revision; UINT32 HeaderSize; UINT32 CRC32; UINT32 Reserved; } EFI_TABLE_HEADER;
typedef struct { UINT32 Data1; UINT16 Data2; UINT16 Data3; UINT8 Data4[8]; } EFI_GUID;

typedef struct _EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL;
struct _EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL {
    void *Reset;
    EFI_STATUS (*OutputString)(EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL *, CHAR16 *);
    void *TestString; void *QueryMode; void *SetMode; void *SetAttribute;
    void *ClearScreen; void *SetCursorPosition; void *EnableCursor; void *Mode;
};

typedef EFI_STATUS (*EFI_SET_VARIABLE)(CHAR16 *, EFI_GUID *, UINT32, UINTN, void *);
typedef void (*EFI_RESET_SYSTEM)(UINT32, EFI_STATUS, UINTN, void *);
typedef struct {
    EFI_TABLE_HEADER Hdr;
    void *GetTime; void *SetTime; void *GetWakeupTime; void *SetWakeupTime;
    void *SetVirtualAddressMap; void *ConvertPointer; void *GetVariable;
    void *GetNextVariableName; EFI_SET_VARIABLE SetVariable;
    void *GetNextHighMonotonicCount; EFI_RESET_SYSTEM ResetSystem;
} EFI_RUNTIME_SERVICES_PREFIX;

// Prefix of EFI_BOOT_SERVICES. Service pointer indices are relative to the
// 24-byte table header: HandleProtocol=16, ExitBootServices=26,
// LocateHandleBuffer=36.
typedef struct { EFI_TABLE_HEADER Hdr; void *svc[48]; } EFI_BOOT_SERVICES_PREFIX;

typedef struct {
    EFI_TABLE_HEADER Hdr;
    CHAR16 *FirmwareVendor;
    UINT32 FirmwareRevision;
    EFI_HANDLE ConsoleInHandle; void *ConIn;
    EFI_HANDLE ConsoleOutHandle; EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL *ConOut;
    EFI_HANDLE StandardErrorHandle; EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL *StdErr;
    EFI_RUNTIME_SERVICES_PREFIX *RuntimeServices;
    EFI_BOOT_SERVICES_PREFIX *BootServices;
} EFI_SYSTEM_TABLE;

typedef EFI_STATUS (*EFI_HANDLE_PROTOCOL)(EFI_HANDLE, EFI_GUID *, void **);
typedef EFI_STATUS (*EFI_LOCATE_HANDLE_BUFFER)(UINT32, EFI_GUID *, void *, UINTN *, EFI_HANDLE **);

// EFI_PCI_IO_PROTOCOL prefix. Offsets: Mem.Read=16, Mem.Write=24,
// Pci.Read=48, Pci.Write=56 (UEFI 2.10).
typedef struct _EFI_PCI_IO EFI_PCI_IO;
typedef EFI_STATUS (*EFI_PCI_IO_MEM_READ)(EFI_PCI_IO *, UINT32, UINT8, UINT64, UINTN, void *);
typedef EFI_STATUS (*EFI_PCI_IO_MEM_WRITE)(EFI_PCI_IO *, UINT32, UINT8, UINT64, UINTN, void *);
typedef EFI_STATUS (*EFI_PCI_IO_PCI_READ)(EFI_PCI_IO *, UINT32, UINT32, UINTN, void *);
typedef EFI_STATUS (*EFI_PCI_IO_PCI_WRITE)(EFI_PCI_IO *, UINT32, UINT32, UINTN, void *);
struct _EFI_PCI_IO {
    void *PollMem; void *PollIo;
    EFI_PCI_IO_MEM_READ MemRead;
    EFI_PCI_IO_MEM_WRITE MemWrite;
    void *IoRead; void *IoWrite;
    EFI_PCI_IO_PCI_READ PciRead;
    EFI_PCI_IO_PCI_WRITE PciWrite;
    void *CopyMem; void *Map; void *Unmap;
    void *AllocateBuffer; void *FreeBuffer;
    void *GetBarAttributes; void *SetBarAttributes; void *GetLocation;
};

#define PCI_WIDTH_U8  0
#define PCI_WIDTH_U16 1
#define PCI_WIDTH_U32 2
#define PCI_WIDTH_U64 3

static const CHAR16 var_log_name[] = L"DarwinMuConsoleLog";
static EFI_GUID probe_guid = {
    0x7d3b1f2a, 0x3c4d, 0x4e5f, {0x9a, 0x6b, 0x7c, 0x8d, 0x9e, 0x0f, 0x1a, 0x2b}
};
static EFI_GUID pci_io_guid = {
    0x4cf5b200, 0x68b8, 0x4ca5,
    {0x9e, 0xec, 0xb2, 0x3e, 0x3f, 0x50, 0x02, 0x9a}
};

static EFI_SYSTEM_TABLE *g_st;
static char g_log[2048] __attribute__((aligned(16)));
static unsigned g_log_len;

static void append(const char *s)
{
    while (*s && g_log_len + 1 < sizeof(g_log)) g_log[g_log_len++] = *s++;
    if (g_log_len < sizeof(g_log)) g_log[g_log_len] = 0;
}

static void append_hex(UINT64 v)
{
    static const char hex[] = "0123456789abcdef";
    for (int i = 60; i >= 0; i -= 4) {
        if (g_log_len + 1 < sizeof(g_log)) g_log[g_log_len++] = hex[(v >> i) & 0xf];
    }
    if (g_log_len < sizeof(g_log)) g_log[g_log_len] = 0;
}

static void checkpoint(const char *msg)
{
    append(msg);
    append("\n");
    if (g_st && g_st->RuntimeServices && g_st->RuntimeServices->SetVariable) {
        g_st->RuntimeServices->SetVariable((CHAR16 *)var_log_name, &probe_guid,
            0x7, g_log_len, g_log);
    }
}

static void checkpoint_val(const char *prefix, UINT64 v)
{
    append(prefix);
    append_hex(v);
    append("\n");
    if (g_st && g_st->RuntimeServices && g_st->RuntimeServices->SetVariable) {
        g_st->RuntimeServices->SetVariable((CHAR16 *)var_log_name, &probe_guid,
            0x7, g_log_len, g_log);
    }
}

// Virtio 1.0 split virtqueue, N=16: desc 256B; avail at 256 (4+32=36B);
// used at align4(292)=292 (4+128=132B).
#define QN 16
#define USED_OFF 292
static unsigned char g_ring[4096] __attribute__((aligned(4096)));
static unsigned char g_ring_rx[4096] __attribute__((aligned(4096)));

struct vring_desc { UINT64 addr; UINT32 len; UINT16 flags; UINT16 next; };
struct vring_avail { UINT16 flags; UINT16 idx; UINT16 ring[QN]; };
struct vring_used_elem { UINT32 id; UINT32 len; };
struct vring_used { UINT16 flags; UINT16 idx; struct vring_used_elem ring[QN]; };

typedef struct {
    UINT8 bus; UINT8 slot; UINT8 func;
    EFI_PCI_IO *io;
    UINT64 common_off, notify_off, notify_mult, device_off;
    UINT8 common_bar, notify_bar, device_bar;
    int found, have_common, have_notify, have_device;
} ConsoleDev;

static EFI_STATUS pci_read32(EFI_PCI_IO *io, UINT32 off, UINT32 *v)
{
    return io->PciRead(io, PCI_WIDTH_U32, off, 1, v);
}
static EFI_STATUS pci_write32(EFI_PCI_IO *io, UINT32 off, UINT32 v)
{
    return io->PciWrite(io, PCI_WIDTH_U32, off, 1, &v);
}
static UINT32 mmio_read32(EFI_PCI_IO *io, UINT8 bar, UINT64 off)
{
    UINT32 v = 0xffffffff;
    io->MemRead(io, PCI_WIDTH_U32, bar, off, 1, &v);
    return v;
}
static void mmio_write32(EFI_PCI_IO *io, UINT8 bar, UINT64 off, UINT32 v)
{
    io->MemWrite(io, PCI_WIDTH_U32, bar, off, 1, &v);
}
static UINT16 mmio_read16(EFI_PCI_IO *io, UINT8 bar, UINT64 off)
{
    UINT16 v = 0xffff;
    io->MemRead(io, PCI_WIDTH_U16, bar, off, 1, &v);
    return v;
}
static void mmio_write16(EFI_PCI_IO *io, UINT8 bar, UINT64 off, UINT16 v)
{
    io->MemWrite(io, PCI_WIDTH_U16, bar, off, 1, &v);
}
static UINT8 mmio_read8(EFI_PCI_IO *io, UINT8 bar, UINT64 off)
{
    UINT8 v = 0xff;
    io->MemRead(io, PCI_WIDTH_U8, bar, off, 1, &v);
    return v;
}
static void mmio_write8(EFI_PCI_IO *io, UINT8 bar, UINT64 off, UINT8 v)
{
    io->MemWrite(io, PCI_WIDTH_U8, bar, off, 1, &v);
}
static void mmio_write64(EFI_PCI_IO *io, UINT8 bar, UINT64 off, UINT64 v)
{
    mmio_write32(io, bar, off, (UINT32)v);
    mmio_write32(io, bar, off + 4, (UINT32)(v >> 32));
}

static int parse_caps(ConsoleDev *d, UINT32 cap)
{
    for (int i = 0; i < 48 && (cap & 0xff) >= 0x40; i++) {
        UINT32 hdr, w4, off, len, mult = 0;
        if (pci_read32(d->io, cap & 0xff, &hdr) != 0) break;
        if ((hdr & 0xff) != 0x09) {
            cap = (hdr >> 8) & 0xff;
            continue;
        }
        if (pci_read32(d->io, cap + 4, &w4) != 0) break;
        if (pci_read32(d->io, cap + 8, &off) != 0) break;
        if (pci_read32(d->io, cap + 12, &len) != 0) break;
        UINT32 cfg_type = (hdr >> 24) & 0xff;
        UINT8 bar = (UINT8)(w4 & 0xff);
        if (cfg_type == 1) { d->common_bar = bar; d->common_off = off; d->have_common = 1; }
        else if (cfg_type == 2) {
            pci_read32(d->io, cap + 16, &mult);
            d->notify_bar = bar; d->notify_off = off; d->notify_mult = mult; d->have_notify = 1;
        } else if (cfg_type == 4) { d->device_bar = bar; d->device_off = off; d->have_device = 1; }
        cap = (hdr >> 8) & 0xff;
    }
    return d->have_common && d->have_notify;
}

static int find_console(ConsoleDev *d)
{
    EFI_BOOT_SERVICES_PREFIX *bs = g_st->BootServices;
    EFI_LOCATE_HANDLE_BUFFER locate = (EFI_LOCATE_HANDLE_BUFFER)bs->svc[36];
    EFI_HANDLE_PROTOCOL handle_proto = (EFI_HANDLE_PROTOCOL)bs->svc[16];
    UINTN count = 0;
    EFI_HANDLE *handles = 0;
    EFI_STATUS st = locate(2, &pci_io_guid, 0, &count, &handles);
    checkpoint_val("locate_status=", st);
    checkpoint_val("pci_io_handles=", count);
    if (st != 0 || !handles) return 0;
    for (UINTN i = 0; i < count; i++) {
        EFI_PCI_IO *io = 0;
        if (handle_proto(handles[i], &pci_io_guid, (void **)&io) != 0 || !io) continue;
        UINT32 id = 0;
        if (pci_read32(io, 0, &id) != 0) continue;
        UINT32 vid = id & 0xffff, did = id >> 16;
        append("pci="); append_hex(vid); append(":"); append_hex(did); append("\n");
        if (vid == 0x1af4 && did == 0x1043) {
            d->io = io; d->found = 1;
            checkpoint("found virtio-console 1af4:1043");
            break;
        }
    }
    if (!d->found) { checkpoint("no virtio-console device"); return 0; }
    UINT32 cmdstat = 0;
    pci_read32(d->io, 0x04, &cmdstat);
    pci_write32(d->io, 0x04, cmdstat | 0x6);
    UINT32 cap = 0;
    pci_read32(d->io, 0x34, &cap);
    parse_caps(d, cap);
    checkpoint_val("common_bar=", d->common_bar);
    checkpoint_val("common_off=", d->common_off);
    checkpoint_val("notify_bar=", d->notify_bar);
    checkpoint_val("notify_off=", d->notify_off);
    checkpoint_val("notify_mult=", d->notify_mult);
    checkpoint_val("device_bar=", d->device_bar);
    checkpoint_val("device_off=", d->device_off);
    return d->have_common && d->have_notify;
}

static int setup_and_send(ConsoleDev *d)
{
    EFI_PCI_IO *io = d->io;
    UINT8 cb = d->common_bar;
    UINT64 co = d->common_off;
    UINT8 status = 0;

    mmio_write8(io, cb, co + 0x14, 0);
    for (int i = 0; i < 100000; i++) {
        status = mmio_read8(io, cb, co + 0x14);
        if (status == 0) break;
    }
    checkpoint_val("reset_status=", status);
    mmio_write8(io, cb, co + 0x14, 1);
    mmio_write8(io, cb, co + 0x14, 3);

    mmio_write32(io, cb, co + 0x00, 0);
    UINT32 flo = mmio_read32(io, cb, co + 0x04);
    mmio_write32(io, cb, co + 0x00, 1);
    UINT32 fhi = mmio_read32(io, cb, co + 0x04);
    checkpoint_val("dev_features_lo=", flo);
    checkpoint_val("dev_features_hi=", fhi);
    if (!(fhi & 1)) { checkpoint("VERSION_1 not offered"); return 0; }
    mmio_write32(io, cb, co + 0x08, 0);
    mmio_write32(io, cb, co + 0x0c, 0);
    mmio_write32(io, cb, co + 0x08, 1);
    mmio_write32(io, cb, co + 0x0c, 1);
    mmio_write8(io, cb, co + 0x14, 0x0b);
    status = mmio_read8(io, cb, co + 0x14);
    checkpoint_val("features_ok_status=", status);
    if (!(status & 0x08)) { checkpoint("FEATURES_OK rejected"); return 0; }

    UINT16 nq = mmio_read16(io, cb, co + 0x12);
    checkpoint_val("num_queues=", nq);
    mmio_write16(io, cb, co + 0x16, 1); // TX queue
    UINT16 qsize = mmio_read16(io, cb, co + 0x18);
    checkpoint_val("tx_qsize_max=", qsize);
    UINT16 n = qsize < QN ? qsize : QN;
    if (n != QN) { checkpoint("queue too small"); return 0; }
    mmio_write16(io, cb, co + 0x18, n);
    UINT16 notify_qoff = mmio_read16(io, cb, co + 0x1e);
    checkpoint_val("tx_notify_off=", notify_qoff);

    struct vring_desc *desc = (struct vring_desc *)g_ring;
    struct vring_avail *avail = (struct vring_avail *)(g_ring + 256);
    struct vring_used *used = (struct vring_used *)(g_ring + USED_OFF);
    desc[0].addr = (UINT64)(UINTN)g_log;
    desc[0].len = 0;
    desc[0].flags = 0;
    desc[0].next = 0;
    avail->flags = 0;
    avail->idx = 0;
    used->flags = 0;
    used->idx = 0;

    mmio_write64(io, cb, co + 0x20, (UINT64)(UINTN)g_ring);
    mmio_write64(io, cb, co + 0x28, (UINT64)(UINTN)avail);
    mmio_write64(io, cb, co + 0x30, (UINT64)(UINTN)used);
    mmio_write16(io, cb, co + 0x1c, 1);
    mmio_write8(io, cb, co + 0x14, 0x0f);
    status = mmio_read8(io, cb, co + 0x14);
    checkpoint_val("driver_ok_status=", status);

    unsigned len = g_log_len;
    desc[0].len = len;
    avail->ring[0] = 0;
    __asm__ volatile("dmb ishst" ::: "memory");
    avail->idx = 1;
    __asm__ volatile("dmb ishst\ndsb sy" ::: "memory");

    UINT64 notify_addr = d->notify_off + (UINT64)notify_qoff * d->notify_mult;
    UINT16 qidx = 1;
    io->MemWrite(io, PCI_WIDTH_U16, d->notify_bar, notify_addr, 1, &qidx);
    checkpoint("notified tx queue");

    UINT16 used_idx = used->idx;
    for (int i = 0; i < 2000000; i++) {
        used_idx = used->idx;
        if (used_idx != 0) break;
        __asm__ volatile("yield" ::: "memory");
    }
    checkpoint_val("used_idx=", used_idx);
    if (used_idx == 0) {
        // Some transports expect the notify offset value; retry once as a
        // diagnostic before giving up.
        UINT16 alt = notify_qoff;
        io->MemWrite(io, PCI_WIDTH_U16, d->notify_bar, notify_addr, 1, &alt);
        for (int i = 0; i < 2000000; i++) {
            used_idx = used->idx;
            if (used_idx != 0) break;
            __asm__ volatile("yield" ::: "memory");
        }
        checkpoint_val("used_idx_retry=", used_idx);
    }
    return used_idx != 0;
}


static UINT64 read_sysreg_cntfrq(void)
{
    UINT64 v;
    __asm__ volatile("mrs %0, cntfrq_el0" : "=r"(v));
    return v;
}
static UINT64 read_sysreg_cntvct(void)
{
    UINT64 v;
    __asm__ volatile("mrs %0, cntvct_el0" : "=r"(v));
    return v;
}
static UINT64 read_current_el(void)
{
    UINT64 v;
    __asm__ volatile("mrs %0, CurrentEL" : "=r"(v));
    return (v >> 2) & 3;
}
static UINT64 hvc_call(UINT64 fn, UINT64 a1, UINT64 a2, UINT64 a3)
{
    register UINT64 x0 __asm__("x0") = fn;
    register UINT64 x1 __asm__("x1") = a1;
    register UINT64 x2 __asm__("x2") = a2;
    register UINT64 x3 __asm__("x3") = a3;
    __asm__ volatile("hvc #0" : "+r"(x0) : "r"(x1), "r"(x2), "r"(x3) : "memory");
    return x0;
}


// ---- GICv3 Group 1 + virtual timer PPI 27 probe ----
static volatile UINT64 g_irq_count;
static volatile UINT64 g_irq_intid;

void irq_dispatch(UINT64 intid)
{
    g_irq_intid = intid;
    g_irq_count++;
    if (intid < 32) {
        // Stop the level-triggered source from re-firing immediately.
        volatile UINT32 *sgi = (volatile UINT32 *)0x10020000ULL;
        sgi[0x0180 / 4] = (1u << intid); // GICR_ICENABLER0
        if (intid == 27) {
            __asm__ volatile("msr cntv_ctl_el0, %0" :: "r"((UINT64)0) : "memory");
        }
    }
    __asm__ volatile("dsb sy" ::: "memory");
    __asm__ volatile("msr S3_0_C12_C12_1, %0" :: "r"(intid) : "memory"); // ICC_EOIR1_EL1
    __asm__ volatile("isb" ::: "memory");
}

__asm__(
    ".text\n"
    ".balign 2048\n"
    ".global el1_vectors\n"
    "el1_vectors:\n"
    ".balign 128\n b el1_bad\n"
    ".balign 128\n b el1_irq\n"
    ".balign 128\n b el1_bad\n"
    ".balign 128\n b el1_bad\n"
    ".balign 128\n b el1_bad\n"
    ".balign 128\n b el1_irq\n"
    ".balign 128\n b el1_bad\n"
    ".balign 128\n b el1_bad\n"
    ".balign 128\n b el1_bad\n"
    ".balign 128\n b el1_bad\n"
    ".balign 128\n b el1_bad\n"
    ".balign 128\n b el1_bad\n"
    ".balign 128\n b el1_bad\n"
    ".balign 128\n b el1_bad\n"
    ".balign 128\n b el1_bad\n"
    ".balign 128\n b el1_bad\n"
    "el1_irq:\n"
    " sub sp, sp, #176\n"
    " stp x0, x1, [sp, #0]\n"
    " stp x2, x3, [sp, #16]\n"
    " stp x4, x5, [sp, #32]\n"
    " stp x6, x7, [sp, #48]\n"
    " stp x8, x9, [sp, #64]\n"
    " stp x10, x11, [sp, #80]\n"
    " stp x12, x13, [sp, #96]\n"
    " stp x14, x15, [sp, #112]\n"
    " stp x16, x17, [sp, #128]\n"
    " str x18, [sp, #144]\n"
    " stp x29, x30, [sp, #152]\n"
    " mrs x0, S3_0_C12_C12_0\n" // ICC_IAR1_EL1
    " bl irq_dispatch\n"
    " ldr x18, [sp, #144]\n"
    " ldp x29, x30, [sp, #152]\n"
    " ldp x16, x17, [sp, #128]\n"
    " ldp x14, x15, [sp, #112]\n"
    " ldp x12, x13, [sp, #96]\n"
    " ldp x10, x11, [sp, #80]\n"
    " ldp x8, x9, [sp, #64]\n"
    " ldp x6, x7, [sp, #48]\n"
    " ldp x4, x5, [sp, #32]\n"
    " ldp x2, x3, [sp, #16]\n"
    " ldp x0, x1, [sp, #0]\n"
    " add sp, sp, #176\n"
    " eret\n"
    "el1_bad:\n"
    " wfe\n"
    " b el1_bad\n"
    ".global mu_secondary_spin\n"
    "mu_secondary_spin:\n"
    " wfe\n"
    " b mu_secondary_spin\n"
);

extern char el1_vectors[];
static inline void write_gic_sysreg_sre(UINT64 v) { __asm__ volatile("msr S3_0_C12_C12_5, %0" :: "r"(v) : "memory"); }
static inline UINT64 read_gic_sysreg_sre(void) { UINT64 v; __asm__ volatile("mrs %0, S3_0_C12_C12_5" : "=r"(v)); return v; }
static inline void write_gic_sysreg_pmr(UINT64 v) { __asm__ volatile("msr S3_0_C4_C6_0, %0" :: "r"(v) : "memory"); }
static inline void write_gic_sysreg_bpr1(UINT64 v) { __asm__ volatile("msr S3_0_C12_C12_3, %0" :: "r"(v) : "memory"); }
static inline void write_gic_sysreg_igrpen1(UINT64 v) { __asm__ volatile("msr S3_0_C12_C12_7, %0" :: "r"(v) : "memory"); }

static UINT64 gic_timer_test(void)
{
    UINT64 old_vbar;
    __asm__ volatile("mrs %0, vbar_el1" : "=r"(old_vbar));
    __asm__ volatile("msr daifset, #2" ::: "memory");
    __asm__ volatile("msr vbar_el1, %0" :: "r"((UINT64)(UINTN)el1_vectors) : "memory");
    write_gic_sysreg_sre(1);
    UINT64 sre = read_gic_sysreg_sre();
    checkpoint_val("icc_sre_el1=", sre);
    write_gic_sysreg_pmr(0xff);
    write_gic_sysreg_bpr1(0);
    write_gic_sysreg_igrpen1(1);

    volatile UINT32 *gicd = (volatile UINT32 *)0x10000000ULL;
    UINT32 ctl = gicd[0];
    checkpoint_val("gicd_ctlr_before=", ctl);
    gicd[0] = ctl | 0x3u;
    __asm__ volatile("dsb sy" ::: "memory");
    checkpoint_val("gicd_ctlr_after=", gicd[0]);

    volatile UINT32 *gicr = (volatile UINT32 *)0x10010000ULL;
    volatile UINT32 *waker = gicr + (0x14 / 4);
    UINT32 wv = *waker;
    *waker = wv & ~2u;
    __asm__ volatile("dsb sy" ::: "memory");
    int woke = 0;
    for (int i = 0; i < 1000000; i++) {
        if (!(*waker & 4u)) { woke = 1; break; }
    }
    checkpoint_val("gicr_children_asleep_clear=", woke);

    volatile UINT32 *sgi = (volatile UINT32 *)0x10020000ULL;
    sgi[0x0080 / 4] = 0xffffffffu;  // IGROUPR0: all SGI/PPI Group 1 NS
    sgi[0x0180 / 4] = 0xffffffffu;  // ICENABLER0: disable all SGI/PPI
    sgi[0x0280 / 4] = 0xffffffffu;  // ICPENDR0: clear pending
    __asm__ volatile("dsb sy" ::: "memory");
    volatile UINT8 *prio = (volatile UINT8 *)sgi;
    prio[0x400 + 27] = 0x80;
    sgi[0x0c04 / 4] &= ~(3u << 22); // PPI 27 level-sensitive
    sgi[0x0100 / 4] = (1u << 27);   // enable PPI 27 only
    __asm__ volatile("dsb sy" ::: "memory");
    checkpoint_val("gicr_isenabler0=", sgi[0x0100 / 4]);

    UINT64 pt_ctl_before; __asm__ volatile("mrs %0, cntp_ctl_el0" : "=r"(pt_ctl_before));
    checkpoint_val("cntp_ctl_before=", pt_ctl_before);
    __asm__ volatile("msr cntp_ctl_el0, %0" :: "r"((UINT64)0) : "memory");
    sgi[0x0280 / 4] = 0xffffffffu; // clear pending again
    UINT64 tval = 2400000ULL; // 100 ms at 24 MHz
    __asm__ volatile("msr cntv_tval_el0, %0" :: "r"(tval));
    UINT64 ctlv = 1; // ENABLE, IMASK=0
    __asm__ volatile("msr cntv_ctl_el0, %0" :: "r"(ctlv) : "memory");
    __asm__ volatile("isb" ::: "memory");
    UINT64 ctl_readback; __asm__ volatile("mrs %0, cntv_ctl_el0" : "=r"(ctl_readback));
    checkpoint_val("cntv_ctl=", ctl_readback);
    UINT64 tval_rb; __asm__ volatile("mrs %0, cntv_tval_el0" : "=r"(tval_rb));
    checkpoint_val("cntv_tval_rb=", tval_rb);
    UINT64 start = read_sysreg_cntvct();
    checkpoint("arming irq");
    __asm__ volatile("msr daifclr, #2" ::: "memory");
    while (!g_irq_count) {
        UINT64 now = read_sysreg_cntvct();
        if (now - start > 24ULL * 1000000ULL * 5ULL) break; // 5 s guard
    }
    __asm__ volatile("msr daifset, #2" ::: "memory");
    checkpoint_val("gicr_ispendr0_after=", sgi[0x0200 / 4]);
    UINT64 ctl_after; __asm__ volatile("mrs %0, cntv_ctl_el0" : "=r"(ctl_after));
    checkpoint_val("cntv_ctl_after=", ctl_after);
    UINT64 tval_after; __asm__ volatile("mrs %0, cntv_tval_el0" : "=r"(tval_after));
    checkpoint_val("cntv_tval_after=", tval_after);
    __asm__ volatile("msr cntv_ctl_el0, %0" :: "r"((UINT64)0) : "memory");
    sgi[0x0100 / 4] = (1u << 27); // leave disabled? clear enable
    sgi[0x0180 / 4] = (1u << 27); // GICR_ICENABLER0
    __asm__ volatile("msr vbar_el1, %0" :: "r"(old_vbar) : "memory");
    checkpoint_val("gic_irq_last_intid=", g_irq_intid);
    return g_irq_count;
}


static UINT64 read_mpidr(void)
{
    UINT64 v; __asm__ volatile("mrs %0, mpidr_el1" : "=r"(v)); return v;
}
static void clean_dcache_line(UINT64 addr)
{
    __asm__ volatile("dc civac, %0" :: "r"(addr) : "memory");
    __asm__ volatile("dsb sy\nisb" ::: "memory");
}
extern char mu_secondary_spin[];
static void psci_smp_probe(void)
{
    UINT64 mpidr = read_mpidr();
    checkpoint_val("mpidr_el1=", mpidr);
    UINT64 cpu1 = (mpidr & ~0xffULL) | ((mpidr & 0xffULL) + 1ULL);
    UINT64 st0 = hvc_call(0xC4000004ULL, 1, 0, 0);
    checkpoint_val("affinity_info_1=", st0);
    UINT64 stm = hvc_call(0xC4000004ULL, cpu1, 0, 0);
    checkpoint_val("affinity_info_mpidr1=", stm);
    UINT64 entry = (UINT64)(UINTN)mu_secondary_spin;
    clean_dcache_line(entry);
    checkpoint_val("psci_entry=", entry);
    UINT64 r1 = hvc_call(0xC4000003ULL, 1, entry, 0x1234);
    checkpoint_val("cpu_on_aff1=", r1);
    if ((INT64)r1 < 0) {
        UINT64 r2 = hvc_call(0xC4000003ULL, cpu1, entry, 0x1234);
        checkpoint_val("cpu_on_mpidr1=", r2);
    }
    UINT64 st1 = hvc_call(0xC4000004ULL, 1, 0, 0);
    checkpoint_val("affinity_info_1_after=", st1);
    UINT64 stm1 = hvc_call(0xC4000004ULL, cpu1, 0, 0);
    checkpoint_val("affinity_info_mpidr1_after=", stm1);
}

EFI_STATUS efi_main(EFI_HANDLE ImageHandle, EFI_SYSTEM_TABLE *SystemTable)
{
    (void)ImageHandle;
    g_st = SystemTable;
    checkpoint("DARWIN-MU-CONSOLE-PROBE start");
    if (!SystemTable) return 1;
    if (SystemTable->ConOut && SystemTable->ConOut->OutputString) {
        static const CHAR16 banner[] = L"DARWIN-MU-CONSOLE-PROBE\r\n";
        SystemTable->ConOut->OutputString(SystemTable->ConOut, (CHAR16 *)banner);
    }
    ConsoleDev dev;
    dev.found = 0; dev.have_common = 0; dev.have_notify = 0; dev.have_device = 0; dev.common_bar = 0; dev.common_off = 0;
    dev.notify_bar = 0; dev.notify_off = 0; dev.notify_mult = 0;
    dev.device_bar = 0; dev.device_off = 0; dev.io = 0;
    if (!find_console(&dev)) { checkpoint("probe abort: no console"); return 2; }
    checkpoint_val("current_el=", read_current_el());
    UINT64 frq = read_sysreg_cntfrq();
    UINT64 t1 = read_sysreg_cntvct();
    for (volatile int i = 0; i < 1000000; i++) { }
    UINT64 t2 = read_sysreg_cntvct();
    checkpoint_val("cntfrq_el0=", frq);
    checkpoint_val("cntvct_delta=", t2 - t1);
    UINT64 psci_ver = hvc_call(0x84000000ULL, 0, 0, 0);
    checkpoint_val("psci_version=", psci_ver);
    UINT64 aff1 = hvc_call(0x84000004ULL, 1, 0, 0);
    checkpoint_val("psci_affinity_info_cpu1=", aff1);
    g_irq_count = 0; g_irq_intid = 0;
    UINT64 irq_count = gic_timer_test();
    checkpoint_val("gic_irq_count=", irq_count);
    psci_smp_probe();
    if (!setup_and_send(&dev)) checkpoint("probe abort: tx not consumed");
    else checkpoint("DARWIN-MU-VZ-CONSOLE-TX-COMPLETE");
    if (SystemTable->RuntimeServices && SystemTable->RuntimeServices->ResetSystem) {
        SystemTable->RuntimeServices->ResetSystem(2, 0, 0, 0); // EfiResetShutdown
    }
    return 0;
}
