import os,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path[:0]=[str(R/'backend'),str(R)]
os.environ.update(LTA_ACCOUNT_KEY='your_api_key',DEEPSEEK_API_KEY='your_api_key',AUTO_CREATE_TABLES='false',VALIDATE_DB_SCHEMA_ON_STARTUP='false',CACHE_BACKEND='memory')
import uvicorn
uvicorn.run('app.main:app',host='127.0.0.1',port=8001,log_level='warning')
