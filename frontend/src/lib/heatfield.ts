// This file draws the heatmap picture.
// We only know the weather at some points, so it fills in the space between them.

import type { HeatLayer, Heatmap, LngLat, TruckRoute } from '../types'
import { milesBetween } from './geo'
import { LEVELS, LEVEL_ORDER } from './levels'

/** The picture is 260 pixels on its long side. The map makes it bigger and smooth. */
const LONG_SIDE = 260
/** Each pixel uses the 6 closest weather points. */
const NEIGHBOURS = 6

type Color = [number, number, number, number]
type Ramp = [number, Color][]

/** Change a color like #1f9254 into red, green and blue, and add how clear it is. */
function hex(color: string, alpha: number): Color {
  const value = parseInt(color.slice(1), 16)
  return [value >> 16, (value >> 8) & 255, value & 255, alpha]
}

const riskRamp: Ramp = LEVEL_ORDER.map((level) => [level, hex(LEVELS[level].color, 0.68)])
riskRamp[0][1][3] = 0.16
riskRamp.splice(1, 0, [0.75, hex('#7fb63c', 0.42)])

/**
 * The colors for each layer. Each row is a value and its color.
 * Example: wind is light blue at 0 mph and red at 55 mph.
 */
export const RAMPS: Record<HeatLayer, Ramp> = {
  risk: riskRamp,
  wind: [
    [0, hex('#d7ecf7', 0.25)],
    [10, hex('#8cc6e8', 0.5)],
    [25, hex('#3f7fcf', 0.65)],
    [35, hex('#5b46b2', 0.72)],
    [45, hex('#a1308f', 0.78)],
    [55, hex('#d3262f', 0.82)],
  ],
  rain: [
    [0, hex('#bfe3f5', 0.05)],
    [0.02, hex('#8fd0ee', 0.42)],
    [0.1, hex('#3d9bd8', 0.62)],
    [0.25, hex('#2563b8', 0.72)],
    [0.5, hex('#5b3aa6', 0.78)],
    [1, hex('#a3218a', 0.84)],
  ],
  snow: [
    [0, hex('#c9d8f0', 0.05)],
    [0.05, hex('#b3c8ee', 0.45)],
    [0.5, hex('#7d95de', 0.66)],
    [1, hex('#5a62c4', 0.74)],
    [2, hex('#7a35a5', 0.8)],
    [3, hex('#b31d7c', 0.86)],
  ],
}

const STEPS = 512

/** Make a list of ready colors, so we do not work them out again for each pixel. */
function lookup(ramp: Ramp): { colors: Float32Array; max: number } {
  const max = ramp[ramp.length - 1][0]
  const colors = new Float32Array((STEPS + 1) * 4)
  for (let i = 0; i <= STEPS; i++) {
    // The square root scale gives small values more steps.
    const value = (i / STEPS) ** 2 * max
    let high = ramp.findIndex(([stop]) => stop >= value)
    if (high < 1) high = 1
    const [from, a] = ramp[high - 1]
    const [to, b] = ramp[high]
    const share = (value - from) / (to - from)
    for (let c = 0; c < 4; c++) colors[i * 4 + c] = a[c] + (b[c] - a[c]) * share
  }
  return { colors, max }
}

/** The map is flat but the earth is round. These two change between the two. */
const mercator = (lat: number) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360))
const latitude = (y: number) => (Math.atan(Math.exp(y)) * 360) / Math.PI - 90

/**
 * Makes the smooth color picture around the roads.
 * The slow work is done one time, when the trip is ready.
 * After that, showing another hour is fast, so the slider moves smoothly.
 */
export class HeatField {
  readonly width: number
  readonly height: number
  readonly corners: [LngLat, LngLat, LngLat, LngLat]
  private readonly heatmap: Heatmap
  private readonly pixels: Uint32Array
  private readonly opacity: Float32Array
  private readonly sources: Uint16Array
  private readonly weights: Float32Array
  private readonly current: Float32Array
  private readonly ramps = Object.fromEntries(
    Object.entries(RAMPS).map(([layer, ramp]) => [layer, lookup(ramp)]),
  ) as Record<HeatLayer, ReturnType<typeof lookup>>

