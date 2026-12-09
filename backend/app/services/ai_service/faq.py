"""Curated local FAQ. No model completion of local operating rules."""
import json
from datetime import date
from pathlib import Path

FAQ_PATH = Path(__file__).resolve().parents[2] / 'data' / 'transit_faq.json'

def load_faq():
    return json.loads(FAQ_PATH.read_text(encoding='utf-8'))


def answer_faq(question, cid, *, entries=None, today=None):
    from app.services.ai_service.domains import response
    entries = load_faq() if entries is None else entries
    today = today or date.today()
    q = question.strip().casefold().strip('？?。')
    ranked = []
    for item in entries:
        exact = any(q == text.casefold().strip('？?。') for text in [item['question'], *item['similar_questions']])
        hits = [k for k in item['keywords'] if k.casefold() in q]
        score = 1000 if exact else max((len(k) for k in hits), default=0)
        if score:
            ranked.append((score, item))
    ranked.sort(key=lambda pair: -pair[0])
    if not ranked:
        return response('transit_faq', cid, '本地官方 FAQ 暂无足够信息。请说明具体的支付、票价、优惠、换乘、失物或无障碍问题；当地规则请向官方确认。', source='faq_no_match', status='needs_clarification', missing=['faq_topic'], sources=[{'title':'LTA 官方出行说明','url':'https://www.lta.gov.sg/content/ltagov/en/getting_around/public_transport/plan_your_journey.html'}])
    matches = [item for score, item in ranked if score == ranked[0][0]]
    if len(matches) > 1:
        return response('transit_faq', cid, '你想了解哪一项？\n'+'\n'.join(item['question'] for item in matches[:5]), source='faq_ambiguity', status='needs_clarification', missing=['faq_topic'], payload={'candidates':[{'id':i['id'],'question':i['question']} for i in matches[:5]]})
    item = matches[0]
    sources = [{'title':item['region_operator'], 'url':item['source_url'], 'verified_on':item['verified_on']}]
    if item['verification_status'] != 'verified' or date.fromisoformat(item['review_due']) < today:
        return response('transit_faq', cid, '该条官方信息已到复核期或尚未核验，不能作为现行规定回答。请访问官方来源确认。', source='faq_expired', status='degraded', sources=sources, payload={'faq_id':item['id']})
    return response('transit_faq', cid, item['answer'], source='official_faq', tools=['local_faq'], sources=sources, payload={'faq_id':item['id'],'region_operator':item['region_operator'],'verified_on':item['verified_on']})
