"""Verify the real backend over HTTP and correlate its routes with the new DB."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone, timedelta
import json
import math
import os
from pathlib import Path
import sys
import time
import httpx
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from recovery_runtime import EXPECTED_UUID

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url',default='http://127.0.0.1:18001')
    parser.add_argument('--output',type=Path,default=ROOT/'data/processed/recovery-20261207/http-verification-linux.json')
    args=parser.parse_args()
    load_dotenv(ROOT/'.env',override=False)
    engine=create_engine(os.environ['DATABASE_URL'],connect_args={'connect_timeout':8})
    report={'checked_at':datetime.now(timezone(timedelta(hours=8))).isoformat(),'base_url':args.base_url,'checks':[]}
    def save():
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    try:
        with engine.connect() as db:
            identity=db.execute(text('SELECT @@server_uuid, @@hostname, VERSION(),DATABASE()')).one()
            assert identity[0]==EXPECTED_UUID and identity[3]=='busmind','Unexpected database identity'
            report['database']={'uuid':identity[0],'hostname':identity[1],'version':identity[2],'database':identity[3]}
            line_ids=set(db.execute(text('SELECT line_id FROM bus_line')).scalars())
            station_ids=set(db.execute(text('SELECT station_id FROM bus_station')).scalars())
            pair=(59009,59049)
            assert set(pair)<=station_ids
            assert db.execute(text('SELECT COUNT(*) FROM line_station a JOIN line_station b ON a.line_id=b.line_id AND b.stop_sequence>a.stop_sequence WHERE a.station_id=:a AND b.station_id=:b'),{'a':pair[0],'b':pair[1]}).scalar()>0
        report['request_station_pair']=pair
        with httpx.Client(base_url=args.base_url,timeout=150,trust_env=False) as client:
            def request(name,method,path,body=None):
                started=time.monotonic()
                response=client.request(method,path,json=body) if body is not None else client.request(method,path)
                check={'name':name,'method':method,'path':path,'http_status':response.status_code,'elapsed_seconds':round(time.monotonic()-started,3)}
                report['checks'].append(check)
                assert response.status_code==200,f'{name}: HTTP {response.status_code}'
                payload=response.json()
                if path!='/':assert payload.get('code')==0,f'{name}: business code {payload.get("code")}'
                check['passed']=True;save()
                return payload.get('data',payload),check
            data,_=request('health','GET','/')
            assert data['status']=='ok'
            for name,path,key in [('stations','/api/v1/stations?limit=2','station_id'),('lines','/api/v1/lines?limit=2','line_id')]:
                data,check=request(name,'GET',path)
                items=next((data[k] for k in ('items','stations','lines') if isinstance(data.get(k),list)),None)
                assert items and all(x[key] in (station_ids if key=='station_id' else line_ids) for x in items)
                check['returned_items']=len(items)
            body={'start_station_id':pair[0],'end_station_id':pair[1],'preference':'balanced','allow_transfer':True,'max_transfer_count':2}
            data,check=request('candidate_generation_and_scoring','POST','/api/v1/recommend-routes',body)
            items=data.get('items') or []
            assert items,'No real candidate routes'
            assert all(r.get('segments') and set(r['line_ids'])<=line_ids for r in items)
            scores=[float(r['experience_score']) for r in items]
            assert all(math.isfinite(s) and 0<=s<=100 for s in scores)
            check.update(returned_routes=len(items),route_ids=[r['route_id'] for r in items],scores=scores)
            ai_body={'mode':'suggest','question':'请根据公交数据推荐这两个站点之间的路线，并说明舒适度和换乘情况。','start_station_id':pair[0],'end_station_id':pair[1],'preference':'balanced'}
            data,check=request('assistant_business_tools','POST','/api/v1/ai/travel',ai_body)
            tools=data.get('used_tools') or []
            routes=data.get('related_routes') or []
            assert 'recommend_routes' in tools and routes and data.get('answer')
            assert all(set(r['line_ids'])<=line_ids for r in routes)
            check.update(used_tools=tools,related_routes=len(routes),fallback=data.get('fallback'),assistant_status=data.get('status'),answer_nonempty=True)
        with engine.connect() as db:
            latest=db.execute(text('SELECT MAX(query_time) FROM lta_bus_arrival')).scalar()
            report['latest_arrival_query_time']=str(latest)
            report['table_counts']={name:db.execute(text('SELECT COUNT(*) FROM '+name)).scalar() for name in ('bus_station','bus_line','line_station','bus_vehicle','bus_eta_status','bus_load_status','passenger_flow_trend','map_road_segment','lta_bus_arrival','traffic_speed_bands')}
        report['passed']=True;save()
        for c in report['checks']:print(c['name']+': ok; HTTP '+str(c['http_status']))
        print('HTTP evidence saved:',args.output)
        return 0
    except Exception as exc:
        report.update(passed=False,error_type=type(exc).__name__)
        # Failure messages are controlled assertions; never echo DB exception URLs.
        if isinstance(exc,AssertionError):report['assertion']=str(exc)
        save();print('Recovery HTTP verification failed:',report.get('assertion',type(exc).__name__))
        return 1
    finally:engine.dispose()


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
