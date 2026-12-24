// This is the main page. It joins the form, the map, the route cards and the forecast bar.
// It also remembers the trip, the chosen route and the open checkpoint.

import { Suspense, lazy, useRef, useState } from 'react'
import { planTrip } from './api'
import { ForecastBar } from './components/ForecastBar'
import { Icon } from './components/Icon'
import { RouteCard } from './components/RouteCard'
import { Sheet } from './components/Sheet'
import { TripForm } from './components/TripForm'
import { createHourStore } from './lib/hourStore'
import { type SheetSize, isPhone } from './lib/layout'
import type { HeatLayer, Plan, TripRequest } from './types'

/** The map code is big, so we load it on its own. The form shows up first. */
const MapView = lazy(() => import('./components/MapView'))

/** The whole page. */
export default function App() {
  const [trip, setTrip] = useState<TripRequest | null>(null)
  const [plan, setPlan] = useState<Plan | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [checkpoint, setCheckpoint] = useState<number | null>(null)
  const [layer, setLayer] = useState<HeatLayer>('risk')
  const [editing, setEditing] = useState(true)
  const [size, setSize] = useState<SheetSize>('half')
  const [hours] = useState(createHourStore)
  const request = useRef<AbortController | null>(null)

  /**
   * Runs when the user asks for routes.
   * If an older search is still running, we stop it. Then we show the best route first.
   */
  async function submit(next: TripRequest) {
    request.current?.abort()
    const controller = new AbortController()
    request.current = controller
    setTrip(next)
    setBusy(true)
    setError('')
    try {
      const result = await planTrip(next, controller.signal)
      const best = result.routes.find((route) => route.rank === 1)!
      hours.set(0)
      setCheckpoint(null)
      setSelectedId(best.id)
      setPlan(result)
      setEditing(false)
      setSize('peek')
    } catch (problem) {
      if (controller.signal.aborted) return
      setError((problem as Error).message)
    }
    if (request.current === controller) setBusy(false)
  }

  /** Runs when the user picks a route on the map or in the list. */
  function selectRoute(id: string) {
    if (id === selectedId) return
    setSelectedId(id)
    setCheckpoint(null)
  }

  /**
   * Open one checkpoint and move the time to when the truck gets there.
   * On a phone, make the panel small so the map can be seen.
   */
  function openCheckpoint(index: number | null) {
    setCheckpoint(index)
    if (index === null) return
    const point = plan?.routes.find((route) => route.id === selectedId)?.checkpoints[index]
    if (point) hours.set(Math.min(plan!.heatmap.hours, point.hours_from_start))
    if (isPhone()) setSize('peek')
  }

  // Best route first. If the backend picked no route, we show "Do not travel".
  const routes = plan ? [...plan.routes].sort((a, b) => a.rank - b.rank) : []
  const selected = plan?.routes.find((route) => route.id === selectedId)
  const blocked = plan !== null && plan.recommendation.route_id === null

  return (
    <div className="app" data-planned={plan !== null} data-editing={editing} data-size={size}>
      <Suspense fallback={<div className="map" />}>
        <MapView
          plan={plan}
          selectedId={selectedId}
          layer={layer}
          hours={hours}
          sheetSize={size}
          openCheckpoint={checkpoint}
          onSelectRoute={selectRoute}
          onOpenCheckpoint={openCheckpoint}
        />
      </Suspense>

      {trip && plan && !editing && (
        <button type="button" className="trip-summary" onClick={() => setEditing(true)}>
          <span>
            <strong>
              {trip.origin.name} to {trip.destination.name}
            </strong>
            <small>
              {plan.load_lb.toLocaleString('en-US')} lb, checked every {plan.interval_miles} mi
            </small>
          </span>
          <Icon name="edit" />
          <span className="visually-hidden">Change trip</span>
        </button>
      )}

      <Sheet size={size} onSize={setSize}>
        <header className="brand">
          <img src="/favicon.svg" alt="" width="28" height="28" />
          <h1>Haulcast</h1>
          <p>Truck routes checked against the weather</p>
        </header>
        <div className="trip-area">
          <TripForm busy={busy} onSubmit={submit} />
        </div>

        <div aria-live="polite">
          {error && (
            <p className="banner banner-error" role="alert">
              <Icon name="alert" /> <span>{error}</span>
            </p>
          )}
          {busy && <Loading />}
        </div>

        {plan && !busy && (
          <section className="results" aria-label="Routes">
            <div className={blocked ? 'banner banner-stop' : 'banner'}>
              <Icon name={blocked ? 'alert' : 'check'} />
              <div>
                <h2>
                  {blocked
                    ? 'Do not travel'
                    : `Take ${routes[0].name.split(', ').slice(0, 2).join(' and ')}`}
                </h2>
                <p>{plan.recommendation.reason}</p>
              </div>
            </div>
            {plan.notices.map((notice) => (
              <p key={notice} className="notice">
                {notice}
              </p>
            ))}
            <ul className="routes">
              {routes.map((route) => (
                <RouteCard
                  key={route.id}
                  route={route}
                  best={route.id === plan.recommendation.route_id}
                  selected={route.id === selectedId}
                  openMile={checkpoint === null ? null : (selected?.checkpoints[checkpoint].mile ?? null)}
                  onSelect={() => selectRoute(route.id)}
                  onOpenCheckpoint={openCheckpoint}
                />
              ))}
            </ul>
            <p className="source">
              Weather by Open-Meteo. Routes by Valhalla with OpenStreetMap data. Always follow posted
              truck limits and official warnings.
            </p>
          </section>
        )}
      </Sheet>

      {plan && <ForecastBar key={plan.departure} plan={plan} store={hours} layer={layer} onLayer={setLayer} />}
    </div>
  )
}

/** The message and grey boxes the user sees while we look for routes. */
function Loading() {
  return (
    <div className="loading">
      <p>Finding truck routes and checking the weather. This takes 5 to 20 seconds.</p>
      <span />
      <span />
      <span />
    </div>
  )
}
