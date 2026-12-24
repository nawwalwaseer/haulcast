export type LevelIndex = 0 | 1 | 2 | 3 | 4
export type LngLat = [number, number]

export interface Place {
  label: string
  name: string
  detail: string
  lat: number
  lon: number
}

export interface TripRequest {
  origin: Place
  destination: Place
  load_lb: number
  interval_miles: number
  departure: string | null
  include_rest: boolean
}

export interface Checkpoint {
  mile: number
  lat: number
  lon: number
  eta: string
  timezone: string
  hours_from_start: number
  wind: number
  gust: number
  rain: number
  snow: number
  level: LevelIndex
  reasons: string[]
}

export interface DriverStop {
  kind: 'break' | 'rest'
  mile: number
  hours_from_start: number
  duration_hours: number
}

export interface TruckRoute {
  id: string
  rank: number
  name: string
  miles: number
  drive_seconds: number
  travel_seconds: number
  arrival: string
  worst_level: LevelIndex
  average_risk: number
  miles_by_level: [number, number, number, number, number]
  checkpoints: Checkpoint[]
  stops: DriverStop[]
  sections: { level: LevelIndex; path: LngLat[] }[]
}

export type HeatLayer = 'risk' | 'wind' | 'rain' | 'snow'

export type Heatmap = Record<HeatLayer, number[][]> & {
  hours: number
  spacing_miles: number
  points: LngLat[]
}

export interface Plan {
  departure: string
  timezone: string
  load_lb: number
  interval_miles: number
  notices: string[]
  recommendation: { route_id: string | null; reason: string }
  routes: TruckRoute[]
  heatmap: Heatmap
}
