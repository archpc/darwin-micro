// Minimal UEFI application probe for VZGenericPlatform/VZEFIBootLoader.
// Writes an EFI variable (stored in the host-provided variable store) so the
// host can verify the EFI payload actually executed, even though VZ has no
// PL011 UART for early console output.

typedef unsigned long long UINT64;
typedef unsigned int UINT32;
typedef unsigned short CHAR16;
typedef unsigned long long UINTN;
typedef unsigned char UINT8;
typedef void *EFI_HANDLE;
typedef UINT64 EFI_STATUS;

typedef struct {
    UINT64 Signature;
    UINT32 Revision;
    UINT32 HeaderSize;
    UINT32 CRC32;
    UINT32 Reserved;
} EFI_TABLE_HEADER;

typedef struct {
    UINT32 Data1;
    unsigned short Data2;
    unsigned short Data3;
    UINT8 Data4[8];
} EFI_GUID;

typedef struct _EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL;
struct _EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL {
    void *Reset;
    EFI_STATUS (*OutputString)(EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL *This, CHAR16 *String);
    void *TestString;
    void *QueryMode;
    void *SetMode;
    void *SetAttribute;
    void *ClearScreen;
    void *SetCursorPosition;
    void *EnableCursor;
    void *Mode;
};

// Prefix of EFI_RUNTIME_SERVICES. SetVariable is at pointer index 8 after the
// table header (GetTime, SetTime, GetWakeupTime, SetWakeupTime,
// SetVirtualAddressMap, ConvertPointer, GetVariable, GetNextVariableName,
// SetVariable).
typedef EFI_STATUS (*EFI_SET_VARIABLE)(CHAR16 *VariableName, EFI_GUID *VendorGuid,
    UINT32 Attributes, UINTN DataSize, void *Data);
typedef struct {
    EFI_TABLE_HEADER Hdr;
    void *GetTime;
    void *SetTime;
    void *GetWakeupTime;
    void *SetWakeupTime;
    void *SetVirtualAddressMap;
    void *ConvertPointer;
    void *GetVariable;
    void *GetNextVariableName;
    EFI_SET_VARIABLE SetVariable;
} EFI_RUNTIME_SERVICES_PREFIX;

typedef struct {
    EFI_TABLE_HEADER Hdr;
    CHAR16 *FirmwareVendor;
    UINT32 FirmwareRevision;
    EFI_HANDLE ConsoleInHandle;
    void *ConIn;
    EFI_HANDLE ConsoleOutHandle;
    EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL *ConOut;
    EFI_HANDLE StandardErrorHandle;
    EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL *StdErr;
    EFI_RUNTIME_SERVICES_PREFIX *RuntimeServices;
    void *BootServices;
} EFI_SYSTEM_TABLE;

static const CHAR16 banner[] = L"DARWIN-MU-EFI-PROBE: hello from efi_main\r\n";
static const CHAR16 var_name[] = L"DarwinMuProbe";
static const char var_value[] = "DARWIN-MU-EFI-PROBE-OK";

// {7d3b1f2a-3c4d-4e5f-9a6b-7c8d9e0f1a2b}
static EFI_GUID probe_guid = {
    0x7d3b1f2a, 0x3c4d, 0x4e5f, {0x9a, 0x6b, 0x7c, 0x8d, 0x9e, 0x0f, 0x1a, 0x2b}
};

EFI_STATUS efi_main(EFI_HANDLE ImageHandle, EFI_SYSTEM_TABLE *SystemTable)
{
    (void)ImageHandle;
    if (!SystemTable) return 1;
    if (SystemTable->ConOut && SystemTable->ConOut->OutputString) {
        SystemTable->ConOut->OutputString(SystemTable->ConOut, (CHAR16 *)banner);
    }
    if (SystemTable->RuntimeServices && SystemTable->RuntimeServices->SetVariable) {
        // EFI_VARIABLE_NON_VOLATILE | EFI_VARIABLE_BOOTSERVICE_ACCESS |
        // EFI_VARIABLE_RUNTIME_ACCESS = 0x7
        return SystemTable->RuntimeServices->SetVariable(
            (CHAR16 *)var_name, &probe_guid, 0x7,
            (UINTN)(sizeof(var_value) - 1), (void *)var_value);
    }
    return 2;
}
