import json,time,urllib.request,urllib.error
from pathlib import Path
H=Path(__file__).parent
checks=[('health','GET','/',None),('api_health','GET','/api/v1/',None),('stations','GET','/api/v1/stations?limit=2',None),('lines','GET','/api/v1/lines?limit=2',None),('location','GET','/api/v1/locations/search?keyword=Braddell&limit=2',None),('map_stations','GET','/api/v1/map/stations',None),('map_lines','GET','/api/v1/map/lines',None),('vehicles','GET','/api/v1/vehicles/realtime?limit=2',None),('history','GET','/api/v1/history/passenger-flow?granularity=hour',None),('me_no_token','GET','/api/v1/users/me',None),('invalid_recommendation','POST','/api/v1/recommend-routes',{'preference':'bad'}),('ai_clarify','POST','/api/v1/ai/travel',{'question':'从站点59009怎么走'})]
results=[]
for name,method,path,body in checks:
 start=time.monotonic();req=urllib.request.Request('http://127.0.0.1:8001'+path,data=json.dumps(body).encode() if body else None,headers={'Content-Type':'application/json'},method=method)
 try:
  try:r=urllib.request.urlopen(req,timeout=25)
  except urllib.error.HTTPError as e:r=e
  raw=r.read();p=json.loads(raw);d=p.get('data');row={'name':name,'method':method,'path':path,'http':r.status,'seconds':round(time.monotonic()-start,2),'bytes':len(raw),'code':p.get('code'),'keys':list(d) if isinstance(d,dict) else type(d).__name__}
  if name=='ai_clarify':row.update(status=d.get('status'),missing_fields=d.get('missing_fields'))
  if isinstance(d,dict):row['list_counts']={k:len(v) for k,v in d.items() if isinstance(v,list)}
 except Exception as e:row={'name':name,'error_type':type(e).__name__,'seconds':round(time.monotonic()-start,2)}
 results.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
 (H/'evidence/http-readonly.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
try:
 schema=json.load(urllib.request.urlopen('http://127.0.0.1:8001/openapi.json',timeout=10))
 ops=[{'method':m.upper(),'path':p} for p,ms in schema['paths'].items() for m in ms if m in ['get','post','put','patch','delete','options','head']]
 (H/'evidence/openapi-operations.json').write_text(json.dumps(ops,indent=2),encoding='utf-8');print('openapi_operations',len(ops))
except Exception as e:print('openapi',type(e).__name__)
