// Minimal VZ EFI loader: loads a Mach-O XNU kernel from the ESP, prepares
// boot_args and a prearmed virtio-console TX queue, exits Boot Services,
// turns off the MMU/caches, and jumps to XNU with:
//   x0 = boot_args physical address
//   x1 = early-console struct { data, avail, notify } physical address
//
// The disposable BCM2711 kernel used for the boundary test overwrites the
// first byte of the prepared marker with 'X' and rings queue 1.

typedef unsigned char UINT8;
typedef unsigned short UINT16;
typedef unsigned int UINT32;
typedef unsigned long long UINT64;
typedef signed long long INT64;
typedef unsigned short CHAR16;
typedef unsigned long long UINTN;
typedef void *EFI_HANDLE;
typedef UINT64 EFI_STATUS;
typedef UINT64 EFI_PHYSICAL_ADDRESS;

typedef struct { UINT64 Signature; UINT32 Revision; UINT32 HeaderSize; UINT32 CRC32; UINT32 Reserved; } EFI_TABLE_HEADER;
typedef struct { UINT32 Data1; UINT16 Data2; UINT16 Data3; UINT8 Data4[8]; } EFI_GUID;

typedef struct { EFI_TABLE_HEADER Hdr; void *svc[48]; } EFI_BOOT_SERVICES_PREFIX;
typedef EFI_STATUS (*EFI_SET_VARIABLE)(CHAR16 *, EFI_GUID *, UINT32, UINTN, void *);
typedef struct {
    EFI_TABLE_HEADER Hdr;
    void *GetTime; void *SetTime; void *GetWakeupTime; void *SetWakeupTime;
    void *SetVirtualAddressMap; void *ConvertPointer; void *GetVariable;
    void *GetNextVariableName; EFI_SET_VARIABLE SetVariable;
} EFI_RUNTIME_SERVICES_PREFIX;
typedef struct {
    EFI_TABLE_HEADER Hdr;
    CHAR16 *FirmwareVendor; UINT32 FirmwareRevision;
    EFI_HANDLE ConsoleInHandle; void *ConIn;
    EFI_HANDLE ConsoleOutHandle; void *ConOut;
    EFI_HANDLE StandardErrorHandle; void *StdErr;
    EFI_RUNTIME_SERVICES_PREFIX *RuntimeServices;
    EFI_BOOT_SERVICES_PREFIX *BootServices;
} EFI_SYSTEM_TABLE;

typedef EFI_STATUS (*EFI_ALLOCATE_PAGES)(UINT32, UINT32, UINTN, EFI_PHYSICAL_ADDRESS *);
typedef EFI_STATUS (*EFI_GET_MEMORY_MAP)(UINTN *, void *, UINTN *, UINTN *, UINT32 *);
typedef EFI_STATUS (*EFI_HANDLE_PROTOCOL)(EFI_HANDLE, EFI_GUID *, void **);
typedef EFI_STATUS (*EFI_EXIT_BOOT_SERVICES)(EFI_HANDLE, UINTN);
typedef EFI_STATUS (*EFI_LOCATE_HANDLE_BUFFER)(UINT32, EFI_GUID *, void *, UINTN *, EFI_HANDLE **);

typedef struct _EFI_PCI_IO EFI_PCI_IO;
typedef EFI_STATUS (*EFI_PCI_IO_MEM_READ)(EFI_PCI_IO *, UINT32, UINT8, UINT64, UINTN, void *);
typedef EFI_STATUS (*EFI_PCI_IO_MEM_WRITE)(EFI_PCI_IO *, UINT32, UINT8, UINT64, UINTN, void *);
typedef EFI_STATUS (*EFI_PCI_IO_PCI_READ)(EFI_PCI_IO *, UINT32, UINT32, UINTN, void *);
typedef EFI_STATUS (*EFI_PCI_IO_PCI_WRITE)(EFI_PCI_IO *, UINT32, UINT32, UINTN, void *);
struct _EFI_PCI_IO {
    void *PollMem; void *PollIo;
    EFI_PCI_IO_MEM_READ MemRead; EFI_PCI_IO_MEM_WRITE MemWrite;
    void *IoRead; void *IoWrite;
    EFI_PCI_IO_PCI_READ PciRead; EFI_PCI_IO_PCI_WRITE PciWrite;
    void *CopyMem; void *Map; void *Unmap;
    void *AllocateBuffer; void *FreeBuffer;
    void *GetBarAttributes; void *SetBarAttributes; void *GetLocation;
};
#define W_U8 0
#define W_U16 1
#define W_U32 2
#define W_U64 3

// EFI_LOADED_IMAGE_PROTOCOL prefix (DeviceHandle at offset 24, ImageBase 64,
// ImageSize 72).
typedef struct {
    UINT32 Revision; UINT32 pad;
    EFI_HANDLE ParentHandle;
    EFI_SYSTEM_TABLE *SystemTable;
    EFI_HANDLE DeviceHandle;
    void *FilePath;
    void *Reserved;
    UINT32 LoadOptionsSize; UINT32 pad2;
    void *LoadOptions;
    void *ImageBase;
    UINT64 ImageSize;
} EFI_LOADED_IMAGE_PREFIX;

