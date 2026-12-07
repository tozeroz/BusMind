#!/usr/bin/env bash
set -euo pipefail
test "$(id -u)" = 0
test "$(hostname | tr '[:upper:]' '[:lower:]')" = iz0dl9wqchaem0z
. /etc/os-release
test "$ID" = ubuntu
test "$VERSION_ID" = 26.04
if command -v mysql >/dev/null 2>&1; then
    echo 'Existing mysql binary: inspect before installing'; exit 1
fi
install -d -m 700 /opt/busmind-recovery /opt/busmind-recovery/secrets /opt/busmind-recovery/backup
export DEBIAN_FRONTEND=noninteractive
apt-get update > /opt/busmind-recovery/apt-update.log 2>&1
candidate=$(apt-cache policy mysql-server | awk '/Candidate:/ {print $2}')
if [[ ! "$candidate" =~ ^([0-9]+:)?8\.4\. ]]; then
    echo 'Ubuntu mysql-server candidate is not MySQL 8.4; installation stopped'; exit 1
fi
printf 'MySQL candidate: %s\n' "$candidate"
install -d -m 755 /etc/mysql/mysql.conf.d
cat > /etc/mysql/mysql.conf.d/zz-busmind.cnf <<'INI'
[mysqld]
bind-address=127.0.0.1
port=3306
mysqlx=OFF
character-set-server=utf8mb4
collation-server=utf8mb4_unicode_ci
default-time-zone=+08:00
innodb_buffer_pool_size=512M
innodb_redo_log_capacity=256M
max_connections=50
local_infile=OFF
secure_file_priv=NULL
general_log=OFF
INI
apt-get install -y mysql-server > /opt/busmind-recovery/apt-install.log 2>&1
systemctl enable --now mysql
mysql --protocol=socket --batch -e 'SELECT VERSION() AS version,@@server_uuid AS server_uuid,@@hostname AS hostname;'
ss -ltn '( sport = :3306 or sport = :33060 )'
if ss -ltnH 'sport = :3306' | awk '{print $4}' | grep -v '^127\.0\.0\.1:3306$'; then
    echo 'Unexpected MySQL listener'; exit 1
fi
echo MYSQL_UBUNTU_INSTALLED_LOOPBACK_ONLY
