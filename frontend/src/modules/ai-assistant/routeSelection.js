export const pickRecommendedRoute = (data = {}) => {
  const routes = Array.isArray(data.related_routes) ? data.related_routes : []
  const recommendedId = data.recommended_route_id
  if (recommendedId) {
    const matched = routes.find((item) => item.route_id === recommendedId)
    if (matched) return matched
  }
  return routes[0] || null
}
