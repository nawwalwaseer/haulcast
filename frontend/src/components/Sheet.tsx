// This is the panel that holds the form and the routes.

import { type ReactNode, useEffect, useRef, useState } from 'react'
import { type SheetSize, sheetHeight } from '../lib/layout'

interface Props {
  size: SheetSize
  onSize: (size: SheetSize) => void
  children: ReactNode
}

/**
 * On a big screen it sits at the side.
 * On a phone it sits at the bottom, and the user can drag it up and down.
 */
export function Sheet({ size, onSize, children }: Props) {
  const panel = useRef<HTMLElement>(null)
  const drag = useRef<{ startY: number; startHeight: number; moved: boolean } | null>(null)
  const [height, setHeight] = useState<number | null>(null)

  // Tell the page styles how tall the panel is now.
  useEffect(() => {
    const apply = () => {
      document.documentElement.style.setProperty('--sheet', `${height ?? sheetHeight(size)}px`)
    }
    apply()
    window.addEventListener('resize', apply)
    return () => window.removeEventListener('resize', apply)
  }, [height, size])

  /** When the user lets go, move the panel to the closest size. */
  function release() {
    const moved = drag.current?.moved
    drag.current = null
    if (!moved || height === null) return
    const sizes: SheetSize[] = ['peek', 'half', 'full']
    const distance = (s: SheetSize) => Math.abs(sheetHeight(s) - height)
    onSize(sizes.reduce((a, b) => (distance(b) < distance(a) ? b : a)))
    setHeight(null)
  }

  return (
    <aside className="sheet" ref={panel} data-dragging={height !== null}>
      <button
        type="button"
        className="sheet-handle"
        aria-label={size === 'full' ? 'Make the panel smaller' : 'Make the panel bigger'}
        onPointerDown={(event) => {
          event.currentTarget.setPointerCapture(event.pointerId)
          drag.current = {
            startY: event.clientY,
            startHeight: panel.current!.offsetHeight,
            moved: false,
          }
        }}
        onPointerMove={(event) => {
          const start = drag.current
          if (!start) return
          const change = start.startY - event.clientY
          if (Math.abs(change) > 4) start.moved = true
          if (start.moved) {
            const next = start.startHeight + change
            setHeight(Math.min(window.innerHeight * 0.92, Math.max(120, next)))
          }
        }}
        onPointerUp={release}
        onPointerCancel={release}
        onClick={(event) => {
          if (event.detail === 0 || height === null) {
            onSize(size === 'peek' ? 'half' : size === 'half' ? 'full' : 'peek')
          }
        }}
      />
      <div className="sheet-scroll">{children}</div>
    </aside>
  )
}
