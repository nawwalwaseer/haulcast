// This is the form where the user enters the trip.

import { useState } from 'react'
import { toInputValue } from '../lib/format'
import type { Place, TripRequest } from '../types'
import { Icon } from './Icon'
import { PlaceInput } from './PlaceInput'

const INTERVALS = [10, 25, 50]
const DAY = 24 * 3600 * 1000

/** Make a place for the example trips below. */
const city = (name: string, state: string, lat: number, lon: number): Place => ({
  label: `${name}, ${state}`,
  name,
  detail: state,
  lat,
  lon,
})

/** Trips the user can try with one click. */
const EXAMPLES: [Place, Place][] = [
  [city('Chicago', 'Illinois', 41.87556, -87.62442), city('Denver', 'Colorado', 39.73924, -104.98486)],
  [city('Dallas', 'Texas', 32.77627, -96.79686), city('Atlanta', 'Georgia', 33.74899, -84.39026)],
  [city('Seattle', 'Washington', 47.60383, -122.33006), city('Boise', 'Idaho', 43.61656, -116.20084)],
]

interface Props {
  busy: boolean
  onSubmit: (trip: TripRequest) => void
}

/** Asks for the start, destination, departure, load and how often to check the weather. */
export function TripForm({ busy, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | null>(null)
  const [destination, setDestination] = useState<Place | null>(null)
  const [departAt, setDepartAt] = useState('')
  const [load, setLoad] = useState('42000')
  const [interval, setInterval] = useState(25)
  const [rest, setRest] = useState(true)
  const [problem, setProblem] = useState('')
  const [limits] = useState(() => ({
    min: toInputValue(new Date(Date.now() - DAY)),
    max: toInputValue(new Date(Date.now() + 10 * DAY)),
  }))

  /**
   * Check the form first. If something is missing, say what it is.
   * If all is fine, send the trip.
   */
  function submit(from = origin, to = destination) {
    const pounds = Number(load.replace(/,/g, ''))
    if (!from || !to) {
      return setProblem('Choose a start and a destination from the suggestions.')
    }
    if (load.trim() === '' || !(pounds >= 0 && pounds <= 80_000)) {
      return setProblem('Enter a load weight from 0 to 80,000 lb.')
    }
    setProblem('')
    onSubmit({
      origin: from,
      destination: to,
      load_lb: pounds,
      interval_miles: interval,
      departure: departAt || null,
      include_rest: rest,
    })
  }

  return (
    <form
      className="trip-form"
      onSubmit={(event) => {
        event.preventDefault()
        submit()
      }}
    >
      <div className="stops">
        <span className="stops-line" aria-hidden="true" />
        <PlaceInput label="Start" placeholder="Choose a start" value={origin} onChange={setOrigin} />
        <PlaceInput
          label="Destination"
          placeholder="Choose a destination"
          value={destination}
          onChange={setDestination}
        />
        <button
          type="button"
          className="icon-button stops-swap"
          aria-label="Swap start and destination"
          onClick={() => {
            setOrigin(destination)
            setDestination(origin)
          }}
        >
          <Icon name="swap" />
        </button>
      </div>

      <div className="fields">
        <label className="field">
          <span>Departure</span>
          <select
            value={departAt ? 'at' : 'now'}
            onChange={(event) =>
              setDepartAt(
                event.target.value === 'at' ? toInputValue(new Date(Date.now() + 3600_000)) : '',
              )
            }
          >
            <option value="now">Leave now</option>
            <option value="at">Depart at</option>
          </select>
        </label>
        <label className="field">
          <span>Load weight (lb)</span>
          <input
            inputMode="numeric"
            value={load}
            maxLength={7}
            onChange={(event) => setLoad(event.target.value.replace(/[^\d,]/g, ''))}
          />
        </label>
        {departAt && (
          <label className="field field-wide">
            <span>Date and time where the trip starts</span>
            <input
              type="datetime-local"
              required
              value={departAt}
              min={limits.min}
              max={limits.max}
              onChange={(event) => event.target.value && setDepartAt(event.target.value)}
            />
          </label>
        )}
        <fieldset className="field">
          <legend>Check weather every</legend>
          <div className="segments">
            {INTERVALS.map((miles) => (
              <label key={miles}>
                <input
                  type="radio"
                  name="interval"
                  checked={interval === miles}
                  onChange={() => setInterval(miles)}
                />
                <span>{miles} mi</span>
              </label>
            ))}
          </div>
        </fieldset>
        <label className="switch">
          <input type="checkbox" checked={rest} onChange={(event) => setRest(event.target.checked)} />
          <span>Add driver rest</span>
          <small>10 h after 11 h driving</small>
        </label>
      </div>

      {problem && (
        <p className="form-problem" role="alert">
          {problem}
        </p>
      )}
      <button className="primary" disabled={busy}>
        {busy ? 'Checking routes…' : 'Find the safest route'}
      </button>
      {!origin && !destination && (
        <div className="examples">
          <span>Try</span>
          {EXAMPLES.map(([from, to]) => (
            <button
              type="button"
              key={from.name}
              onClick={() => {
                setOrigin(from)
                setDestination(to)
                submit(from, to)
              }}
            >
              {from.name} to {to.name}
            </button>
          ))}
        </div>
      )}
    </form>
  )
}
