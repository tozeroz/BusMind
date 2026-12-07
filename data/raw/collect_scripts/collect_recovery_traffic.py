"""Collect a bounded real road-speed snapshot and preserve each original page.

The assembled snapshot explicitly states whether pagination reached the end.
"""
import argparse
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import dotenv_values
from collect_lta_realtime_server import request_json, LTA_BASE_URL


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-dir', type=Path, required=True)
    parser.add_argument('--max-pages', type=int, default=10)
    args = parser.parse_args()
    if not 1 <= args.max_pages <= 500:
        raise ValueError('max-pages must be 1..500')
    key = dotenv_values(Path(__file__).resolve().parents[3] / '.env').get('LTA_ACCOUNT_KEY')
    if not key:
        raise SystemExit('Missing LTA_ACCOUNT_KEY')
    now = datetime.now(timezone(timedelta(hours=8)))
    stamp = now.strftime('%Y%m%d_%H%M%S')
    directory = args.raw_dir / 'traffic_speed_bands' / now.strftime('%Y-%m-%d')
    pages = args.raw_dir / 'traffic_speed_band_pages' / stamp
    directory.mkdir(parents=True, exist_ok=True)
    pages.mkdir(parents=True, exist_ok=True)
    rows, complete, error = [], False, None
    for page in range(args.max_pages):
        payload = None
        for retry in range(3):
            try:
                payload = request_json(f'{LTA_BASE_URL}/v4/TrafficSpeedBands?$skip={page * 500}', key)
                break
            except Exception as exc:
                error = type(exc).__name__
                time.sleep(1)
        if payload is None:
            break
        error = None
        (pages / f'page_{page:04d}.json').write_text(json.dumps(payload), encoding='utf-8')
        items = payload.get('value') or []
        rows.extend(items)
        print(f'traffic page={page} rows={len(items)}', flush=True)
        if len(items) < 500:
            complete = True
            break
        time.sleep(1.5)
    if not rows:
        raise SystemExit('No traffic rows captured')
    ids = [str(r['LinkID']) for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate road LinkID across pages')
    snapshot = {'query_time': now.isoformat(), 'collection_started_at': now.isoformat(),
                'collection_finished_at': datetime.now(timezone(timedelta(hours=8))).isoformat(),
                'endpoint': 'v4/TrafficSpeedBands', 'official_update_frequency_seconds': 300,
                'collection_complete': complete, 'max_pages': args.max_pages,
                'page_size': 500, 'error_type': error, 'value': rows}
    path = directory / f'traffic_speed_bands_{stamp}.json'
    path.write_text(json.dumps(snapshot), encoding='utf-8')
    print(f'traffic saved rows={len(rows)} complete={complete} file={path}', flush=True)


if __name__ == '__main__':
    main()
