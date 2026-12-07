"""Validate recovery CSV contracts, core keys, coordinates and references offline."""
from __future__ import annotations

import argparse
import csv
import importlib.util
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('busmind_import_contract', ROOT / 'database/import/import_processed_to_mysql.py')
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)


def validate(directory: Path) -> list[str]:
    errors = []
    datasets = {}
    for table in module.TABLES:
        path = directory / table.csv_name
        if not path.is_file():
            errors.append(f'{table.name}: missing CSV')
            continue
        try:
            rows = list(module.iter_csv_rows(path, table.columns))
            datasets[table.name] = rows
            print(f'{table.name}: {len(rows)} rows, columns ok')
        except ValueError as exc:
            errors.append(str(exc))
    keys = {'bus_station': ('station_id',), 'bus_line': ('line_id',),
            'line_station': ('line_id', 'stop_sequence'), 'bus_vehicle': ('vehicle_id',),
            'bus_eta_status': ('vehicle_id', 'target_station_id', 'query_time'),
            'bus_load_status': ('vehicle_id', 'station_id', 'query_time'),
            'passenger_flow_trend': ('target_type', 'target_id', 'record_time', 'day_type'),
            'map_road_segment': ('segment_id',),
            'lta_bus_arrival': ('vehicle_id', 'station_id', 'line_id', 'query_time', 'visit_order'),
            'traffic_speed_bands': ('link_id', 'query_time')}
    for name, columns in keys.items():
        seen = set()
        duplicates = nulls = 0
        for row in datasets.get(name, []):
            key = tuple(row.get(c) for c in columns)
            nulls += any(v is None for v in key)
            duplicates += key in seen
            seen.add(key)
        if nulls or duplicates:
            errors.append(f'{name}: null keys={nulls}, duplicate keys={duplicates}')
    for name, columns in (('bus_station', ('bus_stop_code',)),
                          ('bus_line', ('service_no', 'direction'))):
        values = [tuple(r[c] for c in columns) for r in datasets.get(name, [])]
        if len(values) != len(set(values)):
            errors.append(f'{name}: duplicate alternate unique key')
    for name in ('bus_station', 'bus_line', 'line_station'):
        if not datasets.get(name):
            errors.append(f'{name}: core dataset empty')
    for row in datasets.get('bus_station', []):
        try:
            lat, lon = float(row['latitude']), float(row['longitude'])
            if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError()
        except (TypeError, ValueError):
            errors.append('bus_station: invalid coordinate')
            break
    refs = [('line_station', 'line_id', 'bus_line', 'line_id'),
            ('line_station', 'station_id', 'bus_station', 'station_id'),
            ('bus_line', 'origin_station_id', 'bus_station', 'station_id'),
            ('bus_line', 'destination_station_id', 'bus_station', 'station_id'),
            ('bus_vehicle', 'line_id', 'bus_line', 'line_id'),
            ('bus_vehicle', 'current_station_id', 'bus_station', 'station_id'),
            ('bus_vehicle', 'next_station_id', 'bus_station', 'station_id'),
            ('bus_eta_status', 'line_id', 'bus_line', 'line_id'),
            ('bus_eta_status', 'target_station_id', 'bus_station', 'station_id'),
            ('bus_load_status', 'line_id', 'bus_line', 'line_id'),
            ('bus_load_status', 'station_id', 'bus_station', 'station_id'),
            ('bus_eta_status', 'vehicle_id', 'bus_vehicle', 'vehicle_id'),
            ('bus_load_status', 'vehicle_id', 'bus_vehicle', 'vehicle_id'),
            ('map_road_segment', 'start_station_id', 'bus_station', 'station_id'),
            ('map_road_segment', 'line_id', 'bus_line', 'line_id'),
            ('map_road_segment', 'end_station_id', 'bus_station', 'station_id')]
    for child, column, parent, pk in refs:
        ids = {r[pk] for r in datasets.get(parent, [])}
        missing = sum(r[column] is not None and r[column] not in ids for r in datasets.get(child, []))
        if missing:
            errors.append(f'{child}.{column}: {missing} missing parent references')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--processed-dir', type=Path, default=ROOT / 'data/processed')
    args = parser.parse_args()
    errors = validate(args.processed_dir)
    for error in errors:
        print(f'ERROR: {error}')
    print(f'validation: {"failed" if errors else "ok"}; issues={len(errors)}')
    return bool(errors)


if __name__ == '__main__':
    sys.exit(main())
