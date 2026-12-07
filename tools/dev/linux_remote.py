"""Execute a reviewed bash script through the verified Linux SSH config."""
from __future__ import annotations
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def run_bash(script: str, timeout: int = 180) -> subprocess.CompletedProcess:
    return subprocess.run(['ssh', '-F', str(Path.home() / '.ssh/config_busmind'),
                           'busmind-linux-ecs', 'bash', '-se'], input=script.replace('\r\n','\n').encode(),
                          cwd=ROOT, capture_output=True, timeout=timeout)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('script', type=Path)
    parser.add_argument('--timeout', type=int, default=180)
    args = parser.parse_args()
    result = run_bash(args.script.read_text(encoding='utf-8-sig'), args.timeout)
    print(result.stdout.decode('utf-8', errors='replace'))
    if result.returncode:
        print(f'remote_exit_code: {result.returncode}; stderr withheld')
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
