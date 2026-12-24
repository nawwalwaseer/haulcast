// This file shows the map.
// It draws the routes, the checkpoints, the heatmap, the labels and the truck.

import 'maplibre-gl/dist/maplibre-gl.css'
import {
  type CanvasSource,
  type GeoJSONSource,
  LngLatBounds,
  Map as MapLibre,
  Marker,
  NavigationControl,
  Popup,
  setWorkerUrl,
} from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useEffect, useMemo, useRef, useState } from 'react'
import { formatDay, formatDuration, formatTime, zoneName } from '../lib/format'
import { labelPoints, truckTracker } from '../lib/geo'
import { HeatField } from '../lib/heatfield'
import type { HourStore } from '../lib/hourStore'
import { SIDE_PANEL, type SheetSize, isPhone, mapPadding } from '../lib/layout'
import { LEVELS, LEVEL_ORDER } from '../lib/levels'
import type { Checkpoint, HeatLayer, Plan } from '../types'

setWorkerUrl(workerUrl)

const STYLE_URL = 'https://tiles.openfreemap.org/styles/positron'
/** Tells the map which color to use for each risk level. */
const LEVEL_COLOR = [
  'match',
  ['get', 'level'],
  ...LEVEL_ORDER.flatMap((level) => [level, LEVELS[level].color]),
  '#777777',
] as unknown as string

interface Props {
  plan: Plan | null
  selectedId: string | null
  layer: HeatLayer
  hours: HourStore
  sheetSize: SheetSize
  openCheckpoint: number | null
  onSelectRoute: (id: string) => void
  onOpenCheckpoint: (index: number | null) => void
}

