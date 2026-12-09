const domains = { route: '路线', arrival: '公交到站', weather: '天气', transit_faq: '官方公交 FAQ', general: '通用咨询', unsupported_business: '暂未接入' }
const states = { fresh: '本次获取', cache: '有效缓存', stale: '过期数据', no_data: '无数据', no_arrivals: '未报告下一班', unavailable: '不可用', error: '服务失败', simulation: '仿真数据', rule_estimate: '规则估计', unverified: '来源未核实', line_not_found: '未找到线路' }
export function replyMetadata(data) {
  const payload = data.payload || {}
  const arrival = payload.next_arrival
  const weather = payload.weather || (data.domain === 'weather' ? payload : null)
  const generalFailures = { not_configured: '当前环境未启用', timeout: '响应超时', guard_rejected: '回答未展示', empty_response: '未返回有效回答', http_error: '服务请求失败', network_error: '服务连接失败', provider_error: '服务暂不可用' }
  return {
    domainLabel: domains[data.domain] || '路线',
    sourceLabel: data.answer_source === 'model' ? '模型回答 · 非官方信息' : data.answer_source === 'service_unavailable' ? generalFailures[payload.failure_kind] || '服务不可用' : data.answer_source === 'official_faq' ? '官方资料 · 本地检索' : '',
    sources: (data.sources || []).filter(s => /^https:\/\//.test(s.url || '')),
    stateLabel: payload.weather ? `天气 · ${states[weather.state] || '状态未知'}` : states[payload.state] || '',
    observedAt: arrival?.query_time || weather?.current?.observed_at || weather?.observed_at || payload.observed_at || '',
    validUntil: weather?.current?.valid_until || '',
    location: weather?.location_basis || '',
    arrivalRows: Array.isArray(payload.arrivals) ? payload.arrivals : [],
    station: payload.station_name ? `${payload.station_name} (${payload.bus_stop_code})` : ''
  }
}