typedef EFI_STATUS (*EFI_FILE_OPEN)(void *, void **, CHAR16 *, UINT64, UINT64);
typedef EFI_STATUS (*EFI_FILE_CLOSE)(void *);
typedef EFI_STATUS (*EFI_FILE_READ)(void *, UINTN *, void *);
typedef struct {
    UINT64 Revision;
    EFI_FILE_OPEN Open;
    EFI_FILE_CLOSE Close;
    void *Delete;
    EFI_FILE_READ Read;
} EFI_FILE_PROTOCOL_PREFIX;
typedef struct {
    UINT64 Revision;
    EFI_STATUS (*OpenVolume)(void *, void **);
} EFI_SIMPLE_FILE_SYSTEM_PREFIX;

static EFI_GUID pci_io_guid = {0x4cf5b200, 0x68b8, 0x4ca5, {0x9e, 0xec, 0xb2, 0x3e, 0x3f, 0x50, 0x02, 0x9a}};
static EFI_GUID loaded_image_guid = {0x5b1b31a1, 0x9562, 0x11d2, {0x8e, 0x3f, 0x00, 0xa0, 0xc9, 0x69, 0x72, 0x3b}};
static EFI_GUID sfs_guid = {0x964e5b22, 0x6459, 0x11d2, {0x8e, 0x39, 0x00, 0xa0, 0xc9, 0x69, 0x72, 0x3b}};

static EFI_SYSTEM_TABLE *g_st;
static UINT8 g_mmap[65536] __attribute__((aligned(16)));
static char g_log[1024];
static unsigned g_llen;
static const CHAR16 logvar[] = L"DarwinMuLoaderLog";
static EFI_GUID logguid = {0x7d3b1f2a, 0x3c4d, 0x4e5f, {0x9a, 0x6b, 0x7c, 0x8d, 0x9e, 0x0f, 0x1a, 0x2b}};
static void logmsg(const char *s) {
    while (*s && g_llen + 1 < sizeof(g_log)) g_log[g_llen++] = *s++;
    g_log[g_llen] = 0;
    if (g_st && g_st->RuntimeServices && g_st->RuntimeServices->SetVariable)
        g_st->RuntimeServices->SetVariable((CHAR16 *)logvar, &logguid, 0x7, g_llen, g_log);
}
static void loghex(UINT64 v) {
    static const char hx[] = "0123456789abcdef";
    char tmp[19]; tmp[0]='0'; tmp[1]='x';
    for (int i=0;i<16;i++) tmp[2+i]=hx[(v >> (60-4*i)) & 0xf];
    tmp[18]=0; logmsg(tmp); logmsg("\n");
}

static EFI_STATUS pci_read32(EFI_PCI_IO *io, UINT32 off, UINT32 *v) { return io->PciRead(io, W_U32, off, 1, v); }
static EFI_STATUS pci_write32(EFI_PCI_IO *io, UINT32 off, UINT32 v) { return io->PciWrite(io, W_U32, off, 1, &v); }
static UINT32 mmio_read32(EFI_PCI_IO *io, UINT8 bar, UINT64 off) { UINT32 v = 0; io->MemRead(io, W_U32, bar, off, 1, &v); return v; }
static void mmio_write32(EFI_PCI_IO *io, UINT8 bar, UINT64 off, UINT32 v) { io->MemWrite(io, W_U32, bar, off, 1, &v); }
static UINT16 mmio_read16(EFI_PCI_IO *io, UINT8 bar, UINT64 off) { UINT16 v = 0; io->MemRead(io, W_U16, bar, off, 1, &v); return v; }
static void mmio_write16(EFI_PCI_IO *io, UINT8 bar, UINT64 off, UINT16 v) { io->MemWrite(io, W_U16, bar, off, 1, &v); }
static UINT8 mmio_read8(EFI_PCI_IO *io, UINT8 bar, UINT64 off) { UINT8 v = 0; io->MemRead(io, W_U8, bar, off, 1, &v); return v; }
static void mmio_write8(EFI_PCI_IO *io, UINT8 bar, UINT64 off, UINT8 v) { io->MemWrite(io, W_U8, bar, off, 1, &v); }
static void mmio_write64(EFI_PCI_IO *io, UINT8 bar, UINT64 off, UINT64 v) {
    mmio_write32(io, bar, off, (UINT32)v); mmio_write32(io, bar, off + 4, (UINT32)(v >> 32));
}

typedef struct {
    EFI_PCI_IO *io;
    UINT8 common_bar, notify_bar;
    UINT64 common_off, notify_off, notify_mult;
    int have_common, have_notify;
} ConsoleDev;

