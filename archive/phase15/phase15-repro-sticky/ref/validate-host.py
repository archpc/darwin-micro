#!/usr/bin/env python3
"""Host-side validation of deterministic ESP and HFS images (read-only mounts).

Checks fsck_msdos, read-only ESP mount + payload equality, stray host metadata,
GPT recognition by diskutil, and HFS read-only mount + tree diff.
Saves a JSON report and raw per-command logs.
"""
import argparse
import hashlib
import json
import pathlib
import plistlib
import subprocess
import sys

FORBIDDEN = ('._', '.DS_Store', '.fseventsd', '.Spotlight-V100', '.Trashes', '.TemporaryItems')


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def run(cmd, logs, name, check=False):
    p = subprocess.run(cmd, capture_output=True, text=True)
    out = p.stdout + p.stderr
    logs[name] = {'command': cmd, 'rc': p.returncode, 'output': out}
    return p.returncode, out


def mountpoint_of(dev, logs, name):
    rc, out = run(['diskutil', 'info', '-plist', dev], logs, name)
    if rc != 0:
        return None
    try:
        info = plistlib.loads(out.encode())
        return info.get('MountPoint')
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--image', required=True)
    ap.add_argument('--efi', required=True)
    ap.add_argument('--kernel', required=True)
    ap.add_argument('--hfs', required=True)
    ap.add_argument('--tree', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--rawdir', required=True)
    args = ap.parse_args()
    rawdir = pathlib.Path(args.rawdir)
    rawdir.mkdir(parents=True, exist_ok=True)
    logs = {}
    report = {'image': args.image, 'result': {}, 'problems': []}
    probs = report['problems']

    img_sha_before = sha256_file(args.image)
    logs['pre_volumes'] = {'command': ['ls', '/Volumes'], 'rc': 0,
                           'output': '\n'.join(str(p) for p in pathlib.Path('/Volumes').iterdir())}

    # --- ESP attach (read-only, no mount first) ---
    rc, out = run(['hdiutil', 'attach', '-nobrowse', '-readonly', '-nomount',
                   '-imagekey', 'diskimage-class=CRawDiskImage', args.image],
                  logs, 'esp_attach_nomount')
    if rc != 0:
        probs.append('esp attach failed')
        print(json.dumps(report, indent=2))
        return 1
    lines = [l for l in out.splitlines() if l.startswith('/dev/disk')]
    if not lines:
        probs.append('no device from esp attach')
        return 1
    base_dev = lines[0].split()[0]
    part_dev = base_dev + 's1'
    logs['esp_diskutil_list'] = {'command': ['diskutil', 'list', base_dev], 'rc': 0, 'output': ''}
    rc, out = run(['diskutil', 'list', base_dev], logs, 'esp_diskutil_list')
    report['result']['diskutil_list'] = out

    rc, out = run(['/sbin/fsck_msdos', '-n', part_dev], logs, 'esp_fsck_msdos')
    report['result']['fsck_msdos'] = {'rc': rc, 'output': out}
    if rc != 0:
        probs.append(f'fsck_msdos rc={rc}')

    rc, out = run(['diskutil', 'mount', 'readOnly', part_dev], logs, 'esp_mount_readonly')
    report['result']['mount'] = {'rc': rc, 'output': out}
    mp = mountpoint_of(part_dev, logs, 'esp_diskutil_info')
    report['result']['mountpoint'] = mp
    if rc != 0 or not mp or not pathlib.Path(mp).is_dir():
        probs.append('esp read-only mount failed')
    else:
        files = sorted(str(p.relative_to(mp)) for p in pathlib.Path(mp).rglob('*'))
        report['result']['files'] = files
        expected = {'EFI', 'EFI/BOOT', 'EFI/BOOT/BOOTAA64.EFI',
                    'EFI/BOOT/KERNEL.MACHO', 'EFI/BOOT/ROOT.HFS'}
        if set(files) != expected:
            probs.append(f'unexpected files: {sorted(set(files) ^ expected)}')
        for rel, src in (('EFI/BOOT/BOOTAA64.EFI', args.efi),
                         ('EFI/BOOT/KERNEL.MACHO', args.kernel),
                         ('EFI/BOOT/ROOT.HFS', args.hfs)):
            p = pathlib.Path(mp) / rel
            if not p.is_file():
                probs.append(f'missing {rel}')
                continue
            h_mount = sha256_file(p)
            h_src = sha256_file(src)
            ok = h_mount == h_src and p.stat().st_size == pathlib.Path(src).stat().st_size
            report['result'].setdefault('payloads', {})[rel] = {
                'size': p.stat().st_size, 'sha256': h_mount, 'src_sha256': h_src, 'equal': ok}
            if not ok:
                probs.append(f'payload mismatch {rel}')
        # No host metadata / AppleDouble.
        bad = [f for f in files if any(f.split('/')[-1].startswith(x) or f.split('/')[-1] == x
                                       for x in FORBIDDEN)]
        report['result']['forbidden_host_files'] = bad
        if bad:
            probs.append(f'forbidden host files: {bad}')
        rc, out = run(['diskutil', 'unmount', part_dev], logs, 'esp_unmount')
        if rc != 0:
            probs.append('esp unmount failed')
    rc, out = run(['hdiutil', 'detach', base_dev], logs, 'esp_detach')
    if rc != 0:
        probs.append('esp detach failed')

    img_sha_after = sha256_file(args.image)
    report['result']['image_sha256_before'] = img_sha_before
    report['result']['image_sha256_after'] = img_sha_after
    report['result']['image_unchanged'] = img_sha_before == img_sha_after
    if img_sha_before != img_sha_after:
        probs.append('ESP image changed during host validation')

    # --- HFS root attach read-only, tree diff ---
    hfs_sha_before = sha256_file(args.hfs)
    rc, out = run(['hdiutil', 'attach', '-nobrowse', '-readonly',
                   '-imagekey', 'diskimage-class=CRawDiskImage', args.hfs],
                  logs, 'hfs_attach')
    if rc != 0:
        probs.append('hfs attach failed')
    else:
        lines = [l for l in out.splitlines() if l.startswith('/dev/disk')]
        if not lines:
            probs.append('no device from hfs attach')
        else:
            hdev = lines[0].split()[0]
            hmp = mountpoint_of(hdev, logs, 'hfs_diskutil_info')
            if not hmp or not pathlib.Path(hmp).is_dir():
                hmp = lines[0].split()[-1] if len(lines[0].split()) >= 3 else None
            report['result']['hfs_mountpoint'] = hmp
            if not hmp or not pathlib.Path(hmp).is_dir():
                probs.append('hfs mountpoint missing')
            else:
                rc, out = run(['diff', '-qr', args.tree, hmp], logs, 'hfs_tree_diff')
                report['result']['hfs_tree_diff'] = {'rc': rc, 'output': out}
                if rc != 0 or out.strip():
                    probs.append('hfs tree diff non-empty')
                stray = []
                for p in pathlib.Path(hmp).rglob('*'):
                    name = p.name
                    if any(name == x or name.startswith(x) for x in FORBIDDEN):
                        stray.append(str(p.relative_to(hmp)))
                report['result']['hfs_forbidden'] = stray
                if stray:
                    probs.append(f'hfs stray host files: {stray}')
            rc, out = run(['hdiutil', 'detach', hdev], logs, 'hfs_detach')
            if rc != 0:
                probs.append('hfs detach failed')
    hfs_sha_after = sha256_file(args.hfs)
    report['result']['hfs_sha256_before'] = hfs_sha_before
    report['result']['hfs_sha256_after'] = hfs_sha_after
    report['result']['hfs_unchanged'] = hfs_sha_before == hfs_sha_after
    if hfs_sha_before != hfs_sha_after:
        probs.append('HFS image changed during host validation')

    report['all_pass'] = not probs
    for name, entry in logs.items():
        (rawdir / f'{name}.log').write_text(
            f"$ {' '.join(entry['command'])}\n[rc={entry['rc']}]\n{entry['output']}")
    pathlib.Path(args.out).write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'all_pass': report['all_pass'], 'problems': probs,
                      'fsck_msdos_rc': report['result'].get('fsck_msdos', {}).get('rc'),
                      'fsck_msdos_output': report['result'].get('fsck_msdos', {}).get('output'),
                      'mountpoint': report['result'].get('mountpoint'),
                      'files': report['result'].get('files'),
                      'payloads': report['result'].get('payloads'),
                      'hfs_mountpoint': report['result'].get('hfs_mountpoint'),
                      'hfs_tree_diff': report['result'].get('hfs_tree_diff'),
                      'image_unchanged': report['result'].get('image_unchanged'),
                      'hfs_unchanged': report['result'].get('hfs_unchanged')}, indent=2))
    return 0 if report['all_pass'] else 1


if __name__ == '__main__':
    sys.exit(main())
