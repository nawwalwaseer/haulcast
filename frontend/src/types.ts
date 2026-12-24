// This file lists the shape of the data we use on the page.
// It matches what the backend sends.

/** The risk level as a number. 0 is Low and 4 is No Travel. */
export type LevelIndex = 0 | 1 | 2 | 3 | 4
/** A place on the map. Longitude comes first, because the map wants it that way. */
export type LngLat = [number, number]

/** One place from the search box. */
export interface Place {
  label: string
  name: string
  detail: string
  lat: number
  lon: number
}

/** What the user fills in before we look for routes. */
export interface TripRequest {
  origin: Place
  destination: Place
  load_lb: number
  interval_miles: number
  departure: string | null
  include_rest: boolean
}

/** One spot on the route, with its arrival time, weather and risk. */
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

/** A 30 minute break or a 10 hour rest. */
export interface DriverStop {
  kind: 'break' | 'rest'
  mile: number
  hours_from_start: number
  duration_hours: number
}

/**
 * One route with everything we show about it.
 * The sections are pieces of the line, one for each change of risk.
 */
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

/** The four things the heatmap can show. */
export type HeatLayer = 'risk' | 'wind' | 'rain' | 'snow'

/** The weather points, with one value for every hour. */
export type Heatmap = Record<HeatLayer, number[][]> & {
  hours: number
  spacing_miles: number
  points: LngLat[]
}

/** The full answer from the backend for one trip. */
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