static int parse_caps(ConsoleDev *d, UINT32 cap)
{
    for (int i = 0; i < 48 && (cap & 0xff) >= 0x40; i++) {
        UINT32 hdr, w4, off, mult = 0;
        if (pci_read32(d->io, cap & 0xff, &hdr) != 0) break;
        if ((hdr & 0xff) != 0x09) { cap = (hdr >> 8) & 0xff; continue; }
        if (pci_read32(d->io, cap + 4, &w4) != 0) break;
        if (pci_read32(d->io, cap + 8, &off) != 0) break;
        UINT32 cfg_type = (hdr >> 24) & 0xff;
        UINT8 bar = (UINT8)(w4 & 0xff);
        if (cfg_type == 1) { d->common_bar = bar; d->common_off = off; d->have_common = 1; }
        else if (cfg_type == 2) {
            pci_read32(d->io, cap + 16, &mult);
            d->notify_bar = bar; d->notify_off = off; d->notify_mult = mult; d->have_notify = 1;
        }
        cap = (hdr >> 8) & 0xff;
    }
    return d->have_common && d->have_notify;
}

static int find_console(ConsoleDev *d)
{
    EFI_BOOT_SERVICES_PREFIX *bs = g_st->BootServices;
    EFI_LOCATE_HANDLE_BUFFER locate = (EFI_LOCATE_HANDLE_BUFFER)bs->svc[36];
    EFI_HANDLE_PROTOCOL handle_proto = (EFI_HANDLE_PROTOCOL)bs->svc[16];
    UINTN count = 0; EFI_HANDLE *handles = 0;
    if (locate(2, &pci_io_guid, 0, &count, &handles) != 0) return 0;
    for (UINTN i = 0; i < count; i++) {
        EFI_PCI_IO *io = 0; UINT32 id = 0;
        if (handle_proto(handles[i], &pci_io_guid, (void **)&io) != 0 || !io) continue;
        if (pci_read32(io, 0, &id) != 0) continue;
        if ((id & 0xffff) == 0x1af4 && (id >> 16) == 0x1043) {
            d->io = io;
            UINT32 cmdstat = 0; pci_read32(io, 0x04, &cmdstat); pci_write32(io, 0x04, cmdstat | 0x6);
            UINT32 cap = 0; pci_read32(io, 0x34, &cap);
            return parse_caps(d, cap);
        }
    }
    return 0;
}

// Split virtqueue layout, N=16: desc[16] at 0, avail at 256, used at 292.
#define QN 16
#define USED_OFF 292
struct vring_desc { UINT64 addr; UINT32 len; UINT16 flags; UINT16 next; };
struct vring_avail { UINT16 flags; UINT16 idx; UINT16 ring[QN]; };
struct vring_used_elem { UINT32 id; UINT32 len; };
struct vring_used { UINT16 flags; UINT16 idx; struct vring_used_elem ring[QN]; };

static int console_init(ConsoleDev *d, UINT64 ring_addr, UINT64 log_addr, UINT64 mark_addr,
    UINT64 rx_ring_addr, UINT64 rxbuf_addr, UINT64 *notify_out, UINT64 *notify_rx_out)
{
    EFI_PCI_IO *io = d->io;
    UINT8 cb = d->common_bar; UINT64 co = d->common_off;
    mmio_write8(io, cb, co + 0x14, 0);
    for (int i = 0; i < 200000; i++) if (mmio_read8(io, cb, co + 0x14) == 0) break;
    mmio_write8(io, cb, co + 0x14, 1);
    mmio_write8(io, cb, co + 0x14, 3);
    mmio_write32(io, cb, co + 0x00, 0); UINT32 flo = mmio_read32(io, cb, co + 0x04);
    mmio_write32(io, cb, co + 0x00, 1); UINT32 fhi = mmio_read32(io, cb, co + 0x04);
    if (!(fhi & 1)) return 0;
    mmio_write32(io, cb, co + 0x08, 0); mmio_write32(io, cb, co + 0x0c, 0);
    mmio_write32(io, cb, co + 0x08, 1); mmio_write32(io, cb, co + 0x0c, 1);
    mmio_write8(io, cb, co + 0x14, 0x0b);
    if (!(mmio_read8(io, cb, co + 0x14) & 0x08)) return 0;
    // Queue 0: receive buffers for virtio-console port 0.
    mmio_write16(io, cb, co + 0x16, 0);
    UINT16 qsize0 = mmio_read16(io, cb, co + 0x18);
    if (qsize0 < QN) return 0;
    mmio_write16(io, cb, co + 0x18, QN);
    UINT16 notify_qoff0 = mmio_read16(io, cb, co + 0x1e);
    struct vring_desc *rdesc = (struct vring_desc *)(UINTN)rx_ring_addr;
    struct vring_avail *ravail = (struct vring_avail *)(UINTN)(rx_ring_addr + 256);
    struct vring_used *rused = (struct vring_used *)(UINTN)(rx_ring_addr + USED_OFF);
    for (int i = 0; i < QN; i++) {
        rdesc[i].addr = rxbuf_addr + (UINT64)i * 64;
        rdesc[i].len = 64;
        rdesc[i].flags = 2; // VIRTQ_DESC_F_WRITE
        rdesc[i].next = 0;
        ravail->ring[i] = (UINT16)i;
    }
    ravail->flags = 0; ravail->idx = QN; rused->flags = 0; rused->idx = 0;
    mmio_write64(io, cb, co + 0x20, rx_ring_addr);
    mmio_write64(io, cb, co + 0x28, rx_ring_addr + 256);
    mmio_write64(io, cb, co + 0x30, rx_ring_addr + USED_OFF);
    mmio_write16(io, cb, co + 0x1c, 1);
    mmio_write16(io, cb, co + 0x16, 1);
    UINT16 qsize = mmio_read16(io, cb, co + 0x18);
    if (qsize < QN) return 0;
    mmio_write16(io, cb, co + 0x18, QN);
    UINT16 notify_qoff = mmio_read16(io, cb, co + 0x1e);
    struct vring_desc *desc = (struct vring_desc *)(UINTN)ring_addr;
    struct vring_avail *avail = (struct vring_avail *)(UINTN)(ring_addr + 256);
    struct vring_used *used = (struct vring_used *)(UINTN)(ring_addr + USED_OFF);
    for (int i = 0; i < 64; i++) desc[i].addr = desc[i].len = desc[i].flags = desc[i].next = 0;
    desc[0].addr = log_addr; desc[0].len = 29; desc[0].flags = 0; desc[0].next = 0;
    desc[1].addr = mark_addr; desc[1].len = 23; desc[1].flags = 0; desc[1].next = 0;
    avail->flags = 0; avail->idx = 0; used->flags = 0; used->idx = 0;
    mmio_write64(io, cb, co + 0x20, ring_addr);
    mmio_write64(io, cb, co + 0x28, ring_addr + 256);
    mmio_write64(io, cb, co + 0x30, ring_addr + USED_OFF);
    mmio_write16(io, cb, co + 0x1c, 1);
    mmio_write8(io, cb, co + 0x14, 0x0f);
    *notify_out = d->notify_off + (UINT64)notify_qoff * d->notify_mult;
    *notify_rx_out = d->notify_off + (UINT64)notify_qoff0 * d->notify_mult;
    UINT16 rxq = 0;
    d->io->MemWrite(d->io, W_U16, d->notify_bar, *notify_rx_out, 1, &rxq);
    return 1;
}

