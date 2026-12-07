"""Collect an isolated real LTA recovery snapshot; never print credentials/URLs."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import dotenv_values

from collect_lta_realtime_server import (
    CollectionWindow, collect_bus_arrival_round, collect_traffic_speed_bands_snapshot,
    invoke_odata_all, request_json, LTA_BASE_URL,
)

ROOT = Path(__file__).resolve().parents[3]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-dir', type=Path, required=True)
    parser.add_argument('--months', nargs='+', required=True)
    parser.add_argument('--max-stops', type=int, default=20)
    parser.add_argument('--stages', nargs='+', choices=('static', 'history', 'dynamic'),
                        default=['static', 'history', 'dynamic'])
    parser.add_argument('--history-kinds', nargs='+', choices=('stop', 'od'), default=['stop', 'od'])
    args = parser.parse_args()
    raw = args.raw_dir.resolve()
    raw.mkdir(parents=True, exist_ok=True)
    manifest = {'started_at': datetime.now(timezone(timedelta(hours=8))).isoformat(),
                'source': 'LTA DataMall', 'events': []}
    key = dotenv_values(ROOT / '.env').get('LTA_ACCOUNT_KEY')
    if not key:
        raise SystemExit('LTA_ACCOUNT_KEY missing')

    def save(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')

    def attempt(name, callback):
        event = {'dataset': name, 'time': datetime.now(timezone.utc).isoformat()}
        try:
            event['result'] = callback()
            event['status'] = 'ok'
        except Exception as exc:
            # HTTP exception text can contain signed download URLs. Never log it.
            event.update(status='failed', error_type=type(exc).__name__)
            if isinstance(exc, urllib.error.HTTPError):
                event['http_status'] = exc.code
        manifest['events'].append(event)
        save(raw / 'recovery_manifest.json', manifest)
        print(json.dumps(event), flush=True)
        return event['status'] == 'ok'

    def static(endpoint):
        rows = invoke_odata_all(endpoint, key)
        if not rows:
            raise ValueError('Empty static dataset')
        save(raw / 'api_response' / (endpoint + '_full.json'), rows)
        return {'rows': len(rows)}

    if 'static' in args.stages:
        if not attempt('BusStops', lambda: static('BusStops')):
            return 2
        for endpoint in ('BusRoutes', 'BusServices'):
            attempt(endpoint, lambda endpoint=endpoint: static(endpoint))

    for month in args.months:
        if 'history' not in args.stages:
            break
        if len(month) != 6 or not month.isdigit() or not 1 <= int(month[4:]) <= 12:
            raise ValueError('Invalid month')
        for endpoint, folder, label in (
            ('PV/Bus', 'passenger_volume_stop', 'PassengerVolumeByBusStops'),
            ('PV/ODBus', 'passenger_volume_od', 'PassengerVolumeByOriginDestinationBusStops'),
        ):
            kind = 'stop' if endpoint == 'PV/Bus' else 'od'
            if kind not in args.history_kinds:
                continue
            def monthly(endpoint=endpoint, folder=folder, label=label, month=month):
                payload = request_json(f'{LTA_BASE_URL}/{endpoint}?Date={month}', key)
                save(raw / 'api_response' / f'{label}_{month}.json', payload)
                values = payload.get('value') or []
                link = values[0].get('Link') if values else None
                if not link:
                    return {'available': False}
                path = raw / folder / month / 'original.zip'
                path.parent.mkdir(parents=True, exist_ok=True)
                # Do not forward the LTA AccountKey to a signed download host.
                with urllib.request.urlopen(link, timeout=90) as response:
                    data = response.read()
                if not data.startswith(b'PK'):
                    raise ValueError('Expected ZIP')
                path.write_bytes(data)
                return {'available': True, 'bytes': len(data),
                        'sha256': hashlib.sha256(data).hexdigest()}
            attempt(f'{endpoint}:{month}', monthly)

    if 'dynamic' in args.stages:
        stops = (Path(__file__).parent / 'hot_bus_stops.txt').read_text(encoding='utf-8-sig').splitlines()
        stops = [s.strip() for s in stops if s.strip()][:args.max_stops]
        def arrivals():
            paths = list((raw / 'bus_arrival_samples').glob('*/*.jsonl'))
            before = sum(len(p.read_text(encoding='utf-8-sig').splitlines()) for p in paths)
            collect_bus_arrival_round(key, raw, stops, CollectionWindow('recovery', 0, 1439),
                                      'Asia/Singapore', 0.3, 1)
            paths = list((raw / 'bus_arrival_samples').glob('*/*.jsonl'))
            after = sum(len(p.read_text(encoding='utf-8-sig').splitlines()) for p in paths)
            captured = after - before
            if captured == 0:
                raise ValueError('No successful arrival responses')
            return {'requested_stops': len(stops), 'captured_responses': captured,
                    'partial': captured < len(stops)}
        attempt('BusArrival', arrivals)
        attempt('TrafficSpeedBands', lambda: collect_traffic_speed_bands_snapshot(key, raw, 'Asia/Singapore'))
    manifest['finished_at'] = datetime.now(timezone.utc).isoformat()
    manifest['files'] = [{'path': str(p.relative_to(raw)), 'bytes': p.stat().st_size,
                          'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                         for p in raw.rglob('*') if p.is_file() and p.name != 'recovery_manifest.json']
    save(raw / 'recovery_manifest.json', manifest)
    return 0


if __name__ == '__main__':
    sys.exit(main())
