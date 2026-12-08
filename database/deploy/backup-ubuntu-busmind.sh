#!/usr/bin/env bash
set -euo pipefail
umask 077
test "$(id -u)" = 0
test "$(hostname | tr '[:upper:]' '[:lower:]')" = iz0dl9wqchaem0z
stage=/opt/busmind-recovery
stamp=$(date +%Y%m%d-%H%M%S)
sql=$stage/backup/busmind-linux-$stamp.sql
mysqldump --protocol=socket --single-transaction --routines --events --triggers --no-tablespaces --set-gtid-purged=OFF --column-statistics=0 busmind > "$sql"
gzip -c "$sql" > "$sql.gz"
gzip -t "$sql.gz"
export BUSMIND_FINAL_SQL="$sql"
python3 - <<'PY'
import hashlib,json,os,re,subprocess
from datetime import datetime,timezone,timedelta
from pathlib import Path
sql=Path(os.environ['BUSMIND_FINAL_SQL']);gz=Path(str(sql)+'.gz')
tables=('bus_station','bus_line','line_station','bus_vehicle','bus_eta_status','bus_load_status','passenger_flow_trend','map_road_segment','lta_bus_arrival','traffic_speed_bands','user_account','user_query_history','location_poi','passenger_flow_prediction','email_verification_code')
def query(q):return subprocess.check_output(['mysql','--protocol=socket','-NBe',q],text=True).strip()
def counts(schema):return {t:int(query('SELECT COUNT(*) FROM '+schema+'.'+t)) for t in tables}
before=counts('busmind')
verify='busmind_restore_verify_linux_'+datetime.now().strftime('%Y%m%d%H%M%S')
assert re.fullmatch('busmind_restore_verify_linux_[0-9]{14}',verify)
query('CREATE DATABASE '+verify+' CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci')
with sql.open('rb') as f:subprocess.run(['mysql','--protocol=socket','--binary-mode=1','--default-character-set=utf8mb4',verify],stdin=f,check=True)
# Retarget the two view definitions for the isolated schema, so the restore
# check does not accidentally read the live source tables through a view.
for view in ('v_map_station','v_station_flow_hourly_profile'):
    definition=query("SELECT VIEW_DEFINITION FROM information_schema.views WHERE TABLE_SCHEMA='busmind' AND TABLE_NAME='"+view+"'")
    assert definition
    definition=definition.replace('`busmind`.','`'+verify+'`.')
    query('CREATE OR REPLACE VIEW '+verify+'.'+view+' AS '+definition)
after=counts(verify)
assert before==after,'Restored counts differ'
assert counts('busmind')==before,'Source changed during verification; repeat with refresh paused'
flow_sum=int(query('SELECT SUM(total_flow) FROM busmind.passenger_flow_trend'))
assert flow_sum==int(query('SELECT SUM(total_flow) FROM '+verify+'.passenger_flow_trend'))
assert int(query('SELECT COUNT(*) FROM '+verify+'.v_map_station'))==before['bus_station']
assert int(query("SELECT COUNT(*) FROM information_schema.VIEW_TABLE_USAGE WHERE VIEW_SCHEMA='"+verify+"' AND TABLE_SCHEMA='busmind'"))==0
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        while chunk:=f.read(1048576):h.update(chunk)
    return h.hexdigest()
record={'created_at':datetime.now(timezone(timedelta(hours=8))).isoformat(),'server_uuid':query('SELECT @@server_uuid'),'mysql_version':query('SELECT VERSION()'),'source_host':'47.94.184.66','backup_file':str(gz),'compressed_bytes':gz.stat().st_size,'compressed_sha256':digest(gz),'sql_bytes':sql.stat().st_size,'sql_sha256':digest(sql),'table_counts':before,'restored_table_counts':after,'restore_verified':True,'isolated_views_retargeted':True,'flow_sum':flow_sum,'restore_schema':verify}
Path('/opt/busmind-recovery/backup/manifest-linux-final.json').write_text(json.dumps(record,indent=2))
print(json.dumps(record))
# Only this newly created, timestamped verification database is removed.
query('DROP DATABASE '+verify)
PY
echo LINUX_BACKUP_AND_ISOLATED_RESTORE_VERIFIED
