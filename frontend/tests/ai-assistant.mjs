import assert from 'node:assert/strict'
import { preferenceFromText } from '../src/modules/ai-assistant/preferenceFromText.js'
import { pickRecommendedRoute } from '../src/modules/ai-assistant/routeSelection.js'

assert.equal(preferenceFromText('哪条路线不太挤'), 'comfort')
assert.equal(preferenceFromText('有没有不拥挤的车'), 'comfort')
assert.equal(preferenceFromText('想宽松一点'), 'comfort')
assert.equal(preferenceFromText('人少一点'), 'comfort')
assert.equal(preferenceFromText('最快到'), 'fastest')
assert.equal(preferenceFromText('少走路'), 'less_walking')
assert.equal(preferenceFromText('少换乘'), 'less_transfer')
assert.equal(preferenceFromText('随便看看'), 'balanced')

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
