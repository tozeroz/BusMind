import request from './request'

export const getWeatherOverview = (params) =>
  request.get('/weather/overview', { params, timeout: 12000 })
