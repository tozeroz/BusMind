import os,sys,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
os.chdir(HERE/'runtime')
os.environ.update(PYTHONIOENCODING='utf-8',DATABASE_URL='sqlite:///:memory:',DEEPSEEK_API_KEY='your_api_key',LTA_ACCOUNT_KEY='your_api_key',QQ_MAIL_USERNAME=' ',QQ_MAIL_AUTH_CODE=' ',CACHE_BACKEND='memory',AUTO_CREATE_TABLES='false',VALIDATE_DB_SCHEMA_ON_STARTUP='false',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
args=[str(ROOT/'.venv/Scripts/python.exe'),'-m','pytest',str(ROOT/'backend/tests'),'-v','--tb=short','--disable-warnings','-p','no:cacheprovider']+sys.argv[1:]
with (HERE/'evidence/pytest.txt').open('w',encoding='utf-8') as out:
 try:
  r=subprocess.run(args,stdout=out,stderr=subprocess.STDOUT,timeout=240)
  print('exit_code',r.returncode)
 except subprocess.TimeoutExpired:print('TIMEOUT 240s; partial output retained')
print((HERE/'evidence/pytest.txt').read_text(encoding='utf-8',errors='replace')[-18000:])
