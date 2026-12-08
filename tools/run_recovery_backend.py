"""Start the actual local backend with useful, credential-free recovery logging."""
import argparse
import logging
from pathlib import Path
import sys
import uvicorn
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
sys.path.insert(0, str(ROOT))

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=18001)
    parser.add_argument('--shared-env',action='store_true')
    parser.add_argument('--reload',action='store_true')
    args=parser.parse_args()
    if args.shared_env:
        load_dotenv(ROOT / '.env',override=True)
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(name)s %(message)s')
    logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)
    logging.getLogger('httpx').setLevel(logging.WARNING)
    logging.getLogger('httpcore').setLevel(logging.WARNING)
    uvicorn.run('app.main:app',host='127.0.0.1',port=args.port,log_level='info',
                reload=args.reload,reload_dirs=[str(ROOT/'backend/app')] if args.reload else None)
