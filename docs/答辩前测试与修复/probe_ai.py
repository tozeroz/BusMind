import os,sys,asyncio,json
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path[:0]=[str(R/'backend'),str(R)]
os.environ.update(DEEPSEEK_API_KEY='your_api_key',LTA_ACCOUNT_KEY='your_api_key',DATABASE_URL='sqlite:///:memory:',CACHE_BACKEND='memory')
from app.schemas.ai_travel import AiTravelRequest
from app.services.ai_service import AiTravelService
from app.services.ai_service.orchestration import ConversationStore
from app.api.v1.dependencies import get_recommendation_service
class Offline(AiTravelService):
 @staticmethod
 def _build_default_client():return None
async def main():
 service=Offline(get_recommendation_service(),store=ConversationStore());rows=[]
 first=await service.answer(AiTravelRequest(question='从站点1到站点12怎么走，想舒适一点'))
 routes=[r.model_dump(mode='json') for r in first.related_routes]
 for name,body in [('first',{}),('why_with_frontend_context',{'question':'为什么推荐这条路线？','conversation_id':first.conversation_id,'context':{'items':routes},'preference':'balanced'}),('next_after_explain',{'question':'换一条','conversation_id':first.conversation_id,'context':{'items':routes},'preference':'balanced'}),('qa_with_frontend_preference',{'question':'下一班车多久到','conversation_id':first.conversation_id,'context':{'items':routes},'preference':'balanced'})]:
  r=first if name=='first' else await service.answer(AiTravelRequest(**body))
  rows.append({'name':name,'mode':r.mode.value,'status':r.status.value,'preference':r.resolved_slots.get('preference'),'tools':r.used_tools,'route_ids':[x.route_id for x in r.related_routes],'snapshot_count':len(service.store.get(first.conversation_id).routes)})
 print(json.dumps(rows,ensure_ascii=False,indent=2));(Path(__file__).parent/'evidence/ai-offline.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
asyncio.run(main())
