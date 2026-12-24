import type { LngLat, TruckRoute } from '../types'

const RAD = Math.PI / 180

export function milesBetween([lon1, lat1]: LngLat, [lon2, lat2]: LngLat): number {
  const x = (lon2 - lon1) * RAD * Math.cos(((lat1 + lat2) / 2) * RAD)
  const y = (lat2 - lat1) * RAD
  return Math.hypot(x, y) * 3958.8
}

export function interpolate(xs: number[], ys: number[], x: number): number {
  if (x <= xs[0]) return ys[0]
  const last = xs.length - 1
  if (x >= xs[last]) return ys[last]
  let low = 0
  let high = last
  while (high - low > 1) {
    const middle = (low + high) >> 1
    if (xs[middle] <= x) low = middle
    else high = middle
  }
  const span = xs[high] - xs[low]
  return ys[low] + (span ? ((ys[high] - ys[low]) * (x - xs[low])) / span : 0)
}

/** Gives the position of the truck on a route for any hour after departure. */
export function truckTracker(route: TruckRoute): (hour: number) => LngLat {
  const path = route.sections.flatMap((section) => section.path)
  const drawn = [0]
  for (let i = 1; i < path.length; i++) {
    drawn.push(drawn[i - 1] + milesBetween(path[i - 1], path[i]))
  }
  const scale = route.miles / (drawn[drawn.length - 1] || 1)
  const miles = drawn.map((m) => m * scale)

  const moments = [
    ...route.checkpoints.map((c) => [c.hours_from_start, c.mile]),
    ...route.stops.flatMap((s) => [
      [s.hours_from_start, s.mile],
      [s.hours_from_start + s.duration_hours, s.mile],
    ]),
  ].sort((a, b) => a[0] - b[0])
  const hours = moments.map((m) => m[0])
  const marks = moments.map((m) => m[1])

  const lons = path.map((p) => p[0])
  const lats = path.map((p) => p[1])
  return (hour) => {
    const mile = interpolate(hours, marks, hour)
    return [interpolate(miles, lons, mile), interpolate(miles, lats, mile)]
  }
}

/** A place on each route that is far from the other routes, good for a label. */
export function labelPoints(routes: TruckRoute[]): LngLat[] {
  return routes.map((route) => {
    const others = routes.filter((r) => r !== route).flatMap((r) => r.checkpoints)
    let best = route.checkpoints[Math.floor(route.checkpoints.length / 2)]
    let bestDistance = -1
    for (const point of route.checkpoints.slice(1, -1)) {
      const distance = Math.min(
        ...others.map((o) => milesBetween([o.lon, o.lat], [point.lon, point.lat])),
      )
      if (distance > bestDistance && distance !== Infinity) {
        best = point
        bestDistance = distance
      }
    }
    return [best.lon, best.lat]
  })
}
