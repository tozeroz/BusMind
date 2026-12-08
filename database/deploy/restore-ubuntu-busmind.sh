#!/usr/bin/env bash
set -euo pipefail
test "$(id -u)" = 0
test "$(hostname | tr '[:upper:]' '[:lower:]')" = iz0dl9wqchaem0z
stage=/opt/busmind-recovery
backup=$stage/backup/busmind-before-linux-20261207-214052.sql.gz
expected=7f617082b8eeb6972eefcdbac8e8cfedeabe358c6c78ae574b948c953c5feb36
actual=$(sha256sum "$backup" | awk '{print $1}')
test "$actual" = "$expected"
gzip -t "$backup"
version=$(mysql --protocol=socket -NBe 'SELECT VERSION()')
[[ "$version" == 8.4.* ]]
present=$(mysql --protocol=socket -NBe "SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name='busmind'")
test "$present" = 0
chmod 600 "$stage/secrets/app.json"
python3 - <<'PY'
import json,re,os
from pathlib import Path
p=Path('/opt/busmind-recovery/secrets')
c=json.loads((p/'app.json').read_text())
assert c['username']=='busmind_app' and re.fullmatch('[0-9a-f]{48}',c['password'])
sql="CREATE DATABASE busmind CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;\nCREATE USER 'busmind_app'@'127.0.0.1' IDENTIFIED BY '"+c['password']+"';\nGRANT SELECT, INSERT, UPDATE, DELETE ON busmind.* TO 'busmind_app'@'127.0.0.1';\n"
f=p/'bootstrap.sql';f.write_text(sql);os.chmod(f,0o600)
PY
mysql --protocol=socket < "$stage/secrets/bootstrap.sql"
gzip -dc "$backup" | mysql --protocol=socket --binary-mode=1 --default-character-set=utf8mb4 busmind
python3 - <<'PY'
import json,subprocess
from pathlib import Path
from datetime import datetime,timezone,timedelta
tables={'bus_station':5210,'bus_line':805,'line_station':26972,'bus_vehicle':771,'bus_eta_status':839,'bus_load_status':839,'passenger_flow_trend':609745,'map_road_segment':26170,'lta_bus_arrival':839,'traffic_speed_bands':5000,'user_account':0,'user_query_history':0,'location_poi':0,'passenger_flow_prediction':0,'email_verification_code':0}
def query(q):return subprocess.check_output(['mysql','--protocol=socket','-NBe',q],text=True).strip()
actual={t:int(query('SELECT COUNT(*) FROM busmind.'+t)) for t in tables}
assert actual==tables,'Restored table count mismatch'
assert int(query('SELECT SUM(total_flow) FROM busmind.passenger_flow_trend'))==718963048
assert int(query('SELECT COUNT(*) FROM busmind.v_map_station'))==5210
identity={'server_uuid':query('SELECT @@server_uuid'),'hostname':query('SELECT @@hostname'),'mysql_version':query('SELECT VERSION()'),'restored_at':datetime.now(timezone(timedelta(hours=8))).isoformat(),'table_counts':actual,'source_backup_sha256':'7f617082b8eeb6972eefcdbac8e8cfedeabe358c6c78ae574b948c953c5feb36','database':'busmind'}
Path('/opt/busmind-recovery/linux-db-identity.json').write_text(json.dumps(identity,indent=2))
print(json.dumps(identity))
PY
mysql --protocol=socket --batch -e "SHOW GRANTS FOR 'busmind_app'@'127.0.0.1';"
rm -- "$stage/secrets/bootstrap.sql" "$stage/secrets/app.json"
echo BUSMIND_LINUX_RESTORED_AND_COUNTS_VERIFIED
