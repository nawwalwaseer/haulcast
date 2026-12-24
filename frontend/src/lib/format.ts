// This file turns numbers and dates into easy text.

/** Change seconds into text, like "2 h 15 min". */
export function formatDuration(seconds: number): string {
  const minutes = Math.round(seconds / 60)
  const hours = Math.floor(minutes / 60)
  if (hours === 0) return `${minutes} min`
  return minutes % 60 ? `${hours} h ${minutes % 60} min` : `${hours} h`
}

/** Change miles into text, like "1,004 mi". */
export function formatMiles(miles: number): string {
  return `${Math.round(miles).toLocaleString('en-US')} mi`
}

/** Write a date in the time zone we ask for. The next two functions use this. */
function format(time: string | number, timeZone: string, options: Intl.DateTimeFormatOptions) {
  return new Intl.DateTimeFormat('en-US', { timeZone, ...options }).format(new Date(time))
}

/** Only the time, like "3:45 PM". */
export function formatTime(time: string | number, timeZone: string): string {
  return format(time, timeZone, { hour: 'numeric', minute: '2-digit' })
}

/** Only the day, like "Fri, Dec 25". */
export function formatDay(time: string | number, timeZone: string): string {
  return format(time, timeZone, { weekday: 'short', month: 'short', day: 'numeric' })
}

/** The short name of the time zone, like "CST". */
export function zoneName(time: string | number, timeZone: string): string {
  const parts = new Intl.DateTimeFormat('en-US', { timeZone, timeZoneName: 'short' })
  return parts.formatToParts(new Date(time)).find((p) => p.type === 'timeZoneName')?.value ?? ''
}

/**
 * Write a date the way the date box in the form needs it.
 * It uses the time zone of this phone or computer.
 */
export function toInputValue(date: Date): string {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 16)
}
