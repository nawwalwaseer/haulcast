// This is the list of checkpoints inside a route card.

import { formatDay, formatDuration, formatTime, zoneName } from '../lib/format'
import { LEVELS } from '../lib/levels'
import type { Checkpoint, TruckRoute } from '../types'
import { Icon } from './Icon'
import { RiskChip } from './RiskChip'

interface Props {
  route: TruckRoute
  openMile: number | null
  onOpen: (index: number) => void
}

/** The day and time zone of a checkpoint. We show it again only when it changes. */
const dayOf = (point: Checkpoint) =>
  `${formatDay(point.eta, point.timezone)}, ${zoneName(point.eta, point.timezone)}`

/**
 * Shows each checkpoint with its time, weather and risk.
 * Breaks and rests are shown between the checkpoints.
 */
export function Timeline({ route, openMile, onOpen }: Props) {
  const points = route.checkpoints
  const nameOf = (index: number) => {
    if (index === 0) return 'Start'
    return index === points.length - 1 ? 'Arrive' : `Mile ${Math.round(points[index].mile)}`
  }

  return (
    <ol className="timeline" aria-label="Weather checkpoints">
      {points.map((point, index) => {
        const before = points[index - 1]
        const day = dayOf(point)
        const stops = before
          ? route.stops.filter((stop) => stop.mile > before.mile && stop.mile <= point.mile)
          : []
        return (
          <li key={point.mile}>
            {stops.map((stop) => (
              <p key={stop.mile} className="timeline-rest">
                <Icon name={stop.kind === 'rest' ? 'bed' : 'clock'} size={16} />
                {stop.kind === 'rest' ? 'Off-duty rest' : 'Break'},{' '}
                {formatDuration(stop.duration_hours * 3600)}
              </p>
            ))}
            {(!before || dayOf(before) !== day) && <p className="timeline-day">{day}</p>}
            <button
              type="button"
              className="checkpoint"
              aria-pressed={openMile === point.mile}
              onClick={() => onOpen(index)}
            >
              <i className="checkpoint-dot" style={{ background: LEVELS[point.level].color }} />
              <span className="checkpoint-when">
                <strong>{formatTime(point.eta, point.timezone)}</strong>
                <small>{nameOf(index)}</small>
              </span>
              <span className="checkpoint-weather">
                <span title="Wind">
                  <Icon name="wind" size={14} /> {Math.round(point.wind)} mph
                </span>
                {point.rain >= 0.005 && (
                  <span title="Rain">
                    <Icon name="rain" size={14} /> {point.rain.toFixed(2)}″
                  </span>
                )}
                {point.snow >= 0.05 && (
                  <span title="Snow">
                    <Icon name="snow" size={14} /> {point.snow.toFixed(1)}″
                  </span>
                )}
              </span>
              <RiskChip level={point.level} />
            </button>
          </li>
        )
      })}
    </ol>
  )
}
