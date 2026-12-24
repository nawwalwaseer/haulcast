// This is the bar at the bottom of the map.
// It has the play button, the time slider and the weather buttons.

import { useEffect, useState } from 'react'
import { formatDay, formatTime, zoneName } from '../lib/format'
import { RAMPS } from '../lib/heatfield'
import { type HourStore, useHour } from '../lib/hourStore'
import { LEVELS, LEVEL_ORDER } from '../lib/levels'
import type { HeatLayer, Plan } from '../types'
import { Icon } from './Icon'

/** The four weather buttons and their units. */
const LAYERS: { id: HeatLayer; name: string; unit: string }[] = [
  { id: 'risk', name: 'Risk', unit: '' },
  { id: 'wind', name: 'Wind', unit: 'mph' },
  { id: 'rain', name: 'Rain', unit: 'in/hr' },
  { id: 'snow', name: 'Snow', unit: 'in/hr' },
]
/** When playing, 4 hours of weather pass every second. */
const HOURS_PER_SECOND = 4

interface Props {
  plan: Plan
  store: HourStore
  layer: HeatLayer
  onLayer: (layer: HeatLayer) => void
}

/** Shows the bar and moves the time for the whole map. */
export function ForecastBar({ plan, store, layer, onLayer }: Props) {
  const hour = useHour(store)
  const [playing, setPlaying] = useState(false)
  const { hours } = plan.heatmap

  // While playing, move the time forward a little on every frame.
  // Stop at the last hour.
  useEffect(() => {
    if (!playing) return
    let previous = performance.now()
    let frame = requestAnimationFrame(function step(now) {
      const next = store.get() + ((now - previous) / 1000) * HOURS_PER_SECOND
      previous = now
      store.set(Math.min(hours, next))
      if (next >= hours) setPlaying(false)
      else frame = requestAnimationFrame(step)
    })
    return () => cancelAnimationFrame(frame)
  }, [playing, store, hours])

  const time = Date.parse(plan.departure) + hour * 3600_000
  const label = `${formatDay(time, plan.timezone)}, ${formatTime(time, plan.timezone)}`
  const offset = hour === 0 ? 'Departure' : `+${Math.round(hour * 10) / 10} h`

  return (
    <section className="forecast" aria-label="Weather forecast">
      <div className="forecast-top">
        <button
          type="button"
          className="play"
          aria-label={playing ? 'Pause forecast' : 'Play forecast'}
          onClick={() => {
            if (!playing && store.get() >= hours) store.set(0)
            setPlaying(!playing)
          }}
        >
          <Icon name={playing ? 'pause' : 'play'} />
        </button>
        <p className="forecast-time">
          <strong>{label}</strong>
          <span>
            {zoneName(time, plan.timezone)} · {offset}
          </span>
        </p>
        <div className="segments" role="group" aria-label="Weather layer">
          {LAYERS.map(({ id, name }) => (
            <button type="button" key={id} aria-pressed={layer === id} onClick={() => onLayer(id)}>
              {name}
            </button>
          ))}
        </div>
      </div>
      <input
        type="range"
        min={0}
        max={hours}
        step={0.25}
        value={hour}
        aria-label="Forecast hour"
        aria-valuetext={label}
        style={{ '--filled': `${(hour / hours) * 100}%` } as React.CSSProperties}
        onChange={(event) => {
          setPlaying(false)
          store.set(Number(event.target.value))
        }}
      />
      <div className="ticks" aria-hidden="true">
        {[0, 12, 24, 36, 48].map((tick) => (
          <span key={tick}>{tick}h</span>
        ))}
      </div>
      <Legend layer={layer} />
    </section>
  )
}

/** Shows what the colors mean for the chosen layer. */
function Legend({ layer }: { layer: HeatLayer }) {
  if (layer === 'risk') {
    return (
      <ul className="legend">
        {LEVEL_ORDER.map((level) => (
          <li key={level}>
            <i style={{ background: LEVELS[level].color }} />
            {LEVELS[level].name}
          </li>
        ))}
      </ul>
    )
  }
  const ramp = RAMPS[layer]
  const colors = ramp.map(([, [r, g, b, a]]) => `rgb(${r} ${g} ${b} / ${a})`)
  return (
    <div className="legend-scale">
      <i style={{ background: `linear-gradient(to right, ${colors.join(', ')})` }} />
      <p>
        {ramp.map(([stop], i) => (
          <span key={stop}>
            {stop}
            {i === ramp.length - 1 && `+ ${LAYERS.find((l) => l.id === layer)!.unit}`}
          </span>
        ))}
      </p>
    </div>
  )
}