/** Each part below does one job, and runs again only when its own data changes. */
export default function MapView(props: Props) {
  const { plan, selectedId, layer, hours, openCheckpoint } = props
  const container = useRef<HTMLDivElement>(null)
  const [map, setMap] = useState<MapLibre | null>(null)
  const [supported] = useState(() => !!document.createElement('canvas').getContext('webgl2'))
  // Keep the newest props here, so map clicks never use old ones.
  const handlers = useRef(props)
  useEffect(() => {
    handlers.current = props
  })

  // Make the map one time, when the page opens. It starts with a view of the US.
  useEffect(() => {
    if (!supported) return
    const instance = new MapLibre({
      container: container.current!,
      style: STYLE_URL,
      bounds: [
        [-124, 25],
        [-67, 49],
      ],
      fitBoundsOptions: { padding: mapPadding(handlers.current.sheetSize) },
      attributionControl: { compact: true },
      dragRotate: false,
      pitchWithRotate: false,
    })
    instance.touchZoomRotate.disableRotation()
    instance.addControl(new NavigationControl({ showCompass: false }), 'top-right')
    instance.once('load', () => {
      const credits = container.current!.querySelector('.maplibregl-ctrl-attrib')
      if (isPhone()) credits?.classList.remove('maplibregl-compact-show')
      addLayers(instance)
      setMap(instance)
    })
    return () => {
      setMap(null)
      instance.remove()
    }
  }, [supported])

  // Handle clicks. A click on a route picks it. A click on a dot opens that checkpoint.
  useEffect(() => {
    if (!map) return
    const pick = (event: { features?: { properties: Record<string, unknown> }[] }) => {
      const feature = event.features?.[0]
      if (feature) handlers.current.onSelectRoute(String(feature.properties.route))
    }
    const openPoint = (event: { features?: { properties: Record<string, unknown> }[] }) => {
      const feature = event.features?.[0]
      if (!feature) return
      handlers.current.onSelectRoute(String(feature.properties.route))
      handlers.current.onOpenCheckpoint(Number(feature.properties.index))
    }
    const pointer = () => (map.getCanvas().style.cursor = 'pointer')
    const normal = () => (map.getCanvas().style.cursor = '')
    const subscriptions = [
      map.on('click', 'routes-hit', pick),
      map.on('click', 'points-selected', openPoint),
      map.on('click', 'points-other', openPoint),
      ...['routes-hit', 'points-selected', 'points-other'].flatMap((id) => [
        map.on('mouseenter', id, pointer),
        map.on('mouseleave', id, normal),
      ]),
    ]
    return () => subscriptions.forEach((subscription) => subscription.unsubscribe())
  }, [map])

  // When a new plan comes, draw its routes and dots, and zoom to show all of them.
  useEffect(() => {
    if (!map) return
    const routes = map.getSource<GeoJSONSource>('routes')!
    const points = map.getSource<GeoJSONSource>('points')!
    if (!plan) {
      routes.setData({ type: 'FeatureCollection', features: [] })
      points.setData({ type: 'FeatureCollection', features: [] })
      return
    }
    routes.setData({
      type: 'FeatureCollection',
      features: plan.routes.flatMap((route) =>
        route.sections.map((section) => ({
          type: 'Feature' as const,
          properties: { route: route.id, level: section.level },
          geometry: { type: 'LineString' as const, coordinates: section.path },
        })),
      ),
    })
    points.setData({
      type: 'FeatureCollection',
      features: plan.routes.flatMap((route) =>
        route.checkpoints.map((point, index) => ({
          type: 'Feature' as const,
          properties: { route: route.id, level: point.level, index },
          geometry: { type: 'Point' as const, coordinates: [point.lon, point.lat] },
        })),
      ),
    })
    const bounds = new LngLatBounds()
    plan.routes.forEach((r) => r.sections.forEach((s) => s.path.forEach((p) => bounds.extend(p))))
    const showAll = () => {
      const padding = mapPadding(handlers.current.sheetSize)
      map.fitBounds(bounds, { padding, duration: 900, maxZoom: 13 })
    }
    showAll()
    const sidePanel = window.matchMedia(SIDE_PANEL)
    const onLayoutChange = () => map.once('resize', showAll)
    sidePanel.addEventListener('change', onLayoutChange)
    return () => sidePanel.removeEventListener('change', onLayoutChange)
  }, [map, plan])

  // Make the chosen route thick and the other routes thin.
  useEffect(() => {
    if (!map) return
    const chosen = ['==', ['get', 'route'], selectedId ?? '']
    const others = ['!=', ['get', 'route'], selectedId ?? '']
    for (const id of ['routes-selected-edge', 'routes-selected', 'points-selected']) {
      map.setFilter(id, chosen as never)
    }
    for (const id of ['routes-other-edge', 'routes-other', 'points-other']) {
      map.setFilter(id, others as never)
    }
  }, [map, selectedId])

  // Draw the heatmap under the routes.
  // Paint it again each time the hour or the layer changes.
  const field = useMemo(() => (plan ? new HeatField(plan.heatmap, plan.routes) : null), [plan])
  useEffect(() => {
    if (!map || !field) return
    const canvas = document.createElement('canvas')
    canvas.width = field.width
    canvas.height = field.height
    const context = canvas.getContext('2d')!
    const image = context.createImageData(field.width, field.height)
    const paint = () => {
      field.draw(image.data, layer, hours.get())
      context.putImageData(image, 0, 0)
    }
    paint()
    map.addSource('heat', {
      type: 'canvas',
      canvas,
      coordinates: field.corners,
      animate: false,
    })
    map.addLayer(
      {
        id: 'heat',
        type: 'raster',
        source: 'heat',
        paint: { 'raster-fade-duration': 0, 'raster-resampling': 'linear' },
      },
      'routes-hit',
    )

    const source = map.getSource<CanvasSource>('heat')!
    let frame = 0
    const update = () => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => {
        paint()
        source.play()
        map.once('render', () => source.pause())
        map.triggerRepaint()
      })
    }
    const unsubscribe = hours.subscribe(update)
    return () => {
      unsubscribe()
      cancelAnimationFrame(frame)
      if (map.getLayer('heat')) map.removeLayer('heat')
      if (map.getSource('heat')) map.removeSource('heat')
    }
  }, [map, field, layer, hours])

  // Put a time label on each route, and a pin at the start and at the end.
  useEffect(() => {
    if (!map || !plan) return
    const positions = labelPoints(plan.routes)
    const markers = plan.routes.map((route, i) => {
      const element = document.createElement('button')
      element.type = 'button'
      element.className = 'bubble'
      element.dataset.selected = String(route.id === selectedId)
      element.style.setProperty('--level', LEVELS[route.worst_level].color)
      const time = formatDuration(route.travel_seconds)
      element.append(time)
      element.setAttribute(
        'aria-label',
        `Route via ${route.name}, ${time}, worst risk ${LEVELS[route.worst_level].name}`,
      )
      element.addEventListener('click', (event) => {
        event.stopPropagation()
        handlers.current.onSelectRoute(route.id)
      })
      return new Marker({ element, anchor: 'bottom' }).setLngLat(positions[i]).addTo(map)
    })
    const { checkpoints } = plan.routes[0]
    const ends = [checkpoints[0], checkpoints[checkpoints.length - 1]].map((point, i) => {
      const element = document.createElement('div')
      element.className = i ? 'pin pin-end' : 'pin'
      return new Marker({ element, anchor: i ? 'bottom' : 'center' })
        .setLngLat([point.lon, point.lat])
        .addTo(map)
    })
    return () => [...markers, ...ends].forEach((marker) => marker.remove())
  }, [map, plan, selectedId])

  const selected = plan?.routes.find((route) => route.id === selectedId) ?? null
  // Show the truck on the chosen route and move it when the hour changes.
  useEffect(() => {
    if (!map || !selected) return
    const locate = truckTracker(selected)
    const element = document.createElement('div')
    element.className = 'truck'
    element.innerHTML =
      '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 6.5h11v9.5h-11zM13.5 9.5h4l3.5 3.5v3h-7.5z"/><circle cx="7" cy="17" r="2"/><circle cx="17" cy="17" r="2"/></svg>'
    const marker = new Marker({ element }).setLngLat(locate(hours.get())).addTo(map)
    const unsubscribe = hours.subscribe(() => marker.setLngLat(locate(hours.get())))
    return () => {
      unsubscribe()
      marker.remove()
    }
  }, [map, selected, hours])

  // When a checkpoint is open, show its card and move the map to it.
  useEffect(() => {
    const point = openCheckpoint === null ? null : selected?.checkpoints[openCheckpoint]
    if (!map || !point) return
    const popup = new Popup({ offset: 12, maxWidth: '260px', focusAfterOpen: false })
      .setLngLat([point.lon, point.lat])
      .setDOMContent(checkpointCard(point))
      .addTo(map)
    let closing = false
    popup.on('close', () => {
      if (!closing) handlers.current.onOpenCheckpoint(null)
    })
    map.easeTo({ center: [point.lon, point.lat], padding: mapPadding(handlers.current.sheetSize), duration: 500 })
    return () => {
      closing = true
      popup.remove()
    }
  }, [map, selected, openCheckpoint])

  return (
    <div className="map" ref={container} role="region" aria-label="Route map">
      {!supported && <p className="map-failed">This browser cannot show the map.</p>}
    </div>
  )
}

