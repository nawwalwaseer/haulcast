import { useSyncExternalStore } from 'react'

/** Holds the slider hour outside React state, so playing it does not redraw the whole page. */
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

export function useHour(store: HourStore): number {
  return useSyncExternalStore(store.subscribe, store.get)
}
