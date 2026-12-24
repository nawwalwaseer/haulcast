export function formatDuration(seconds: number): string {
  const minutes = Math.round(seconds / 60)
  const hours = Math.floor(minutes / 60)
  if (hours === 0) return `${minutes} min`
  return minutes % 60 ? `${hours} h ${minutes % 60} min` : `${hours} h`
}

export function formatMiles(miles: number): string {
  return `${Math.round(miles).toLocaleString('en-US')} mi`
}

function format(time: string | number, timeZone: string, options: Intl.DateTimeFormatOptions) {
  return new Intl.DateTimeFormat('en-US', { timeZone, ...options }).format(new Date(time))
}

export function formatTime(time: string | number, timeZone: string): string {
  return format(time, timeZone, { hour: 'numeric', minute: '2-digit' })
}

export function formatDay(time: string | number, timeZone: string): string {
  return format(time, timeZone, { weekday: 'short', month: 'short', day: 'numeric' })
}

export function zoneName(time: string | number, timeZone: string): string {
  const parts = new Intl.DateTimeFormat('en-US', { timeZone, timeZoneName: 'short' })
  return parts.formatToParts(new Date(time)).find((p) => p.type === 'timeZoneName')?.value ?? ''
}

/** A date as the value of a datetime-local input, in the time zone of this device. */
export function toInputValue(date: Date): string {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 16)
}
