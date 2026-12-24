export type SheetSize = 'peek' | 'half' | 'full'

const PEEK = 172
export const SIDE_PANEL = '(min-width: 860px), (min-width: 640px) and (max-height: 500px)'

/** Phones use a bottom sheet. Wide screens and sideways phones use a side panel. */
export const isPhone = () => !window.matchMedia(SIDE_PANEL).matches

export function sheetHeight(size: SheetSize): number {
  if (size === 'peek') return PEEK
  return Math.round(window.innerHeight * (size === 'half' ? 0.5 : 0.88))
}

/** Space the panels cover, so the map can centre things in the part that is visible. */
export function mapPadding(size: SheetSize) {
  if (!isPhone()) {
    const panel = document.querySelector<HTMLElement>('.sheet')?.offsetWidth ?? 0
    const short = window.innerHeight <= 500
    return { top: short ? 40 : 60, right: 70, bottom: short ? 170 : 210, left: panel + 40 }
  }
  const forecast = size === 'peek' ? 168 : 0
  const sheet = Math.min(sheetHeight(size), window.innerHeight * 0.5)
  return { top: 96, right: 64, bottom: sheet + forecast + 30, left: 36 }
}