  /**
   * The slow part. For each pixel near a road, find the closest weather points.
   * A closer point counts more. Pixels far from the road stay empty.
   */
  constructor(heatmap: Heatmap, routes: TruckRoute[]) {
    this.heatmap = heatmap
    const { points } = heatmap
    const reach = heatmap.spacing_miles * 1.15
    const path = routePoints(routes, heatmap.spacing_miles / 4)
    const lons = path.map((p) => p[0])
    const lats = path.map((p) => p[1])
    const north = Math.max(...lats) + reach / 69
    const south = Math.min(...lats) - reach / 69
    const side = reach / (69 * Math.cos((Math.max(Math.abs(north), Math.abs(south)) * Math.PI) / 180))
    const west = Math.min(...lons) - side
    const east = Math.max(...lons) + side
    const top = mercator(north)
    const bottom = mercator(south)
    const wide = ((east - west) * Math.PI) / 180
    const tall = top - bottom
    const scale = LONG_SIDE / Math.max(wide, tall)
    this.width = Math.max(2, Math.round(wide * scale))
    this.height = Math.max(2, Math.round(tall * scale))
    this.corners = [
      [west, north],
      [east, north],
      [east, south],
      [west, south],
    ]

    const pixels: number[] = []
    const opacity: number[] = []
    const sources: number[] = []
    const weights: number[] = []
    const count = Math.min(NEIGHBOURS, points.length)
    for (let row = 0; row < this.height; row++) {
      const lat = latitude(top - ((row + 0.5) / this.height) * tall)
      for (let col = 0; col < this.width; col++) {
        const here: LngLat = [west + ((col + 0.5) / this.width) * (east - west), lat]
        let nearest = Infinity
        for (const p of path) nearest = Math.min(nearest, milesBetween(here, p))
        const fade = Math.min(1, Math.max(0, (reach - nearest) / (reach * 0.5)))
        if (fade === 0) continue

        const close: [number, number][] = []
        for (let i = 0; i < points.length; i++) {
          const distance = milesBetween(here, points[i])
          if (close.length === count && distance >= close[count - 1][0]) continue
          let at = close.length
          while (at > 0 && close[at - 1][0] > distance) at--
          close.splice(at, 0, [distance, i])
          if (close.length > count) close.pop()
        }
        const soft = (heatmap.spacing_miles * 0.35) ** 2
        const raw = close.map(([distance]) => 1 / (distance ** 2 + soft))
        const total = raw.reduce((sum, w) => sum + w, 0)
        pixels.push(row * this.width + col)
        opacity.push(fade * fade * (3 - 2 * fade))
        close.forEach(([, i], n) => {
          sources.push(i)
          weights.push(raw[n] / total)
        })
      }
    }
    this.pixels = Uint32Array.from(pixels)
    this.opacity = Float32Array.from(opacity)
    this.sources = Uint16Array.from(sources)
    this.weights = Float32Array.from(weights)
    this.current = new Float32Array(points.length)
  }

  /**
   * The fast part. Paint the picture for one hour.
   * The hour can be 2.5, and then we mix hour 2 and hour 3.
   */
  draw(target: Uint8ClampedArray, layer: HeatLayer, hour: number): void {
    const series = this.heatmap[layer]
    const before = Math.min(this.heatmap.hours, Math.max(0, Math.floor(hour)))
    const after = Math.min(this.heatmap.hours, before + 1)
    const share = Math.min(1, Math.max(0, hour - before))
    for (let i = 0; i < series.length; i++) {
      this.current[i] = series[i][before] + (series[i][after] - series[i][before]) * share
    }

    const { colors, max } = this.ramps[layer]
    const count = this.sources.length / this.pixels.length
    for (let n = 0; n < this.pixels.length; n++) {
      let value = 0
      for (let k = n * count; k < (n + 1) * count; k++) {
        value += this.current[this.sources[k]] * this.weights[k]
      }
      const step = Math.round(Math.sqrt(Math.min(1, value / max)) * STEPS) * 4
      const pixel = this.pixels[n] * 4
      target[pixel] = colors[step]
      target[pixel + 1] = colors[step + 1]
      target[pixel + 2] = colors[step + 2]
      target[pixel + 3] = colors[step + 3] * this.opacity[n] * 255
    }
  }
}

/**
 * Get points along the routes with an even gap.
 * We use them to check how far each pixel is from the road.
 */
function routePoints(routes: TruckRoute[], gap: number): LngLat[] {
  return routes.flatMap((route) => {
    const kept: LngLat[] = []
    for (const point of route.sections.flatMap((s) => s.path)) {
      const last = kept[kept.length - 1]
      const steps = last ? Math.floor(milesBetween(last, point) / gap) : 0
      if (last && steps < 1) continue
      for (let i = 1; i < steps; i++) {
        kept.push([
          last[0] + ((point[0] - last[0]) * i) / steps,
          last[1] + ((point[1] - last[1]) * i) / steps,
        ])
      }
      kept.push(point)
    }
    return kept
  })
}
