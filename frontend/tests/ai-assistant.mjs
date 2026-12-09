import assert from 'node:assert/strict'
import {
  preferenceForTurn,
  preferenceFromText
} from '../src/modules/ai-assistant/preferenceFromText.js'
import { pickRecommendedRoute } from '../src/modules/ai-assistant/routeSelection.js'

assert.equal(preferenceFromText('哪条路线不太挤'), 'comfort')
assert.equal(preferenceFromText('有没有不拥挤的车'), 'comfort')
assert.equal(preferenceFromText('想宽松一点'), 'comfort')
assert.equal(preferenceFromText('人少一点'), 'comfort')
assert.equal(preferenceFromText('客流低一些'), 'comfort')
assert.equal(preferenceFromText('最快到'), 'fastest')
assert.equal(preferenceFromText('时间最短'), 'fastest')
assert.equal(preferenceFromText('少走路'), 'less_walking')
assert.equal(preferenceFromText('少换乘'), 'less_transfer')
assert.equal(preferenceFromText('不换乘'), 'less_transfer')
assert.equal(preferenceFromText('随便看看'), 'balanced')
assert.equal(preferenceFromText('最快但不挤'), 'comfort', 'backend prioritizes comfort over fastest')

assert.equal(preferenceForTurn('换一条', true), null)
assert.equal(preferenceForTurn('为什么推荐这条路线？', true), null)
assert.equal(preferenceForTurn('均衡一点', true), 'balanced')
assert.equal(preferenceForTurn('综合优先', true), 'balanced')
assert.equal(preferenceForTurn('按均衡方案走', true), 'balanced')
assert.equal(preferenceForTurn('从综合市场到 Bugis 怎么走', true), null)
assert.equal(preferenceForTurn('从 A 到 B', false), null, 'unspecified first turns must allow saved/history preferences')
assert.equal(preferenceForTurn('哪条最快', false), 'fastest')

const routes = Array.from({ length: 6 }, (_, index) => ({
  route_id: `route-${index + 1}`,
  segments: [{ line_name: `Bus ${index + 1}` }]
}))

assert.equal(
  pickRecommendedRoute({ related_routes: routes, recommended_route_id: 'route-6' })?.route_id,
  'route-6',
  'should select the recommended route even when it is the sixth item'
)
assert.equal(
  pickRecommendedRoute({ related_routes: routes, recommended_route_id: 'missing' })?.route_id,
  'route-1',
  'should fall back to the first route when the recommended id is absent'
)
assert.equal(
  pickRecommendedRoute({ related_routes: routes })?.route_id,
  'route-1',
  'should keep compatibility with responses without recommended_route_id'
)
assert.equal(
  pickRecommendedRoute({ related_routes: [], recommended_route_id: 'route-1' }),
  null,
  'should return null when there is no route card to show'
)

console.log('ai-assistant frontend regression: ok')

const { replyMetadata } = await import('../src/modules/ai-assistant/replyMetadata.js')
const arrivalReply = replyMetadata({domain:'arrival',payload:{state:'cache',station_name:'Yishun Int',bus_stop_code:'59009',next_arrival:{query_time:'2026-12-09T12:00:00+08:00'},arrivals:[{service_no:'852',eta_minutes:5}]},sources:[{title:'LTA',url:'https://datamall.lta.gov.sg'},{title:'bad',url:'javascript:alert(1)'}]})
assert.equal(arrivalReply.stateLabel, '有效缓存')
assert.equal(arrivalReply.station,'Yishun Int (59009)')
assert.equal(arrivalReply.arrivalRows[0].service_no,'852')
assert.equal(arrivalReply.sources.length,1)
assert.equal(replyMetadata({domain:'general',answer_source:'model'}).sourceLabel,'模型回答 · 非官方信息')
assert.equal(replyMetadata({domain:'weather',payload:{state:'stale',location_basis:'站点位置：Yishun Int',current:{valid_until:'2026-12-09T14:00:00+08:00'}}}).stateLabel,'过期数据')
assert.equal(replyMetadata({domain:'transit_faq',answer_source:'official_faq'}).sourceLabel,'官方资料 · 本地检索')

for (const [state,label] of [['simulation','仿真数据'],['rule_estimate','规则估计'],['unverified','来源未核实']]) assert.equal(replyMetadata({domain:'arrival',payload:{state}}).stateLabel,label)

const mixedWeather = replyMetadata({domain:'route', payload:{weather:{state:'cache',location_basis:'站点位置：Yishun Int',current:{observed_at:'2026-12-09T12:00:00+08:00',valid_until:'2026-12-09T14:00:00+08:00'}}}})
assert.equal(mixedWeather.stateLabel,'天气 · 有效缓存')
assert.equal(mixedWeather.observedAt,'2026-12-09T12:00:00+08:00')
assert.equal(mixedWeather.validUntil,'2026-12-09T14:00:00+08:00')
assert.equal(mixedWeather.location,'站点位置：Yishun Int')
assert.equal(replyMetadata({domain:'route',payload:{weather:{state:'unavailable'}}}).stateLabel,'天气 · 不可用')
assert.equal(replyMetadata({domain:'general',answer_source:'service_unavailable',payload:{failure_kind:'not_configured'}}).sourceLabel,'当前环境未启用')
assert.equal(replyMetadata({domain:'general',answer_source:'service_unavailable',payload:{failure_kind:'guard_rejected'}}).sourceLabel,'回答未展示')
