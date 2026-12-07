"""Reuse the existing LTA cleaner, merge verified historical months, then preflight."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-dir', type=Path, required=True)
    parser.add_argument('--history-raw-dir', type=Path, action='append', default=[])
    parser.add_argument('--processed-dir', type=Path, required=True)
    args = parser.parse_args()
    sources = {}
    for raw in [args.raw_dir, *args.history_raw_dir]:
        for path in (raw / 'passenger_volume_stop').glob('*/original.zip'):
            month = path.parent.name
            if len(month) != 6 or not month.isdigit():
                continue
            if month in sources:
                raise ValueError(f'Duplicate month source: {month}')
            sources[month] = raw
    primary_months = [month for month, raw in sources.items() if raw == args.raw_dir]
    if not primary_months:
        raise ValueError('Primary snapshot has no downloaded monthly passenger ZIP')
    cleaner = ROOT / 'data/processed/process_scripts/build_lta_processed_data.py'
    subprocess.run([sys.executable, str(cleaner), '--raw-dir', str(args.raw_dir),
                    '--processed-dir', str(args.processed_dir), '--month', max(primary_months)], check=True)
    spec = importlib.util.spec_from_file_location('recovery_cleaner', cleaner)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    out = args.processed_dir
    stations = pd.read_csv(out / 'bus_station.csv')
    frames, counts = [], {}
    for month, raw in sorted(sources.items()):
        month_out = out / 'months' / month
        month_out.mkdir(parents=True, exist_ok=True)
        frame = module.build_passenger_flow_trend(raw, month_out, stations, month)
        actual_months = set(pd.to_datetime(frame.record_time).dt.strftime('%Y%m'))
        if actual_months != {month}:
            raise ValueError(f'Content month does not match requested month: {month}')
        frames.append(frame)
        counts[month] = len(frame)
    flows = pd.concat(frames, ignore_index=True)
    if flows.duplicated(['target_type', 'target_id', 'record_time', 'day_type']).any():
        raise ValueError('Duplicate historical flow unique keys')
    module.write_csv(flows, out / 'passenger_flow_trend.csv')
    links = pd.read_csv(out / 'line_station.csv')
    module.build_map_road_segment(links, stations, flows, out)
    summary = pd.read_csv(out / 'processing_summary.csv')
    summary.loc[summary.dataset == 'passenger_flow_trend', 'rows'] = len(flows)
    module.write_csv(summary, out / 'processing_summary.csv')
    for command in (
        [str(ROOT / 'tools/validate_processed_data.py'), '--processed-dir', str(out)],
        [str(ROOT / 'database/import/import_processed_to_mysql.py'), '--processed-dir', str(out), '--dry-run'],
    ):
        subprocess.run([sys.executable, *command], check=True)
    evidence = {'verified_at': datetime.now(timezone.utc).isoformat(),
                'monthly_rows': counts, 'database_imported': False,
                'raw_sources': [str(p) for p in [args.raw_dir, *args.history_raw_dir]],
                'csv_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob('*.csv')}}
    arrivals = [json.loads(line) for p in (args.raw_dir / 'bus_arrival_samples').glob('*/*.jsonl')
                for line in p.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    evidence['arrival_raw_response_count'] = len(arrivals)
    evidence['arrival_distinct_stop_count'] = len({r['bus_stop_code'] for r in arrivals})
    evidence['raw_sha256'] = {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest()
        for raw in [args.raw_dir, *args.history_raw_dir]
        for p in raw.rglob('*') if p.is_file()
    }
    (out / 'preflight_verification.json').write_text(json.dumps(evidence, indent=2), encoding='utf-8')
    print('Recovery CSV preflight passed; no database was contacted.', flush=True)


if __name__ == '__main__':
    main()