static void loader_console_send(ConsoleDev *d, UINT64 ring_addr, UINT64 notify, UINT16 qidx)
{
    struct vring_avail *avail = (struct vring_avail *)(UINTN)(ring_addr + 256);
    struct vring_used *used = (struct vring_used *)(UINTN)(ring_addr + USED_OFF);
    avail->ring[0] = 0;
    __asm__ volatile("dmb ishst" ::: "memory");
    avail->idx = 1;
    __asm__ volatile("dmb ishst\ndsb sy" ::: "memory");
    UINT16 v = qidx;
    d->io->MemWrite(d->io, W_U16, d->notify_bar, notify, 1, &v);
    for (int i = 0; i < 2000000; i++) {
        if (used->idx != 0) break;
        __asm__ volatile("yield" ::: "memory");
    }
}

static void copy_mem(void *dst, const void *src, UINTN n)
{
    UINT8 *d = dst; const UINT8 *s = src;
    while (n--) *d++ = *s++;
}
static void zero_mem(void *dst, UINTN n)
{
    UINT8 *d = dst; while (n--) *d++ = 0;
}
static UINT16 rd16(const void *p, UINTN off) { return *(const UINT16 *)((const UINT8 *)p + off); }
static UINT32 rd32(const void *p, UINTN off) { return *(const UINT32 *)((const UINT8 *)p + off); }
static UINT64 rd64(const void *p, UINTN off) { return *(const UINT64 *)((const UINT8 *)p + off); }
static void wr16(void *p, UINTN off, UINT16 v) { *(UINT16 *)((UINT8 *)p + off) = v; }
static void wr32(void *p, UINTN off, UINT32 v) { *(UINT32 *)((UINT8 *)p + off) = v; }
static void wr64(void *p, UINTN off, UINT64 v) { *(UINT64 *)((UINT8 *)p + off) = v; }


