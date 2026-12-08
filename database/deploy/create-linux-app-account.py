"""Recreate the limited app account after restoring a fresh Linux database.

Run as root on the ECS. Pass the protected app-credentials JSON file; credentials
travel to mysql through stdin and are never command arguments or log output.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def main():
    if os.geteuid()!=0 or len(sys.argv)!=2:
        raise SystemExit('Run as root with one protected app-credentials JSON path')
    path=Path(sys.argv[1]);os.chmod(path,0o600)
    c=json.loads(path.read_text())
    if c['username']!='busmind_app' or not re.fullmatch('[0-9a-f]{48}',c['password']):
        raise SystemExit('Unexpected credential contract')
    command=['mysql','--protocol=socket','--batch']
    existing=subprocess.run(command+['--skip-column-names','-e',"SELECT COUNT(*) FROM mysql.user WHERE user='busmind_app' AND host='127.0.0.1'"],capture_output=True,text=True)
    if existing.returncode or existing.stdout.strip()!='0':
        raise SystemExit('Account exists or root access unavailable; existing credentials not changed')
    sql="CREATE USER 'busmind_app'@'127.0.0.1' IDENTIFIED BY '"+c['password']+"';\nGRANT SELECT,INSERT,UPDATE,DELETE ON busmind.* TO 'busmind_app'@'127.0.0.1';\n"
    result=subprocess.run(command,input=sql,capture_output=True,text=True)
    if result.returncode:raise SystemExit('Application account creation failed; diagnostic contents withheld')
    print('Restricted application account created; credential values withheld')


if __name__=='__main__':main()
