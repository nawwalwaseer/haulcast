// Tests for the page helpers: the time text, the truck, the labels and the heatmap.
// We use small fake routes and fake weather.

import { describe, expect, it } from 'vitest'
import type { Checkpoint, Heatmap, LevelIndex, LngLat, TruckRoute } from '../types'
import { formatDuration, formatTime, zoneName } from './format'
import { interpolate, labelPoints, truckTracker } from './geo'
import { HeatField } from './heatfield'

/** Make a fake route with a path, miles, hours and stops. */
function route(path: LngLat[], miles: number, hours: number, stops: TruckRoute['stops'] = []) {
  const rest = stops.reduce((sum, stop) => sum + stop.duration_hours, 0)
  const checkpoints = path.map(([lon, lat], i) => ({
    mile: (miles * i) / (path.length - 1),
    lon,
    lat,
    hours_from_start: i === path.length - 1 ? hours + rest : (hours * i) / (path.length - 1),
    level: 0 as LevelIndex,
  })) as Checkpoint[]
  return { miles, checkpoints, stops, sections: [{ level: 0, path }] } as unknown as TruckRoute
}

/** A straight road going east. */
const FLAT: LngLat[] = [
  [-100, 40],
  [-98, 40],
  [-96, 40],
]

// Check the text we show for time.
describe('format', () => {
  // 45 minutes should be "45 min", and 2 hours should be "2 h".
  it('writes durations in plain units', () => {
    expect(formatDuration(45 * 60)).toBe('45 min')
    expect(formatDuration(2 * 3600)).toBe('2 h')
    expect(formatDuration(26 * 3600 + 9 * 60)).toBe('26 h 9 min')
    expect(formatDuration(3599)).toBe('1 h')
  })

  // 3 PM in UTC should show as 8 AM in Denver.
  it('uses the time zone of the checkpoint', () => {
    expect(formatTime('2026-12-25T15:00:00Z', 'America/Denver')).toMatch(/^8:00\sAM$/)
    expect(zoneName('2026-12-25T15:00:00Z', 'America/Denver')).toBe('MST')
  })
})

// Check where the truck is at each hour.
describe('truckTracker', () => {
  // The truck starts at the start, is in the middle halfway, and stops at the end.
  it('moves along the route and stops at the destination', () => {
    const at = truckTracker(route(FLAT, 212, 4))
    expect(at(0)).toEqual([-100, 40])
    expect(at(2)[0]).toBeCloseTo(-98, 1)
    expect(at(48)).toEqual([-96, 40])
  })

  // The driver rests for 10 hours, so the truck should not move in that time.
  it('stays in place while the driver rests', () => {
    const stop = { kind: 'rest' as const, mile: 159, hours_from_start: 3, duration_hours: 10 }
    const at = truckTracker(route(FLAT, 212, 4, [stop]))
    expect(at(4)[0]).toBeCloseTo(at(12)[0], 5)
    expect(at(13.5)[0]).toBeGreaterThan(at(12)[0])
  })
})

// Find a value in the middle. After the last value, keep the last value.
it('interpolates and holds the ends', () => {
  expect(interpolate([0, 10], [0, 100], 2.5)).toBe(25)
  expect(interpolate([0, 10], [0, 100], 99)).toBe(100)
})

// The two routes are far apart in the middle, so the labels should go there.
it('puts route labels where the routes are apart', () => {
  const north = route([[-100, 40], [-98, 42], [-96, 40]], 300, 5)
  expect(labelPoints([route(FLAT, 212, 4), north])).toEqual([
    [-98, 40],
    [-98, 42],
  ])
})

// Check the heatmap picture.
// The fake danger is only at the east end, and only from hour 10.
describe('HeatField', () => {
  const constant = (value: number) => FLAT.map(() => Array(49).fill(value))
  const heatmap: Heatmap = {
    hours: 48,
    spacing_miles: 40,
    points: FLAT,
    risk: FLAT.map((_, i) => Array.from({ length: 49 }, (_, h) => (i === 2 && h >= 10 ? 4 : 0))),
    wind: constant(20),
    rain: constant(0),
    snow: constant(0),
  }
  const field = new HeatField(heatmap, [route(FLAT, 212, 4)])
  // Draw the picture for one hour, then read the color at a spot from west (0) to east (1).
  const draw = (hour: number) => {
    const image = new Uint8ClampedArray(field.width * field.height * 4)
    field.draw(image, 'risk', hour)
    const row = Math.floor(field.height / 2)
    return (share: number) => {
      const start = (row * field.width + Math.floor(field.width * share)) * 4
      return [...image.slice(start, start + 4)]
    }
  }

  // The east side should be purple at hour 10, but not at hour 5. The west side stays safe.
  it('shows danger only at the place and hour it is forecast', () => {
    const purple = draw(10)(0.9)
    expect(purple[2]).toBeGreaterThan(purple[1])
    expect(draw(5)(0.9)).toEqual(draw(5)(0.1))
    expect(draw(10)(0.1)).not.toEqual(purple)
  })

  // Hour 9.5 should be a mix of hour 9 and hour 10.
  it('blends between hours', () => {
    expect(draw(9.5)(0.9)).not.toEqual(draw(9)(0.9))
    expect(draw(9.5)(0.9)).not.toEqual(draw(10)(0.9))
  })

  // The corner of the picture is far from the road, so it should be almost clear.
  it('fades out at the edge of the corridor', () => {
    const image = new Uint8ClampedArray(field.width * field.height * 4)
    field.draw(image, 'risk', 10)
    expect(image[3]).toBeLessThan(10)
  })
})