// ---- Minimal Apple device tree writer (depth-first packed format) ----
struct dt { UINT8 *base; UINTN off; };
static void dt_u32(struct dt *d, UINT32 v) { *(UINT32 *)(d->base + d->off) = v; d->off += 4; }
static void dt_u64(struct dt *d, UINT64 v) { for (int i = 0; i < 8; i++) d->base[d->off++] = (UINT8)(v >> (8 * i)); }
static void dt_bytes(struct dt *d, const void *p, UINTN n) { const UINT8 *b = p; for (UINTN i = 0; i < n; i++) d->base[d->off++] = b[i]; }
static void dt_pad(struct dt *d) { while (d->off & 3) d->base[d->off++] = 0; }
static void dt_node(struct dt *d, UINT32 props, UINT32 children) { dt_u32(d, props); dt_u32(d, children); }
static void dt_prop_hdr(struct dt *d, const char *name, UINT32 len) {
    UINT8 hdr[36]; for (int i = 0; i < 36; i++) hdr[i] = 0;
    for (int i = 0; name[i] && i < 31; i++) hdr[i] = (UINT8)name[i];
    *(UINT32 *)(hdr + 32) = len;
    dt_bytes(d, hdr, 36);
}
static void dt_str(struct dt *d, const char *name, const char *v) {
    UINT32 n = 0; while (v[n]) n++;
    dt_prop_hdr(d, name, n + 1); dt_bytes(d, v, n + 1); dt_pad(d);
}
static void dt_u32p(struct dt *d, const char *name, UINT32 v) { dt_prop_hdr(d, name, 4); dt_u32(d, v); }
static void dt_u64p(struct dt *d, const char *name, UINT64 v) { dt_prop_hdr(d, name, 8); dt_u64(d, v); }
static void dt_u64pair(struct dt *d, const char *name, UINT64 a, UINT64 b) { dt_prop_hdr(d, name, 16); dt_u64(d, a); dt_u64(d, b); }
static void dt_seed(struct dt *d, const char *name) { dt_prop_hdr(d, name, 256); for (int i = 0; i < 256; i++) d->base[d->off++] = (UINT8)(i * 37 + 11); }

static UINT32 build_dt(UINT64 dt_pa, UINT64 base, UINT64 virt_base,
    UINT64 ring_pa, UINT64 avail_pa, UINT64 used_pa, UINT64 txbuf_pa, UINT64 notify_abs, UINT64 root_pa, UINT64 root_len,
    UINT64 rx_ring_pa, UINT64 rxbuf_pa, UINT64 notify_rx_abs)
{
    struct dt d; d.base = (UINT8 *)(UINTN)dt_pa; d.off = 0;
    dt_node(&d, 1, 4);
    dt_str(&d, "name", "device-tree");
    // chosen + memory-map
    dt_node(&d, 6, 1);
    dt_str(&d, "name", "chosen");
    dt_u32p(&d, "embedded-panic-log-size", 0x80000);
    dt_u64p(&d, "dram-base", 0x70000000ULL);
    dt_u64p(&d, "dram-size", 512ULL * 1024 * 1024);
    dt_seed(&d, "random-seed");
    dt_str(&d, "entropy-source", "none");
    dt_node(&d, 2, 0);
    dt_str(&d, "name", "memory-map");
    dt_u64pair(&d, "RAMDisk", root_pa, root_len);
    // cpus
    dt_node(&d, 1, 1);
    dt_str(&d, "name", "cpus");
    for (int cpu = 0; cpu < 1; cpu++) {
        dt_node(&d, 12, 0);
        dt_str(&d, "name", cpu == 0 ? "cpu0" : "cpu1");
        dt_str(&d, "device_type", "cpu");
        dt_str(&d, "compatible", "apple,vz-cpu");
        dt_str(&d, "state", cpu == 0 ? "running" : "halted");
        dt_u32p(&d, "reg", (UINT32)cpu);
        dt_str(&d, "enable-method", "psci");
        dt_u32p(&d, "timebase-frequency", 24000000);
        dt_u32p(&d, "bus-frequency", 100000000);
        dt_u32p(&d, "memory-frequency", 400000000);
        dt_u32p(&d, "peripheral-frequency", 100000000);
        dt_u32p(&d, "fixed-frequency", 24000000);
        dt_u32p(&d, "clock-frequency", 2500000000U);
    }
    // arm-io + serial
    dt_node(&d, 3, 2);
    dt_str(&d, "name", "arm-io");
    dt_str(&d, "device_type", "soc");
    dt_u64pair(&d, "ranges", 0, 0x10000000ULL);
    dt_node(&d, 4, 0);
    dt_str(&d, "name", "gic");
    dt_str(&d, "interrupt-controller", "master");
    dt_u64pair(&d, "reg", 0, 0x20000);
    dt_u64pair(&d, "cpu-reg", 0x10000, 0x20000);
    dt_node(&d, 14, 0);
    dt_str(&d, "name", "vzconsole");
    dt_str(&d, "compatible", "vz,virtio-console");
    dt_u32p(&d, "AAPL,phandle", 1);
    dt_u64p(&d, "ring-va", virt_base + (ring_pa - base));
    dt_u64p(&d, "avail-va", virt_base + (avail_pa - base));
    dt_u64p(&d, "used-va", virt_base + (used_pa - base));
    dt_u64p(&d, "txbuf-va", virt_base + (txbuf_pa - base));
    dt_u64p(&d, "txbuf-pa", txbuf_pa);
    dt_u64p(&d, "notify-pa", notify_abs);
    dt_u64p(&d, "rx-ring-va", virt_base + (rx_ring_pa - base));
    dt_u64p(&d, "rx-used-va", virt_base + (rx_ring_pa + USED_OFF - base));
    dt_u64p(&d, "rx-buf-va", virt_base + (rxbuf_pa - base));
    dt_u64p(&d, "rx-buf-pa", rxbuf_pa);
    dt_u64p(&d, "rx-notify-pa", notify_rx_abs);
    // defaults
    dt_node(&d, 2, 0);
    dt_str(&d, "name", "defaults");
    dt_u32p(&d, "serial-device", 1);
    return (UINT32)d.off;
}

