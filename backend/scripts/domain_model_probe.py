"""One minimal external model probe. Run only after explicit external-send approval."""
import asyncio, json, sys
from urllib.parse import urlparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'backend'),str(ROOT)]
from app.services.ai_service import AiTravelService
from app.services.ai_service.domains import general_answer
from app.schemas.ai_travel import AiTravelRequest

async def main():
    service=AiTravelService(None)
    if service.client is not None and urlparse(service.client.config.base_url).hostname != 'api.deepseek.com':
        raise RuntimeError('Configured model destination differs from approved hostname')
    result=await general_answer(service,AiTravelRequest(question='通勤前怎样整理随身物品？'),'online_probe_only')
    output=ROOT/'docs/答辩前测试与修复/evidence/domain-model.json'
    previous=json.loads(output.read_text(encoding='utf-8')) if output.exists() else {}
    attempts=previous.get('attempts', [])
    if not isinstance(attempts,list): attempts=[]
    if not attempts and previous:
        attempts=[{'attempt':1,'status':'degraded','failure_kind':'unknown_before_diagnostics'}, {'attempt':2,'status':'degraded','failure_kind':'guard_rejected'}]
    attempts.append({'attempt':len(attempts)+1,'status':result.status.value,'answer_source':result.answer_source,'diagnostic':result.payload})
    report={'attempts':attempts,'online_attempted':True,'provider_configured':service.client is not None,'request_question':'通勤前怎样整理随身物品？','sent_context':'independent general system prompt + this question only; no account/history/routes/location','status':result.status.value,'answer_source':result.answer_source,'answer':result.answer,'diagnostic':result.payload,'passed':result.answer_source=='model' and bool(result.answer)}
    (ROOT/'docs/答辩前测试与修复/evidence/domain-model.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'passed':report['passed'],'status':report['status'],'answer_source':report['answer_source']}))
if __name__=='__main__':
    asyncio.run(main())
