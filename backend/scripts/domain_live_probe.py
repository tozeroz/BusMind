"""Read-only business probes; credentials come from environment and are never recorded."""
import json, os
from pathlib import Path
from datetime import datetime, timezone
import httpx

root=Path(__file__).resolve().parents[2]
base=os.getenv('BUSMIND_REVIEW_URL','http://127.0.0.1:8013')
report={'generated_at':datetime.now(timezone.utc).isoformat(),'environment':'isolated accounts; existing transit DB; model disabled','checks':[]}
with httpx.Client(base_url=base,timeout=120,trust_env=False) as client:
    login=client.post('/api/v1/users/login',json={'username':'personalization_review_a','password':os.environ['BUSMIND_REVIEW_PASSWORD']})
    login.raise_for_status()
    token=login.json()['data']['access_token']
    client.headers['Authorization']='Bearer '+token
    def ask(q,domain,cid=None,**extra):
        req={'question':q,**extra}
        if cid: req['conversation_id']=cid
        r=client.post('/api/v1/ai/travel',json=req);r.raise_for_status();data=r.json()['data']
        assert data['domain']==domain,(q,data['domain'])
        if domain!='route': assert data['related_routes']==[] and data['recommended_route_id'] is None
        # Do not persist routes (selection credentials) or authentication data.
        report['checks'].append({'question':q,'domain':domain,'status':data['status'],'answer':data['answer'],'answer_source':data['answer_source'],'sources':data['sources'],'payload':data['payload'],'missing_fields':data['missing_fields'],'resolved_slots':data['resolved_slots'],'recommended_route_id':data['recommended_route_id']})
        return data
    a=ask('从 Yishun Int 到 Opp Khatib Stn Exit A 怎么走','route')
    assert a['related_routes'] and a['recommended_route_id']==a['related_routes'][0]['route_id']
    w=ask('这里现在下雨吗','weather',a['conversation_id'])
    b=ask('为什么推荐它','route',a['conversation_id'])
    assert a['recommended_route_id']==b['recommended_route_id']
    fact=ask('步行几分钟？','route',a['conversation_id'])
    assert fact['recommended_route_id']==a['recommended_route_id'] and fact['resolved_slots']['action']=='answer'
    specific=ask('查59049天气','weather')
    follow=ask('这里现在下雨吗','weather',specific['conversation_id'],start_station_id=59009)
    assert follow['payload']['location_basis']==specific['payload']['location_basis']
    c=ask('下一班多久到','arrival',a['conversation_id'])
    assert c['missing_fields']==['arrival_stop']
    d=ask('59009站852下一班多久到','arrival',c['conversation_id'])
    assert d['payload']['bus_stop_code']=='59009' and d['payload']['service_no']=='852'
    e=ask('那854呢','arrival',c['conversation_id'])
    assert e['payload']['service_no']=='854' and e['payload']['bus_stop_code']=='59009'
    ask('Yishun下一班多久到','arrival')
    ask('现金找零吗','transit_faq')
    ask('学生优惠有什么条件','transit_faq')
    ask('公交有无障碍轮椅设施吗','transit_faq')
    ask('东西丢在公交上怎么办','transit_faq')
    ask('你好','general')
    ask('今天852停运了吗','unsupported_business')
    m=ask('从59009到59049怎么走，下雨尽量少走路','route')
    assert m['related_routes'] and 'weather' in m['payload']
    # Explicit place must not silently answer a default region.
    x=ask('北京天气怎么样','weather')
    assert x['status']=='needs_clarification'
    raw=client.get('/api/v1/map/bus-arrival',params={'bus_stop_code':'59009','service_no':'852'})
    raw.raise_for_status()
    report['direct_arrival']=raw.json()['data']
    weather=client.get('/api/v1/weather/overview',params={'latitude':1.418,'longitude':103.839})
    weather.raise_for_status()
    report['direct_weather']=weather.json()['data']
report['passed']=True
path=root/'docs/答辩前测试与修复/evidence/domain-live.json'
path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'passed':True,'checks':len(report['checks']),'arrival_state':report['direct_arrival']['state'],'weather_available':report['direct_weather']['available']},ensure_ascii=False))
