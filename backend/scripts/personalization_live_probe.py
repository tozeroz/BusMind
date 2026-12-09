"""Probe the isolated review server using real transit data; redact credentials/tokens."""
import json
import os
from datetime import datetime
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'docs' / '答辩前测试与修复' / 'evidence' / 'personalization-live.json'


def main():
    results = []
    with httpx.Client(base_url='http://127.0.0.1:8012',timeout=180) as client:
        login = client.post('/api/v1/users/login',json={'username':'personalization_review_b','password':os.environ['BUSMIND_REVIEW_PASSWORD']})
        login.raise_for_status()
        client.headers['Authorization'] = 'Bearer '+login.json()['data']['access_token']
        # Only the explicitly disposable review account is reset for replay.
        client.delete('/api/v1/users/me/route-selections').raise_for_status()
        client.put('/api/v1/users/me/preferences',json={'enabled':True,'preference':None}).raise_for_status()

        def ask(name, question, expected=None, **fields):
            response = client.post('/api/v1/ai/travel',json={'question':question,**fields})
            response.raise_for_status()
            data = response.json()['data']
            safe = {k:data[k] for k in ('answer','status','resolved_slots','recommended_route_id','missing_fields','fallback','conversation_id')}
            safe['routes'] = [{'route_id':r['route_id'],'line_ids':r['line_ids'],
                'boarding_station':r['boarding_station'],'alighting_station':r['alighting_station'],
                'personalization':r.get('personalization')} for r in data['related_routes']]
            checks = {}
            if expected:
                for key,value in expected.items():
                    actual = data.get(key,data['resolved_slots'].get(key))
                    checks[key] = actual == value
                if 'start_station_id' in expected and 'end_station_id' in expected:
                    checks['has_usable_route'] = bool(data['related_routes']) and data['status'] in ('completed','degraded')
            if data['related_routes'] and data['recommended_route_id']:
                checks['card_matches_recommendation'] = data['related_routes'][0]['route_id'] == data['recommended_route_id']
            results.append({'case':name,'input':{'question':question,**fields},'actual':safe,'checks':checks,'passed':all(checks.values())})
            print(name, data['status'], 'passed='+str(all(checks.values())),flush=True)
            return data

        pair = {'start_station_id':59009,'end_station_id':59049}
        first = ask('unique_names','从 Yishun Int 到 Opp Khatib Stn Exit A 怎么走',pair)
        ask('station_codes','从站点59009到59049怎么走',pair)
        ask('mixed_name_code','从 Yishun Int 到59049怎么走',pair)
        ask('mixed_code_name','从59009到 Opp Khatib Stn Exit A 怎么走',pair)
        ask('override_page_names','从 Yishun Int 到 Opp Khatib Stn Exit A 怎么走',pair,start_station_id=59049,end_station_id=59009)
        ask('override_page_codes','从59009到59049怎么走',pair,start_station_id=59049,end_station_id=59009)
        partial = ask('missing_end','从 Yishun Int 怎么走',{'status':'needs_clarification'})
        ask('complete_end','到 Opp Khatib Stn Exit A',pair,conversation_id=partial['conversation_id'])
        partial = ask('missing_start','到 Opp Khatib Stn Exit A 怎么走',{'status':'needs_clarification'})
        ask('complete_start','从 Yishun Int',pair,conversation_id=partial['conversation_id'])
        changed = ask('change_destination','改到 Yishun Stn',{'end_station_id':59079},conversation_id=first['conversation_id'],**pair)
        ask('explain','为什么推荐',{'recommended_route_id':changed['recommended_route_id']},conversation_id=changed['conversation_id'])
        ask('alternative','换一条',conversation_id=first['conversation_id'],route_id=changed['recommended_route_id'])
        ask('ambiguous','从 Yishun 到 Opp Khatib Stn Exit A 怎么走',{'status':'needs_clarification'})
        missing = ask('unknown_name','从 DOES_NOT_EXIST_20261209 到 Opp Khatib Stn Exit A 怎么走',{'status':'needs_clarification'})
        ask('correct_unknown_origin','从 Yishun Int',pair,conversation_id=missing['conversation_id'])
        for word,pref in [('均衡一点','balanced'),('不太挤','comfort'),('最快','fastest'),('少走路','less_walking'),('少换乘','less_transfer')]:
            ask('preference_'+pref,'从59009到59049怎么走，'+word,{'preference':pref})

        lifecycle = []
        for _ in range(3):
            offer = client.post('/api/v1/recommend-routes',json=pair).json()['data']
            chosen = min(offer['items'],key=lambda r:r['total_time_minutes'])
            recorded = client.post('/api/v1/users/me/route-selections',json={'selection_token':chosen['selection_token']})
            recorded.raise_for_status()
        inferred = client.get('/api/v1/users/me/preferences').json()['data']
        lifecycle.append({'case':'three_actual_choices','profile':inferred,'passed':inferred['sample_count']==3 and inferred['inferred_preference']=='fastest'})
        ask('history_personalization','从59009到59049怎么走',{'preference':'fastest'})
        saved = client.put('/api/v1/users/me/preferences',json={'enabled':True,'preference':'less_walking'}).json()['data']
        lifecycle.append({'case':'saved_overrides_history','profile':saved,'passed':saved['source']=='saved' and saved['effective_preference']=='less_walking'})
        ask('saved_preference','从59009到59049怎么走',{'preference':'less_walking'})
        ask('explicit_overrides_saved','从59009到59049怎么走，舒适一点',{'preference':'comfort'})
        off = client.put('/api/v1/users/me/preferences',json={'enabled':False,'preference':'less_walking'}).json()['data']
        lifecycle.append({'case':'disabled','profile':off,'passed':off['source']=='disabled'})
        ask('disabled_returns_default','从59009到59049怎么走',{'preference':'balanced'})
        restored = client.put('/api/v1/users/me/preferences',json={'enabled':True,'preference':None}).json()['data']
        lifecycle.append({'case':'reset_manual_keeps_history','profile':restored,'passed':restored['source']=='history' and restored['sample_count']==3})

    report = {'sampled_at':datetime.now().astimezone().isoformat(),'environment':'isolated SQLite accounts; existing MySQL transit data; DeepSeek deliberately disabled; official HTTP AI route',
        'passed':all(r['passed'] for r in [*results,*lifecycle]),'results':results,'lifecycle':lifecycle}
    OUTPUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('report',OUTPUT,'passed',report['passed'])
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
