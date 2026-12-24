// This file handles the size of the panel on phones and big screens.

/** The phone panel can be small, half or almost full screen. */
export type SheetSize = 'peek' | 'half' | 'full'

const PEEK = 172
export const SIDE_PANEL = '(min-width: 860px), (min-width: 640px) and (max-height: 500px)'

/**
 * True on a phone held upright. Then the panel sits at the bottom.
 * On wide screens and sideways phones, the panel is at the side.
 */
export const isPhone = () => !window.matchMedia(SIDE_PANEL).matches

/** How tall the phone panel is for each size, in pixels. */
export function sheetHeight(size: SheetSize): number {
  if (size === 'peek') return PEEK
  return Math.round(window.innerHeight * (size === 'half' ? 0.5 : 0.88))
}

/**
 * Find how much of the map is covered by the panels.
 * The map then puts the route in the part you can see.
 */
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
