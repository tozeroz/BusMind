// Backend geometry is already clipped to the selected journey. Re-smoothing or
// snapping it to the full line can move traffic to another road or direction.
export function buildTrafficHeatmapFeatures(segments = []) {
  return segments.flatMap((segment, index) => {
    const coordinates = (Array.isArray(segment?.coordinates) ? segment.coordinates : [])
      .filter(point => Array.isArray(point) && point.length >= 2
        && Number.isFinite(Number(point[0])) && Number.isFinite(Number(point[1])))
      .map(point => [Number(point[0]), Number(point[1])])
    if (coordinates.length < 2) return []
    return [{
      type: 'Feature',
      id: `${segment.line_id}:${segment.route_segment_id}:${segment.link_id ?? 'gap'}:${index}`,
      geometry: { type: 'LineString', coordinates },
      properties: {
        ...segment,
        coordinates: undefined,
        heat_color: segment.heat_color || '#9CA3AF',
        data_status: segment.data_status || 'no_data',
        is_stale: Boolean(segment.is_stale)
      }
    }]
  })
}

export function describeTrafficHeatmap(overview) {
  if (!overview) return ''
  const time = overview.observed_at && new Date(overview.observed_at)
  const timestamp = time && !Number.isNaN(time.getTime())
    ? time.toLocaleString('zh-CN', { timeZone: 'Asia/Singapore', hour12: false })
    : ''
  const source = overview.replay ? '实采路况回放' : 'LTA 路况'
  return `${source}${timestamp ? ` · ${timestamp} SGT` : ''} · ${overview.matched_count || 0} 段有效路况 · 灰色为未覆盖`
}