struct loaded_kernel { UINT64 entry; UINT64 virt_base; UINT64 phys_base; UINT64 phys_end; };

static int load_macho(const UINT8 *image, UINTN size, UINT64 kernel_phys_header, struct loaded_kernel *out)
{
    if (size < 32 || rd32(image, 0) != 0xfeedfacf || rd32(image, 4) != 0x0100000c || rd32(image, 12) != 2) return 0;
    UINT32 ncmds = rd32(image, 16), sizeofcmds = rd32(image, 20);
    if (32 + sizeofcmds > size) return 0;
    UINT64 image_vm_base = 0, entry_vm = 0;
    UINTN coff = 32;
    for (UINT32 i = 0; i < ncmds; i++) {
        UINT32 cmd = rd32(image, coff), cmdsize = rd32(image, coff + 4);
        if (cmdsize < 8 || (cmdsize & 7) || coff + cmdsize > 32 + sizeofcmds) return 0;
        if (cmd == 0x19 && cmdsize >= 72) {
            UINT64 vmaddr = rd64(image, coff + 24), fileoff = rd64(image, coff + 40), filesize = rd64(image, coff + 48);
            if (fileoff == 0 && filesize != 0) image_vm_base = vmaddr;
        } else if (cmd == 0x5 && cmdsize >= 288) {
            entry_vm = rd64(image, coff + 272);
        }
        coff += cmdsize;
    }
    if (!image_vm_base || entry_vm < image_vm_base) return 0;
    UINT64 phys_end = kernel_phys_header;
    coff = 32;
    for (UINT32 i = 0; i < ncmds; i++) {
        UINT32 cmd = rd32(image, coff), cmdsize = rd32(image, coff + 4);
        if (cmd == 0x19) {
            UINT64 vmaddr = rd64(image, coff + 24), vmsize = rd64(image, coff + 32);
            UINT64 fileoff = rd64(image, coff + 40), filesize = rd64(image, coff + 48);
            if (vmsize && fileoff + filesize <= size) {
                UINT64 dst = kernel_phys_header + (vmaddr - image_vm_base);
                copy_mem((void *)(UINTN)dst, image + fileoff, filesize);
                if (vmsize > filesize) zero_mem((void *)(UINTN)(dst + filesize), vmsize - filesize);
                if (dst + vmsize > phys_end) phys_end = dst + vmsize;
            }
        }
        coff += cmdsize;
    }
    out->entry = kernel_phys_header + (entry_vm - image_vm_base);
    out->virt_base = image_vm_base - 0x4000;
    out->phys_base = kernel_phys_header - 0x4000;
    out->phys_end = phys_end;
    return 1;
}

static UINT64 va_to_pa(UINT64 va)
{
    UINT64 par;
    __asm__ volatile("at s1e1r, %0" :: "r"(va) : "memory");
    __asm__ volatile("isb" ::: "memory");
    __asm__ volatile("mrs %0, par_el1" : "=r"(par));
    if (par & 1ULL) return 0xffffffffffffffffULL;
    return (par & 0x0000fffffffff000ULL) | (va & 0xfffULL);
}
static void clean_range(UINT64 start, UINT64 end)
{
    start &= ~63ULL;
    for (UINT64 a = start; a < end; a += 64) __asm__ volatile("dc civac, %0" :: "r"(a) : "memory");
    __asm__ volatile("dsb sy" ::: "memory");
}




__attribute__((noreturn)) static void jump_to_kernel(UINT64 entry, UINT64 boot_args, UINT64 early)
{
    register UINT64 a0 __asm__("x0") = boot_args;
    register UINT64 a1 __asm__("x1") = early;
    register UINT64 a2 __asm__("x16") = entry;
    __asm__ volatile(
        "msr daifset, #0xf\n"
        "mov x9, %2\n"
        "mov x10, %0\n"
        "mov x11, %1\n"
        "mrs x17, sctlr_el1\n"
        "bic x17, x17, #0x1\n"
        "bic x17, x17, #0x4\n"
        "bic x17, x17, #0x1000\n"
        "msr sctlr_el1, x17\n"
        "isb\n"
        "ic iallu\n"
        "tlbi vmalle1\n"
        "dsb sy\n"
        "isb\n"
        "mov x0, x10\n"
        "mov x1, x11\n"
        "br x9\n"
        :: "r"(a0), "r"(a1), "r"(a2) : "x9", "x10", "x11", "x17", "memory");
    for (;;) { }
}

