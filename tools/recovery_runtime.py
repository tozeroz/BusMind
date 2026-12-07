"""Run a command against the verified new MySQL tunnel without exposing its URL."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_UUID = '4f5404a0-f248-11f1-8520-00163e32bb29'


def recovery_environment(port: int = 13307) -> dict[str, str]:
    load_dotenv(ROOT / '.env', override=False)
    credentials = json.loads((ROOT / 'database/recovery-local/app-credentials.json').read_text())
    url = URL.create('mysql+pymysql', username=credentials['username'], password=credentials['password'],
                     host='127.0.0.1', port=port, database='busmind', query={'charset': 'utf8mb4'})
    engine = create_engine(url, connect_args={'connect_timeout': 8})
    try:
        with engine.connect() as connection:
            identity = connection.execute(text('SELECT @@server_uuid, DATABASE()')).one()
            if identity != (EXPECTED_UUID, 'busmind'):
                raise RuntimeError('Recovery database identity mismatch')
    except Exception as exc:
        raise RuntimeError(f'New database identity check failed: {type(exc).__name__}') from None
    finally:
        engine.dispose()
    env = dict(os.environ)
    env['DATABASE_URL'] = url.render_as_string(hide_password=False)
    env['CACHE_BACKEND'] = 'memory'
    env['AUTO_CREATE_TABLES'] = 'false'
    env['PYTHONIOENCODING'] = 'utf-8'
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=13307)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command:
        parser.error('Supply a command after --')
    env = recovery_environment(args.port)
    print(f'Verified new ECS database; local tunnel port={args.port}; credential values withheld', flush=True)
    return subprocess.run(command, cwd=ROOT, env=env).returncode


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
