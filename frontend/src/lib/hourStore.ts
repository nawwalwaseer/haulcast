// This file remembers which hour the slider is on.
// The map, the truck and the forecast bar all read it.

import { useSyncExternalStore } from 'react'

/**
 * Keep the hour here and not in the page state.
 * Then moving the slider does not draw the whole page again, so it stays fast.
 */
export function createHourStore() {
  let hour = 0
  const listeners = new Set<() => void>()
  return {
    get: () => hour,
    set(next: number) {
      hour = next
      listeners.forEach((listener) => listener())
    },
    subscribe(listener: () => void) {
      listeners.add(listener)
      return () => void listeners.delete(listener)
    },
  }
}

export type HourStore = ReturnType<typeof createHourStore>

/** Read the hour inside a component and update when it changes. */
export function useHour(store: HourStore): number {
  return useSyncExternalStore(store.subscribe, store.get)
}