EFI_STATUS efi_main(EFI_HANDLE ImageHandle, EFI_SYSTEM_TABLE *SystemTable)
{
    g_st = SystemTable;
    EFI_BOOT_SERVICES_PREFIX *bs = SystemTable->BootServices;
    EFI_HANDLE_PROTOCOL handle_proto = (EFI_HANDLE_PROTOCOL)bs->svc[16];
    EFI_ALLOCATE_PAGES alloc_pages = (EFI_ALLOCATE_PAGES)bs->svc[2];
    EFI_GET_MEMORY_MAP get_mmap = (EFI_GET_MEMORY_MAP)bs->svc[4];
    EFI_EXIT_BOOT_SERVICES exit_bs = (EFI_EXIT_BOOT_SERVICES)bs->svc[26];

    logmsg("loader start\n");
    // 1. Locate the ESP and read KERNEL.MACHO.
    EFI_LOADED_IMAGE_PREFIX *li = 0;
    if (handle_proto(ImageHandle, &loaded_image_guid, (void **)&li) != 0 || !li) { logmsg("fail li\n"); return 1; }
    logmsg("li ok\n"); loghex((UINT64)li->DeviceHandle);
    void *sfs_if = 0;
    if (handle_proto(li->DeviceHandle, &sfs_guid, &sfs_if) != 0 || !sfs_if) { logmsg("fail sfs\n"); return 2; }
    logmsg("sfs ok\n");
    EFI_SIMPLE_FILE_SYSTEM_PREFIX *sfs = (EFI_SIMPLE_FILE_SYSTEM_PREFIX *)sfs_if;
    EFI_FILE_PROTOCOL_PREFIX *root = 0;
    if (sfs->OpenVolume(sfs, (void **)&root) != 0 || !root) { logmsg("fail openvolume\n"); return 3; }
    logmsg("root ok\n");
    EFI_FILE_PROTOCOL_PREFIX *kf = 0;
    static const CHAR16 kpath[] = L"\\EFI\\BOOT\\KERNEL.MACHO";
    if (root->Open(root, (void **)&kf, (CHAR16 *)kpath, 1, 0) != 0 || !kf) { logmsg("fail open file\n"); return 4; }
    logmsg("file open\n");

    EFI_PHYSICAL_ADDRESS src = 0;
    if (alloc_pages(0, 2, 4096, &src) != 0 || !src) { logmsg("fail alloc src\n"); return 5; } // 16 MiB
    logmsg("src alloc\n");
    UINTN ksize = 16 * 1024 * 1024;
    if (kf->Read(kf, &ksize, (void *)(UINTN)src) != 0) { logmsg("fail read\n"); return 6; }
    logmsg("read ok\n"); loghex(ksize);
    kf->Close(kf);

    // 2. Reserve an 80 MiB destination window so the 16 MiB-aligned base
    // still has 64 MiB of usable space for kernel + root ramdisk.
    EFI_PHYSICAL_ADDRESS dest = 0;
    if (alloc_pages(0, 1, 20480, &dest) != 0 || !dest) { logmsg("fail alloc dest\n"); return 7; }
    logmsg("dest alloc\n"); loghex(dest);
    UINT64 base = ((UINT64)dest + 0xffffffULL) & ~0xffffffULL;
    UINT64 ram_end = 0x70000000ULL + 512ULL * 1024 * 1024;
    // Optional ramdisk root image (HFS+) copied into the identity window.
    UINT64 root_pa = base + 0x2000000ULL;
    UINTN root_len = 0;
    {
        EFI_FILE_PROTOCOL_PREFIX *rf = 0;
        static const CHAR16 rpath[] = L"\\EFI\\BOOT\\ROOT.HFS";
        if (root->Open(root, (void **)&rf, (CHAR16 *)rpath, 1, 0) == 0 && rf) {
            UINTN rsize = 32 * 1024 * 1024;
            if (rf->Read(rf, &rsize, (void *)(UINTN)root_pa) == 0) {
                root_len = rsize;
                logmsg("root image "); loghex(root_len);
            } else { logmsg("fail root read\n"); }
            rf->Close(rf);
        } else {
            logmsg("no root image\n");
        }
    }
    root->Close(root);

    // 3. Prepare prearmed virtio-console state inside the destination window.
    UINT64 boot_args_pa = base + 0x1000000ULL;
    UINT64 early_pa = base + 0x1010000ULL;
    UINT64 ring_pa = base + 0x1020000ULL;
    UINT64 rx_ring_pa = ring_pa + 0x800ULL;
    UINT64 log_pa = base + 0x1030000ULL;
    UINT64 mark_pa = base + 0x1030100ULL;
    UINT64 txbuf_pa = base + 0x1030300ULL;
    UINT64 rxbuf_pa = base + 0x1031000ULL;
    UINT64 dt_pa = base + 0x1040000ULL;
    UINT8 *log = (UINT8 *)(UINTN)log_pa;
    UINT8 *mark = (UINT8 *)(UINTN)mark_pa;
    const char lmsg[] = "LOADER: entering XNU kernel\r\n";
    const char mmsg[] = "?NU-EARLY-BOUNDARY-OK\r\n";
    for (unsigned i = 0; i < sizeof(lmsg) - 1; i++) log[i] = (UINT8)lmsg[i];
    for (unsigned i = 0; i < sizeof(mmsg) - 1; i++) mark[i] = (UINT8)mmsg[i];
    zero_mem((void *)(UINTN)ring_pa, 4096);
    zero_mem((void *)(UINTN)txbuf_pa, 64);
    zero_mem((void *)(UINTN)rxbuf_pa, 1024);

    ConsoleDev dev; zero_mem(&dev, sizeof(dev));
    UINT64 notify = 0;
    UINT64 notify_rx = 0;
    if (!find_console(&dev)) { logmsg("fail find console\n"); return 8; }
    logmsg("console found\n");
    if (!console_init(&dev, ring_pa, log_pa, mark_pa, rx_ring_pa, rxbuf_pa, &notify, &notify_rx)) { logmsg("fail console init\n"); return 9; }
    logmsg("console init\n"); loghex(notify);
    UINT32 bar_lo = 0, bar_hi = 0;
    pci_read32(dev.io, 0x10, &bar_lo);
    if ((bar_lo & 0x6) == 0x4) pci_read32(dev.io, 0x14, &bar_hi);
    UINT64 bar0 = ((UINT64)bar_hi << 32) | (bar_lo & ~0xfULL);
    UINT64 notify_abs = bar0 + notify;
    UINT64 notify_rx_abs = bar0 + notify_rx;
    logmsg("bar0 "); loghex(bar0); logmsg("notify_abs "); loghex(notify_abs);
    loader_console_send(&dev, ring_pa, notify, 1);
    logmsg("loader tx done\n");
    UINT64 early[3] = { mark_pa, ring_pa + 256, notify_abs };
    wr64((void *)(UINTN)early_pa, 0, early[0]);
    wr64((void *)(UINTN)early_pa, 8, early[1]);
    wr64((void *)(UINTN)early_pa, 16, early[2]);

    // 4. Load the Mach-O kernel.
    struct loaded_kernel k;
    if (!load_macho((const UINT8 *)(UINTN)src, ksize, base + 0x4000ULL, &k)) { logmsg("fail load macho\n"); return 10; }
    logmsg("macho loaded\n"); loghex(k.entry); loghex(k.virt_base); loghex(k.phys_end);

    // 5. Build boot_args (v2, 1152 bytes).
    UINT8 *ba = (UINT8 *)(UINTN)boot_args_pa;
    zero_mem(ba, 1152);
    wr16(ba, 0, 2); wr16(ba, 2, 2);
    wr64(ba, 8, k.virt_base);
    wr64(ba, 16, k.phys_base);
    wr64(ba, 24, ram_end - k.phys_base);
    UINT64 top_kernel_data = base + 0x1100000ULL;
    if (root_len && root_pa + root_len > top_kernel_data) top_kernel_data = root_pa + root_len;
    wr64(ba, 32, top_kernel_data);
    UINT32 dt_len = build_dt(dt_pa, base, k.virt_base, ring_pa, ring_pa + 256,
        ring_pa + USED_OFF, txbuf_pa, notify_abs, root_pa, (UINT64)root_len,
        rx_ring_pa, rxbuf_pa, notify_rx_abs);
    wr64(ba, 96, k.virt_base + (dt_pa - base));
    wr32(ba, 104, dt_len);
    logmsg("dt built "); loghex(dt_len);
    const char cmd[] = "debug=0x8 serial=3 -noprogress rd=md0";
    for (unsigned i = 0; i < sizeof(cmd); i++) ba[108 + i] = (UINT8)cmd[i];
    wr64(ba, 1144, ram_end - k.phys_base);

    // 6. Exit Boot Services and verify success before touching anything else.
    UINTN mmap_size = sizeof(g_mmap), map_key = 0, desc_size = 0;
    UINT32 desc_ver = 0;
    logmsg("bootargs built\n");
    logmsg("loader image "); loghex((UINT64)li->ImageBase); loghex((UINT64)li->ImageSize);
    logmsg("va efi_main "); loghex((UINT64)(UINTN)&efi_main); logmsg("pa "); loghex(va_to_pa((UINT64)(UINTN)&efi_main));
    logmsg("va kernel_entry "); loghex(k.entry); logmsg("pa "); loghex(va_to_pa(k.entry));
    logmsg("va stub "); loghex(base + 0x1040000ULL); logmsg("pa "); loghex(va_to_pa(base + 0x1040000ULL));
    if (get_mmap(&mmap_size, g_mmap, &map_key, &desc_size, &desc_ver) != 0) { logmsg("fail mmap\n"); return 11; }
    logmsg("mmap ok\n");
    if (exit_bs(ImageHandle, map_key) != 0) { logmsg("fail exit bs\n"); return 12; }
    logmsg("exit bs ok\n");
    clean_range((UINT64)li->ImageBase, (UINT64)li->ImageBase + li->ImageSize);
    clean_range(base + 0x4000ULL, k.phys_end);
    clean_range(base + 0x1000000ULL, base + 0x1060000ULL);
    if (root_len) clean_range(root_pa, root_pa + root_len);
    __asm__ volatile("dsb sy\nic iallu\nisb" ::: "memory");
    jump_to_kernel(k.entry, boot_args_pa, early_pa);
    for (;;) { }
}
