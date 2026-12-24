// This file talks to our backend.
// It has two calls: search for a place and plan a trip.

import type { Place, Plan, TripRequest } from './types'

/**
 * Send a request and give the answer back.
 * If something goes wrong, show a message that the user can understand.
 */
async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, init)
  } catch (error) {
    if ((error as Error).name === 'AbortError') throw error
    throw new Error('No connection. Check your internet and try again.')
  }
  const body = await response.json().catch(() => null)
  if (!response.ok || !body) {
    throw new Error(body?.error ?? 'Something went wrong. Please try again.')
  }
  return body
}

/** Get the places that match what the user typed. */
export async function searchPlaces(text: string, signal: AbortSignal): Promise<Place[]> {
  const url = `/api/places?q=${encodeURIComponent(text)}`
  return (await request<{ places: Place[] }>(url, { signal })).places
}

/** Send the trip details and get back the routes, the risk and the heatmap. */
export function planTrip(trip: TripRequest, signal: AbortSignal): Promise<Plan> {
  const point = ({ lat, lon }: Place) => ({ lat, lon })
  return request<Plan>('/api/plan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      ...trip,
      origin: point(trip.origin),
      destination: point(trip.destination),
    }),
    signal,
  })
}
