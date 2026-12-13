import assert from 'node:assert/strict'
import { buildTrafficHeatmapFeatures, describeTrafficHeatmap } from '../src/modules/map/trafficHeatmap.js'

const curved = [[103.8, 1.3], [103.801, 1.301], [103.802, 1.3]]
const segments = [
  { line_id: 7, route_segment_id: '7_01', link_id: 1, coordinates: curved, heat_color: '#EF4444', data_status: 'replay' },
  { line_id: 7, route_segment_id: '7_01', link_id: 2, coordinates: curved, heat_color: '#EAB308' },
  { line_id: 7, route_segment_id: '7_01', link_id: null, coordinates: curved, congestion_score: null, data_status: 'no_data' },
  { coordinates: [[103.8, 1.3]] }
]
const features = buildTrafficHeatmapFeatures(segments)
assert.equal(features.length, 3)
assert.equal(new Set(features.map(f => f.id)).size, 3)
assert.deepEqual(features[0].geometry.coordinates, curved, 'Road geometry must not be smoothed or snapped to a full line')
assert.equal(features[2].properties.congestion_score, null, 'Missing data must not become a zero congestion score')
assert.match(describeTrafficHeatmap({ replay: true, observed_at: '2026-12-13T17:00:00+08:00', matched_count: 19 }), /实采路况回放.*2026.*19.*灰色/)
assert.equal(describeTrafficHeatmap(null), '')
console.log('Traffic heatmap geometry and provenance checks passed')
