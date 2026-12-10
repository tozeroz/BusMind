/**
 * 文件：src/utils/labels.js
 * 用途：把后端返回的枚举值翻译成面向乘客的界面文案。
 * 存放内容：角色、线路/车辆状态、拥挤度、载客等级、数据来源等映射表与取值函数。
 * 实现功能：页面只展示易懂中文，未知值统一回退，不把 status/code 原样抛给用户。
 */

const pick = (table, value, fallback) => {
  const key = String(value ?? '').trim().toLowerCase()
  return table[key] || fallback
}

/** 账号角色：passenger / admin（也兼容 user、operator 等历史写法）。 */
export const roleLabel = (role) => pick({
  passenger: '乘客',
  user: '乘客',
  member: '乘客',
  admin: '管理员',
  administrator: '管理员',
  operator: '运营人员'
}, role, '乘客')

/** 线路运行状态：running / active / offline / suspended … */
export const lineStatusLabel = (status) => pick({
  running: '运营中',
  active: '运营中',
  normal: '运营中',
  offline: '已停运',
  inactive: '已停运',
  suspended: '已停运',
  paused: '暂停运营',
  delayed: '延误',
  maintenance: '维护中'
}, status, '状态未知')

/** 车辆状态：normal / delayed / offline。 */
export const vehicleStatusLabel = (status) => pick({
  normal: '正常',
  running: '正常',
  active: '正常',
  delayed: '延误',
  offline: '离线',
  inactive: '离线',
  maintenance: '维护中'
}, status, '状态未知')

/** 数据来源：realtime / estimated / cached / no_data。 */
export const dataStatusLabel = (status) => pick({
  realtime: '实时数据',
  live: '实时数据',
  estimated: '估算数据',
  cached: '缓存数据',
  stale: '数据已过期',
  no_data: '暂无数据'
}, status, '暂无数据')

/** 站点拥挤度：low / medium / high，或已是中文。 */
export const crowdLevelLabel = (level) => pick({
  low: '空闲',
  quiet: '空闲',
  'seats_available': '有座位',
  comfortable: '舒适',
  medium: '中等',
  moderate: '中等',
  normal: '中等',
  standing_available: '可站立',
  limited_standing: '较拥挤',
  high: '拥挤',
  crowded: '拥挤',
  overcrowded: '非常拥挤',
  severe: '非常拥挤'
}, level, '未知')

/** 载客等级：接口里的 SEA / LSD / 数字等级统一成中文。 */
export const loadLevelLabel = (level) => pick({
  sea: '有座位',
  seats_available: '有座位',
  '1': '有座位',
  ssd: '可站立',
  standing_available: '可站立',
  '2': '可站立',
  lsd: '较拥挤',
  limited_standing: '较拥挤',
  '3': '较拥挤',
  od: '非常拥挤',
  overcrowded: '非常拥挤',
  '4': '非常拥挤'
}, level, '拥挤度未知')

/** 方向：1 / forward / outbound 视为正向。 */
export const directionLabel = (direction) => {
  const value = String(direction ?? '').trim().toLowerCase()
  if (['1', 'forward', 'outbound', 'up', '正向'].includes(value)) return '正向'
  if (['2', 'backward', 'inbound', 'down', '反向'].includes(value)) return '反向'
  return '双向'
}