/**
 * Add the empty lines and dots to the map. We fill them when a plan is ready.
 * One wide line cannot be seen. It makes the routes easier to tap.
 */
function addLayers(map: MapLibre) {
  const empty = { type: 'FeatureCollection' as const, features: [] }
  map.addSource('routes', { type: 'geojson', data: empty })
  map.addSource('points', { type: 'geojson', data: empty })
  const labels = map.getStyle().layers.find((layer) => layer.type === 'symbol')?.id
  const round = { 'line-cap': 'round', 'line-join': 'round' } as const
  const line = (id: string, color: string, width: number, opacity = 1) =>
    map.addLayer(
      {
        id,
        type: 'line',
        source: 'routes',
        layout: round,
        paint: { 'line-color': color, 'line-width': width, 'line-opacity': opacity },
      },
      labels,
    )
  line('routes-hit', '#000000', 22, 0)
  line('routes-other-edge', '#ffffff', 7)
  line('routes-other', LEVEL_COLOR, 4, 0.55)
  line('routes-selected-edge', '#1d2b45', 10)
  line('routes-selected', LEVEL_COLOR, 6)
  const circle = (id: string, small: number, large: number, opacity: number) =>
    map.addLayer({
      id,
      type: 'circle',
      source: 'points',
      paint: {
        'circle-color': LEVEL_COLOR,
        'circle-opacity': opacity,
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, small, 8, large],
        'circle-stroke-color': '#ffffff',
        'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 3, 1, 8, 2],
      },
    })
  circle('points-other', 1.6, 5, 0.85)
  circle('points-selected', 3, 8, 1)
}

/** Build the small card for a checkpoint, with the time, the weather and the cause of the risk. */
function checkpointCard(point: Checkpoint): HTMLElement {
  const card = document.createElement('div')
  card.className = 'point-card'
  const add = (tag: string, text: string, className = '') => {
    const element = document.createElement(tag)
    element.textContent = text
    element.className = className
    card.append(element)
    return element
  }
  const { name, text, tint } = LEVELS[point.level]
  const chip = add('span', name, 'chip')
  chip.style.color = text
  chip.style.background = tint
  add('strong', `${formatTime(point.eta, point.timezone)} ${zoneName(point.eta, point.timezone)}`)
  add('p', `${formatDay(point.eta, point.timezone)} · Mile ${Math.round(point.mile)}`)
  const rows = [
    ['Wind', `${Math.round(point.wind)} mph`],
    ['Gusts', `${Math.round(point.gust)} mph`],
    ['Rain', `${point.rain.toFixed(2)} in/hr`],
    ['Snow', `${point.snow.toFixed(1)} in/hr`],
  ]
  const list = document.createElement('dl')
  for (const [label, value] of rows) {
    const term = document.createElement('dt')
    const detail = document.createElement('dd')
    term.textContent = label
    detail.textContent = value
    list.append(term, detail)
  }
  card.append(list)
  if (point.reasons.length) add('p', `Cause: ${point.reasons.join(', ')}`, 'point-cause')
  return card
}
