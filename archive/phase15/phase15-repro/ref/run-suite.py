#!/usr/bin/env python3
"""Run the Phase 0 baseline suite and timed boots against a deterministic image.

Every boot uses a fresh disposable copy of the image and of vars.bin (via run-vz.py).
Usage: run-suite.py --image ESP_IMG --outdir RAW_VZ --results SUITE_JSON --timed TIMED_JSON
"""
import argparse
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE / 'run-vz.py'

SUITE = [
    ('ls', '/bin/ls /usr/libexec', ['console-probe', 'pty-probe', 'session-test.sh']),
    ('console-probe', '/usr/libexec/console-probe', ['CONSOLE probe PASS']),
    ('pty-probe', '/usr/libexec/pty-probe', ['PTY PASS']),
    ('socket-probe', '/usr/libexec/socket-probe', ['SOCKETPAIR PASS', 'PATHNAME PASS']),
    ('rights-probe', '/usr/libexec/rights-probe', ['RIGHTS PASS']),
    ('select-probe', '/usr/libexec/select-probe', ['SEL2 PASS']),
    ('kevent-probe', '/usr/libexec/kevent-probe', ['KEV PASS']),
    ('ipc-probe', '/usr/libexec/ipc-probe', ['IPC PASS']),
    ('random-probe', '/usr/libexec/random-probe', ['RANDOM APIs PASS']),
    ('shell-commands-test', '/bin/sh /usr/libexec/shell-commands-test.sh',
     ['COMMANDS PASS: 15 standalone utilities']),
    ('session-test', '/bin/sh /usr/libexec/session-test.sh',
     ['SESSION workflow PASS']),
]


def run_one(image, name, outdir, cmd=None, boot_timeout=15, cmd_timeout=30):
    args = [sys.executable, str(RUN), '--image', image, '--name', name,
            '--outdir', outdir, '--boot-timeout', str(boot_timeout),
            '--cmd-timeout', str(cmd_timeout)]
    if cmd is not None:
        args += ['--cmd', cmd]
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f'run-vz failed for {name}: rc={p.returncode} {p.stderr}')
    return json.loads(p.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--image', required=True)
    ap.add_argument('--outdir', required=True)
    ap.add_argument('--results', required=True)
    ap.add_argument('--timed', required=True)
    ap.add_argument('--timed-count', type=int, default=5)
    args = ap.parse_args()

    suite_out = pathlib.Path(args.outdir) / 'suite'
    results = []
    for name, cmd, expect in SUITE:
        rec = run_one(args.image, name, str(suite_out), cmd=cmd)
        missing = [e for e in expect if e not in rec['output']]
        rec['expected_substrings'] = expect
        rec['missing_substrings'] = missing
        rec['pass'] = (rec['exit_code'] == 0 and rec['boot_reached_prompt']
                       and not missing)
        results.append(rec)
        print(f"suite {name}: rc={rec['exit_code']} boot={rec['seconds_to_prompt']:.4f}s "
              f"cmd={rec['seconds_command']:.4f}s pass={rec['pass']}")

    timed_out = pathlib.Path(args.outdir) / 'timed'
    timed = []
    for i in range(1, args.timed_count + 1):
        rec = run_one(args.image, f'timed{i}', str(timed_out))
        rec['pass'] = rec['boot_reached_prompt']
        timed.append(rec)
        print(f"timed{i}: boot={rec['seconds_to_prompt']:.4f}s pass={rec['pass']}")

    pathlib.Path(args.results).write_text(json.dumps({
        'image': args.image,
        'suite': results,
        'suite_all_pass': all(r['pass'] for r in results),
        'passed': sum(1 for r in results if r['pass']),
        'total': len(results),
    }, indent=2) + '\n')
    pathlib.Path(args.timed).write_text(json.dumps({
        'image': args.image,
        'samples_seconds': [r['seconds_to_prompt'] for r in timed],
        'runs': timed,
        'all_pass': all(r['pass'] for r in timed),
    }, indent=2) + '\n')


if __name__ == '__main__':
    main()
