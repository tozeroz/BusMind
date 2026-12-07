import sys,json,socket,os
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path[:0]=[str(R/'backend'),str(R)]
from dotenv import dotenv_values
from sqlalchemy import create_engine,text
from sqlalchemy.engine import make_url
cfg=dotenv_values(R/'.env');u=make_url(cfg.get('DATABASE_URL','sqlite:///:memory:'))
result={'driver':u.drivername,'host':u.host,'port':u.port,'database':u.database}
if u.host:
 try:
  with socket.create_connection((u.host,u.port or 3306),timeout=3):result['tcp']='reachable'
 except OSError as e:result['tcp']=type(e).__name__
try:
 e=create_engine(u,connect_args={'connect_timeout':3} if u.drivername.startswith('mysql') else {})
 with e.connect() as c:result['select_1']=c.execute(text('SELECT 1')).scalar()==1
except Exception as e:result['select_1']=False;result['error_type']=type(e).__name__
print(json.dumps(result,ensure_ascii=False,indent=2));(Path(__file__).parent/'evidence/environment.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
