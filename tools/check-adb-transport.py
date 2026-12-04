#!/usr/bin/env python3
"""Optional live byte-integrity check. No capture, TV files or settings changes."""
import argparse
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from media_pipeline import adb_stream_args


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--adb', default='adb')
    parser.add_argument('--device', required=True)
    parser.add_argument('--server-port', default='15037')
    args = parser.parse_args()
    expected = bytes(range(256))
    command = "printf '" + ''.join('\\%03o' % n for n in expected) + "'"
    result = subprocess.run(
        [args.adb, '-P', args.server_port, '-s', args.device,
         *adb_stream_args(), command],
        capture_output=True, timeout=10,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode or result.stdout != expected:
        raise SystemExit('FAIL: ADB did not preserve the 256-byte test payload.')
    print('PASS: platform-default media transport preserved all 256 bytes exactly.')


if __name__ == '__main__':
    main()
