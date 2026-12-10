/**
 * 文件：src/modules/map/constants/map-style.js
 * 用途：定义地图业务模块使用的固定配置。
 * 存放内容：底图样式、颜色、图层配置或其他不可变地图参数。
 * 实现功能：为地图组件提供统一配置，避免在组件内重复声明固定数据。
 */
import { layers, namedFlavor } from '@protomaps/basemaps'

const TILES_ROOT = '/tiles/'
const singaporeTilesUrl = `${TILES_ROOT}singapore.pmtiles`
const singaporeBuildingsTilesUrl = `${TILES_ROOT}singapore-buildings.pmtiles`

const PROTOMAPS_GLYPHS_URL =
  'https://protomaps.github.io/basemaps-assets/fonts/{fontstack}/{range}.pbf'
const PROTOMAPS_SPRITE_URL =
  'https://protomaps.github.io/basemaps-assets/sprites/v4/light'

export const oneMapGreyLiteStyle = {
  version: 8,
  sources: {
    oneMap: {
      type: 'raster',
      tiles: [
        'https://www.onemap.gov.sg/maps/tiles/GreyLite/{z}/{x}/{y}.png'
      ],
      tileSize: 256,
      attribution: 'OneMap | Singapore Land Authority'
    }
  },
  layers: [
    {
      id: 'one-map-base-layer',
      type: 'raster',
      source: 'oneMap'
    }
  ]
}

export const osmRasterStyle = {
  version: 8,
  sources: {
    osm: {
      type: 'raster',
      tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
      tileSize: 256,
      attribution: '© OpenStreetMap contributors'
    }
  },
  layers: [
    {
      id: 'osm-base-layer',
      type: 'raster',
      source: 'osm'
    }
  ]
}

export function createProtomapsStyle() {
  const flavor = paperFlavor()
  const baseLayers = layers('protomaps', flavor, { lang: 'en' })

  return {
    version: 8,
    glyphs: PROTOMAPS_GLYPHS_URL,
    sprite: PROTOMAPS_SPRITE_URL,
    sources: {
      protomaps: {
        type: 'vector',
        url: `pmtiles://${singaporeTilesUrl}`,
        attribution:
          '<a href="https://protomaps.com" target="_blank">Protomaps</a> © <a href="https://openstreetmap.org" target="_blank">OpenStreetMap</a>'
      },
      buildings: {
        type: 'vector',
        url: `pmtiles://${singaporeBuildingsTilesUrl}`,
        attribution:
          '<a href="https://overturemaps.org" target="_blank">Overture Maps Foundation</a>'
      }
    },
    layers: baseLayers
  }
}

/**
 * 纸面底图色板：与设计稿 09/05/10/11 的 #F3F1EB 纸色、墨色线路一致，
 * 去掉原生 light 主题里的青绿水体与彩色 POI。
 */
function paperFlavor() {
  const base = namedFlavor('light')

  // landcover / pois 在原色板里是「分类 → 颜色」的对象，不能直接用字符串覆盖，
  // 否则 layers() 生成表达式时会取到 undefined，导致整张样式加载失败。
  const landcover = Object.fromEntries(
    Object.keys(base.landcover || {}).map((key) => [
      key,
      key === 'grassland' || key === 'farmland' ? '#EBE8DC' : key === 'urban_area' ? '#F1EEE6' : '#EFECE2'
    ])
  )
  const pois = Object.fromEntries(Object.keys(base.pois || {}).map((key) => [key, '#8A8A85']))

  return {
    ...base,
    background: '#F3F1EB',
    earth: '#F3F1EB',
    landcover,
    pois,
    park_a: '#EDEAE0',
    park_b: '#E9E5D8',
    hospital: '#F0EDE4',
    industrial: '#EDEAE2',
    school: '#F0EDE4',
    wood_a: '#EBE8DD',
    wood_b: '#E6E2D6',
    pedestrian: '#EFEBE1',
    scrub_a: '#ECEAE0',
    scrub_b: '#E7E3D8',
    glacier: '#F3F1EB',
    sand: '#EAE6DA',
    beach: '#EAE6DA',
    aerodrome: '#EEEAE1',
    runway: '#E5E1D6',
    water: '#DFE3E0',
    zoo: '#ECEAE0',
    military: '#EEEAE1',
    pier: '#E3DFD3',
    buildings: '#E7E3D7',
    other: '#F7F5EF',
    minor_service: '#F8F6F0',
    minor_a: '#FBFAF6',
    minor_b: '#FFFFFF',
    link: '#FFFFFF',
    major: '#FFFFFF',
    highway: '#FFFFFF',
    minor_service_casing: '#DDD8CA',
    minor_casing: '#DDD8CA',
    link_casing: '#D8D2C3',
    major_casing_late: '#D8D2C3',
    highway_casing_late: '#D8D2C3',
    major_casing_early: '#D8D2C3',
    highway_casing_early: '#D8D2C3',
    tunnel_other: '#E5E1D5',
    tunnel_minor: '#E5E1D5',
    tunnel_link: '#E2DDD0',
    tunnel_major: '#E2DDD0',
    tunnel_highway: '#E2DDD0',
    railway: '#C7C1B1',
    boundaries: '#C9C3B4',
    roads_label_minor: '#8A8A8D',
    roads_label_minor_halo: '#F3F1EB',
    roads_label_major: '#6B6B6E',
    roads_label_major_halo: '#F3F1EB',
    ocean_label: '#8A8A8D',
    subplace_label: '#7A7A7C',
    subplace_label_halo: '#F3F1EB',
    city_label: '#101012',
    city_label_halo: '#F3F1EB',
    state_label: '#6B6B6E',
    state_label_halo: '#F3F1EB',
    country_label: '#101012',
    country_label_halo: '#F3F1EB',
    address_label: '#8A8A8D',
    address_label_halo: '#F3F1EB'
  }
}
