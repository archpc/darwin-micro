#!/usr/bin/env python3
"""Validate deterministic GPT/FAT16 ESP image geometry, CRCs, backup GPT, and payloads.

Usage: validate-image.py IMAGE [--efi EFI] [--kernel KERNEL] [--hfs HFS]
Prints a JSON report; exit 0 only when all checks pass.
"""
import argparse
import hashlib
import json
import pathlib
import struct
import sys
import zlib

ESP_TYPE_GUID = bytes.fromhex("28732ac11ff8d211ba4b00a0c93ec93b")
IMAGE_BYTES = 64_000_000
SECTOR = 512


def crc32(data):
    return zlib.crc32(data) & 0xFFFFFFFF


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('image')
    ap.add_argument('--efi')
    ap.add_argument('--kernel')
    ap.add_argument('--hfs')
    args = ap.parse_args()
    data = pathlib.Path(args.image).read_bytes()
    checks = []
    problems = []

    def check(name, cond, detail=''):
        checks.append({'check': name, 'pass': bool(cond), 'detail': str(detail)})
        if not cond:
            problems.append(name + (f': {detail}' if detail else ''))

    check('image_size', len(data) == IMAGE_BYTES, f'{len(data)} bytes')
    total_sectors = len(data) // SECTOR
    check('total_sectors', total_sectors == 125000, total_sectors)

    # Protective MBR.
    mbr = data[0:512]
    check('mbr_signature', mbr[510:512] == b'\x55\xaa', mbr[510:512].hex())
    pe = mbr[446:462]
    check('mbr_protective_type', pe[4] == 0xEE, hex(pe[4]))
    mbr_start = struct.unpack_from('<I', pe, 8)[0]
    mbr_sectors = struct.unpack_from('<I', pe, 12)[0]
    check('mbr_protective_start', mbr_start == 1, mbr_start)
    check('mbr_protective_size', mbr_sectors == total_sectors - 1, mbr_sectors)
    check('mbr_boot_flag', pe[0] == 0, pe[0])
    check('mbr_chs', pe[1:4] == bytes.fromhex('feffff') and pe[5:8] == bytes.fromhex('feffff'),
          pe[1:4].hex() + '/' + pe[5:8].hex())

    def parse_hdr(lba):
        off = lba * SECTOR
        h = data[off:off + 92]
        d = {
            'lba': lba,
            'signature': h[0:8].decode('latin1'),
            'revision': struct.unpack_from('<I', h, 8)[0],
            'header_size': struct.unpack_from('<I', h, 12)[0],
            'header_crc_stored': struct.unpack_from('<I', h, 16)[0],
            'header_crc_calc': crc32(h[:92][:16] + b'\0\0\0\0' + h[:92][20:]),
            'reserved': struct.unpack_from('<I', h, 20)[0],
            'my_lba': struct.unpack_from('<Q', h, 24)[0],
            'alt_lba': struct.unpack_from('<Q', h, 32)[0],
            'first_usable': struct.unpack_from('<Q', h, 40)[0],
            'last_usable': struct.unpack_from('<Q', h, 48)[0],
            'disk_guid': h[56:72].hex(),
            'entries_lba': struct.unpack_from('<Q', h, 72)[0],
            'num_entries': struct.unpack_from('<I', h, 80)[0],
            'entry_size': struct.unpack_from('<I', h, 84)[0],
            'entries_crc_stored': struct.unpack_from('<I', h, 88)[0],
        }
        arr = data[d['entries_lba'] * SECTOR:d['entries_lba'] * SECTOR +
                   d['num_entries'] * d['entry_size']]
        d['entries_crc_calc'] = crc32(arr)
        d['entries'] = arr
        return d

    primary = parse_hdr(1)
    backup = parse_hdr(total_sectors - 1)
    check('primary_signature', primary['signature'] == 'EFI PART', primary['signature'])
    check('backup_signature', backup['signature'] == 'EFI PART', backup['signature'])
    check('primary_revision', primary['revision'] == 0x00010000, hex(primary['revision']))
    check('primary_header_size', primary['header_size'] == 92, primary['header_size'])
    check('primary_my_lba', primary['my_lba'] == 1, primary['my_lba'])
    check('primary_alt_lba', primary['alt_lba'] == total_sectors - 1, primary['alt_lba'])
    check('backup_my_lba', backup['my_lba'] == total_sectors - 1, backup['my_lba'])
    check('backup_alt_lba', backup['alt_lba'] == 1, backup['alt_lba'])
    check('primary_first_usable', primary['first_usable'] == 34, primary['first_usable'])
    check('primary_last_usable', primary['last_usable'] == 124966, primary['last_usable'])
    check('backup_first_usable', backup['first_usable'] == 34, backup['first_usable'])
    check('backup_last_usable', backup['last_usable'] == 124966, backup['last_usable'])
    check('primary_entries_lba', primary['entries_lba'] == 2, primary['entries_lba'])
    check('backup_entries_lba', backup['entries_lba'] == 124967, backup['entries_lba'])
    check('primary_header_crc', primary['header_crc_stored'] == primary['header_crc_calc'],
          f"{primary['header_crc_stored']:08x}/{primary['header_crc_calc']:08x}")
    check('backup_header_crc', backup['header_crc_stored'] == backup['header_crc_calc'],
          f"{backup['header_crc_stored']:08x}/{backup['header_crc_calc']:08x}")
    check('primary_entries_crc', primary['entries_crc_stored'] == primary['entries_crc_calc'],
          f"{primary['entries_crc_stored']:08x}/{primary['entries_crc_calc']:08x}")
    check('backup_entries_crc', backup['entries_crc_stored'] == backup['entries_crc_calc'],
          f"{backup['entries_crc_stored']:08x}/{backup['entries_crc_calc']:08x}")
    check('disk_guid_primary_backup_equal', primary['disk_guid'] == backup['disk_guid'],
          primary['disk_guid'])
    check('entries_array_primary_backup_equal', primary['entries'] == backup['entries'],
          f"{len(primary['entries'])} bytes")
    check('num_entries', primary['num_entries'] == 128, primary['num_entries'])
    check('entry_size', primary['entry_size'] == 128, primary['entry_size'])

    # Partition entries.
    entries0 = primary['entries'][0:128]
    check('part0_type_esp_primary', entries0[0:16] == ESP_TYPE_GUID, entries0[0:16].hex())
    check('part0_type_esp_backup', backup['entries'][0:16] == ESP_TYPE_GUID,
          backup['entries'][0:16].hex())
    check('part0_unique_guid_equal', entries0[16:32] == backup['entries'][16:32],
          entries0[16:32].hex())
    part_start, part_last = struct.unpack_from('<QQ', entries0, 32)
    attrs = struct.unpack_from('<Q', entries0, 48)[0]
    check('part0_start_lba', part_start == 40, part_start)
    check('part0_last_lba', part_last == 124959, part_last)
    check('part0_attributes', attrs == 0, attrs)
    check('part0_name_empty', entries0[56:128] == b'\0' * 72, entries0[56:128].hex())
    check('part1_127_empty_primary', primary['entries'][128:] == b'\0' * (127 * 128))
    check('part1_127_empty_backup', backup['entries'][128:] == b'\0' * (127 * 128))
    # primary/backup headers agree on geometry/GUID fields.
    for field in ('revision', 'header_size', 'first_usable', 'last_usable', 'disk_guid',
                  'num_entries', 'entry_size'):
        check(f'header_{field}_primary_backup_equal', primary[field] == backup[field])
    ph = data[512:512 + 92]
    bh = data[(total_sectors - 1) * 512:(total_sectors - 1) * 512 + 92]
    # Header fields identical except CRC (16:20), MyLBA (24:32), AltLBA (32:40),
    # and EntriesLBA (72:80).
    check('backup_header_identical_except_crc_and_lbas',
          ph[:16] + ph[20:24] + ph[40:56] + ph[80:92] ==
          bh[:16] + bh[20:24] + bh[40:56] + bh[80:92])

    # FAT16 partition at LBA 40.
    part_off = part_start * SECTOR
    part_len = (part_last - part_start + 1) * SECTOR
    fat = data[part_off:part_off + part_len]
    check('partition_size', len(fat) == 124920 * SECTOR, len(fat))
    bs = fat[0:512]
    check('fat_jump', bs[0:3] == bytes.fromhex('eb3c90'), bs[0:3].hex())
    check('fat_oem', bs[3:11] == b'BSD  4.4', bs[3:11])
    bps, spc, reserved, nfats, root_entries = struct.unpack_from('<HBHBH', bs, 11)
    total16 = struct.unpack_from('<H', bs, 19)[0]
    media = bs[21]
    fatsz = struct.unpack_from('<H', bs, 22)[0]
    spt, heads = struct.unpack_from('<HH', bs, 24)
    hidden, total32 = struct.unpack_from('<II', bs, 28)
    check('fat_bps', bps == 512, bps)
    check('fat_spc', spc == 4, spc)
    check('fat_reserved', reserved == 1, reserved)
    check('fat_nfats', nfats == 2, nfats)
    check('fat_root_entries', root_entries == 512, root_entries)
    check('fat_total16', total16 == 0, total16)
    check('fat_media', media == 0xF0, hex(media))
    check('fat_fatsz', fatsz == 122, fatsz)
    check('fat_spt_heads', (spt, heads) == (32, 16), (spt, heads))
    check('fat_hidden_total32', (hidden, total32) == (0, 124920), (hidden, total32))
    check('fat_ext_signature', bs[38] == 0x29, hex(bs[38]))
    check('fat_serial', f"{struct.unpack_from('<I', bs, 39)[0]:08x}" == '80286eec',
          f"{struct.unpack_from('<I', bs, 39)[0]:08x}")
    check('fat_label', bs[43:54] == b'EFI        ', bs[43:54])
    check('fat_fstype', bs[54:62] == b'FAT16   ', bs[54:62])
    check('fat_boot_signature', bs[510:512] == b'\x55\xaa', bs[510:512].hex())

    root_secs = (root_entries * 32 + bps - 1) // bps
    data_start_sec = reserved + nfats * fatsz + root_secs
    cluster_size = spc * bps
    cluster_count = (part_len // bps - data_start_sec) // spc
    check('fat_cluster_count_fat16', 4085 <= cluster_count <= 65525, cluster_count)
    check('fat_cluster_count', cluster_count == 31160, cluster_count)
    check('fat_data_start_sec', data_start_sec == 277, data_start_sec)
    fat1 = fat[reserved * bps:(reserved + fatsz) * bps]
    fat2 = fat[(reserved + fatsz) * bps:(reserved + 2 * fatsz) * bps]
    check('fat_copies_equal', fat1 == fat2)
    fat_entries = struct.unpack_from(f'<{cluster_count + 2}H', fat1, 0)
    check('fat_entry0', fat_entries[0] == 0xFFF0, hex(fat_entries[0]))
    check('fat_entry1', fat_entries[1] == 0xFFFF, hex(fat_entries[1]))
    # Expected allocation: EFI dir 2, BOOT dir 3, files from 4.
    check('fat_efi_dir_chain', fat_entries[2] == 0xFFFF, hex(fat_entries[2]))
    check('fat_boot_dir_chain', fat_entries[3] == 0xFFFF, hex(fat_entries[3]))

    def cluster_off(c):
        return (data_start_sec + (c - 2) * spc) * bps

    def dir_entries(off, length):
        out = []
        for i in range(0, length, 32):
            e = fat[off + i:off + i + 32]
            if len(e) < 32 or e[0] == 0:
                break
            out.append(e)
        return out

    def decode_name(e):
        if e[11] == 0x0F:
            return None
        n = e[0:8].rstrip(b' ').decode('latin1')
        ext = e[8:11].rstrip(b' ').decode('latin1')
        return n + ('.' + ext if ext else '')

    def lfn_checksum(short11):
        s = 0
        for c in short11:
            s = (((s & 1) << 7) + (s >> 1) + c) & 0xFF
        return s

    def find_files(dir_off, length):
        result = {}
        lfn_parts = {}
        lfn_checksum_seen = None
        for e in dir_entries(dir_off, length):
            if e[0] == 0xE5:
                problems.append('deleted entry present')
            if e[11] == 0x0F:
                seq = e[0] & 0x1F
                if e[0] & 0x40:
                    lfn_parts = {}
                chars = e[1:11] + e[14:26] + e[28:32]
                lfn_parts[seq] = chars.decode('utf-16-le', 'replace')
                lfn_checksum_seen = e[13]
                continue
            if e[11] & 0x08:
                lfn_parts = {}
                continue
            short = decode_name(e)
            long_name = None
            if lfn_parts and lfn_checksum_seen == lfn_checksum(e[0:11]):
                long_name = ''.join(lfn_parts[i] for i in sorted(lfn_parts))
                long_name = long_name.split('\x00')[0].rstrip('\uffff')
            name = long_name or short
            lfn_parts = {}
            lfn_checksum_seen = None
            if name in ('.', '..'):
                continue
            if e[11] & 0x10:
                clus = struct.unpack_from('<H', e, 26)[0]
                result[name + '/'] = (clus, 0)
            else:
                clus = struct.unpack_from('<H', e, 26)[0]
                size = struct.unpack_from('<I', e, 28)[0]
                result[name] = (clus, size)
        return result

    root_off = (reserved + nfats * fatsz) * bps
    root = find_files(root_off, root_entries * 32)
    check('root_entries', root == {'EFI/': (2, 0)}, root)

    efi_off = cluster_off(2)
    efi = find_files(efi_off, cluster_size)
    check('efi_entries', efi == {'BOOT/': (3, 0)}, efi)
    boot_off = cluster_off(3)
    boot = find_files(boot_off, cluster_size)
    check('boot_names', set(boot) == {'BOOTAA64.EFI', 'KERNEL.MACHO', 'ROOT.HFS'},
          sorted(boot))

    # Extract payload chains and verify hashes.
    payloads = {}
    for name in ('BOOTAA64.EFI', 'KERNEL.MACHO', 'ROOT.HFS'):
        if name not in boot:
            continue
        start, size = boot[name]
        c = start
        chunks = []
        seen = set()
        while 2 <= c < 0xFFF8 and c not in seen:
            seen.add(c)
            chunks.append(fat[cluster_off(c):cluster_off(c) + cluster_size])
            nxt = fat_entries[c]
            if nxt >= 0xFFF8:
                break
            c = nxt
        blob = b''.join(chunks)[:size]
        payloads[name] = {'cluster': start, 'size': size, 'sha256': sha256(blob),
                          'clusters': len(chunks)}
        check(f'payload_{name}_size', len(blob) == size, len(blob))
        used_end = max(seen)
        check(f'payload_{name}_chain_fits', used_end < cluster_count + 2, used_end)

    expected = {}
    if args.efi:
        expected['BOOTAA64.EFI'] = pathlib.Path(args.efi).read_bytes()
    if args.kernel:
        expected['KERNEL.MACHO'] = pathlib.Path(args.kernel).read_bytes()
    if args.hfs:
        expected['ROOT.HFS'] = pathlib.Path(args.hfs).read_bytes()
    for name, exp in expected.items():
        got = payloads.get(name)
        check(f'payload_{name}_matches_input',
              got is not None and got['sha256'] == sha256(exp),
              (got['sha256'] if got else None))

    # Reconstruct payload hashes from FAT directly for report.
    report = {
        'image': str(args.image),
        'image_bytes': len(data),
        'image_sha256': sha256(data),
        'total_sectors': total_sectors,
        'protective_mbr': {'start_lba': mbr_start, 'sectors': mbr_sectors, 'type': '0xEE'},
        'primary_gpt': {k: v for k, v in primary.items() if k != 'entries'},
        'backup_gpt': {k: v for k, v in backup.items() if k != 'entries'},
        'partition0': {
            'type_guid': entries0[0:16].hex(),
            'unique_guid': entries0[16:32].hex(),
            'start_lba': part_start,
            'last_lba': part_last,
            'attributes': attrs,
            'name_empty': entries0[56:128] == b'\0' * 72,
            'primary_backup_entries_equal': primary['entries'] == backup['entries'],
        },
        'fat': {
            'bps': bps, 'spc': spc, 'reserved': reserved, 'nfats': nfats,
            'root_entries': root_entries, 'fatsz': fatsz, 'spt': spt, 'heads': heads,
            'hidden': hidden, 'total_sectors': total32,
            'serial': f"{struct.unpack_from('<I', bs, 39)[0]:08x}",
            'label': bs[43:54].decode('ascii'),
            'fs_type': bs[54:62].decode('ascii'),
            'data_start_sec': data_start_sec, 'cluster_size': cluster_size,
            'cluster_count': cluster_count,
            'fat_copies_equal': fat1 == fat2,
        },
        'payloads': payloads,
        'checks_total': len(checks),
        'checks_failed': len(problems),
        'problems': problems,
        'all_pass': not problems,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not problems else 1


if __name__ == '__main__':
    sys.exit(main())
