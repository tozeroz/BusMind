/**
 * 区间截取纯函数测试（node 直接运行，不依赖浏览器）。
 * 运行：node tests/route-segment.mjs
 */
import assert from 'node:assert/strict'

import {
  SEGMENT_MATCH_TOLERANCE,
  coordinateDistance,
  nearestRouteVertexIndex,
  sliceRidingSegment,
  stationCoordinate
} from '../src/modules/map/utils/routeSegment.js'

const line = [
  [103.8000, 1.4000],
  [103.8000, 1.4020],
  [103.8000, 1.4040],
  [103.8000, 1.4060],
  [103.8000, 1.4080],
  [103.8000, 1.4100]
]

let passed = 0
const check = (name, fn) => {
  fn()
  passed += 1
  console.log(`  ok - ${name}`)
}

check('nearestRouteVertexIndex finds the closest vertex', () => {
  assert.equal(nearestRouteVertexIndex(line, [103.8000, 1.4041]), 2)
  assert.equal(nearestRouteVertexIndex(line, [103.8000, 1.4099]), 5)
})

check('sliceRidingSegment keeps only the boarding..alighting run', () => {
  const sliced = sliceRidingSegment(line, [103.8000, 1.4020], [103.8000, 1.4060])
  assert.deepEqual(sliced, line.slice(1, 4))
})

check('sliceRidingSegment is direction agnostic', () => {
  const forward = sliceRidingSegment(line, [103.8000, 1.4020], [103.8000, 1.4060])
  const backward = sliceRidingSegment(line, [103.8000, 1.4060], [103.8000, 1.4020])
  assert.deepEqual(forward, backward)
})

check('sliceRidingSegment rejects when both stops map to one vertex', () => {
  assert.equal(sliceRidingSegment(line, [103.8000, 1.4020], [103.8000, 1.4020]), null)
})

check('sliceRidingSegment rejects stops far away from the line', () => {
  const farStop = [103.8300, 1.4200]
  assert.ok(coordinateDistance([103.8000, 1.4020], farStop) > SEGMENT_MATCH_TOLERANCE)
  assert.equal(sliceRidingSegment(line, farStop, [103.8000, 1.4060]), null)
})

check('sliceRidingSegment returns null for unusable input', () => {
  assert.equal(sliceRidingSegment([], [103.8, 1.4], [103.81, 1.41]), null)
  assert.equal(sliceRidingSegment(line, null, [103.8000, 1.4060]), null)
  assert.equal(sliceRidingSegment(line, [103.8001, 1.4020], [103.8000, 1.4060], 0.000001), null)
})

check('stationCoordinate accepts the three API shapes', () => {
  assert.deepEqual(stationCoordinate({ longitude: 103.8, latitude: 1.4 }), [103.8, 1.4])
  assert.deepEqual(stationCoordinate({ lng: 103.81, lat: 1.41 }), [103.81, 1.41])
  assert.deepEqual(stationCoordinate([103.82, 1.42]), [103.82, 1.42])
})

check('stationCoordinate falls back to the id resolver', () => {
  const resolved = stationCoordinate({ station_id: 59009 }, (stopId) => (stopId === 59009 ? [103.83, 1.43] : null))
  assert.deepEqual(resolved, [103.83, 1.43])
  assert.equal(stationCoordinate({ station_id: 1 }, () => null), null)
  assert.equal(stationCoordinate(null), null)
})

console.log(`\nroute-segment: ${passed} checks passed`)
