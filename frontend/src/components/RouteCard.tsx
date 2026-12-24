// This is the card for one route in the list.

import { formatDay, formatDuration, formatMiles, formatTime, zoneName } from '../lib/format'
import { LEVELS, LEVEL_ORDER } from '../lib/levels'
import type { TruckRoute } from '../types'
import { Icon } from './Icon'
import { RiskChip } from './RiskChip'
import { Timeline } from './Timeline'

interface Props {
  route: TruckRoute
  best: boolean
  selected: boolean
  openMile: number | null
  onSelect: () => void
  onOpenCheckpoint: (index: number) => void
}

/**
 * Shows the time, the miles, the arrival and the risk of a route.
 * If the route is chosen, it opens and shows the checkpoints too.
 */
export function RouteCard({ route, best, selected, openMile, onSelect, onOpenCheckpoint }: Props) {
  const end = route.checkpoints[route.checkpoints.length - 1]
  const restSeconds = route.travel_seconds - route.drive_seconds
  return (
    <li className="route" data-selected={selected}>
      <button type="button" className="route-head" aria-expanded={selected} onClick={onSelect}>
        <span className="route-top">
          <strong className="route-time">{formatDuration(route.travel_seconds)}</strong>
          <span className="route-miles">{formatMiles(route.miles)}</span>
          {best && (
            <span className="best">
              <Icon name="check" size={14} /> Best route
            </span>
          )}
        </span>
        <span className="route-name">via {route.name}</span>
        <span className="route-arrival">
          Arrives {formatDay(route.arrival, end.timezone)}, {formatTime(route.arrival, end.timezone)}{' '}
          {zoneName(route.arrival, end.timezone)}
        </span>
        <RiskBar route={route} />
        <span className="route-risk">
          <span>Worst</span> <RiskChip level={route.worst_level} />
          <span className="route-average">Average {route.average_risk.toFixed(1)} of 4</span>
        </span>
      </button>
      {selected && (
        <div className="route-body">
          <dl className="totals">
            <div>
              <dt>Driving</dt>
              <dd>{formatDuration(route.drive_seconds)}</dd>
            </div>
            <div>
              <dt>Rest</dt>
              <dd>{restSeconds ? formatDuration(restSeconds) : 'None'}</dd>
            </div>
            {LEVEL_ORDER.filter((level) => route.miles_by_level[level] >= 0.5).map((level) => (
              <div key={level}>
                <dt>
                  <i style={{ background: LEVELS[level].color }} /> {LEVELS[level].name}
                </dt>
                <dd>{formatMiles(route.miles_by_level[level])}</dd>
              </div>
            ))}
          </dl>
          <Timeline route={route} openMile={openMile} onOpen={onOpenCheckpoint} />
        </div>
      )}
    </li>
  )
}

/**
 * The colored bar that shows the risk from start to end.
 * Each color is as long as the miles with that risk.
 */
function RiskBar({ route }: { route: TruckRoute }) {
  const marks = route.checkpoints
  const stops = marks.flatMap((point, i) => {
    const start = i ? (marks[i - 1].mile + point.mile) / 2 : 0
    const end = i + 1 < marks.length ? (point.mile + marks[i + 1].mile) / 2 : route.miles
    const color = LEVELS[point.level].color
    return [start, end].map((mile) => `${color} ${((mile / route.miles) * 100).toFixed(2)}%`)
  })
  return (
    <span
      className="risk-bar"
      role="img"
      aria-label="Risk from start to destination"
      style={{ background: `linear-gradient(to right, ${stops.join(', ')})` }}
    />
  )
}
