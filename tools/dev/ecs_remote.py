"""Run controlled PowerShell scripts over the dedicated new-ECS SSH config.

Do not put credentials in scripts/arguments. Read protected runtime files on
the target instead. SSH config and credentials remain outside version control.
"""
from __future__ import annotations
import argparse
import base64
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = Path.home() / '.ssh/config_busmind_windows_legacy'


def run_ps(script: str, timeout: int = 180) -> subprocess.CompletedProcess:
    # Keep the command line below Windows cmd.exe's length limit. The actual
    # script travels over encrypted SSH stdin, not in process arguments.
    wrapper = ("$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; "
               "[Console]::InputEncoding=[Text.Encoding]::UTF8; "
               "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
               "& ([ScriptBlock]::Create([Console]::In.ReadToEnd()))")
    encoded = base64.b64encode(wrapper.encode('utf-16le')).decode()
    return subprocess.run(['ssh', '-F', str(CONFIG), 'busmind-new-ecs', 'powershell.exe',
                           '-NoLogo', '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
                          input=script.encode('utf-8'), cwd=ROOT, capture_output=True, timeout=timeout)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('script', type=Path)
    parser.add_argument('--timeout', type=int, default=180)
    args = parser.parse_args()
    result = run_ps(args.script.read_text(encoding='utf-8-sig'), args.timeout)
    print(result.stdout.decode('utf-8-sig', errors='replace'))
    if result.returncode:
        # Avoid echoing remote exceptions that might contain query arguments.
        print(f'remote_exit_code: {result.returncode}; stderr withheld')
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
