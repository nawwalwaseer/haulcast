// This is the search box for the start and the destination.
// It shows places while the user types.

import { useEffect, useId, useRef, useState } from 'react'
import { searchPlaces } from '../api'
import type { Place } from '../types'
import { Icon } from './Icon'

interface Props {
  label: string
  placeholder: string
  value: Place | null
  onChange: (place: Place | null) => void
}

/** The box and the list of places under it. It works with a mouse, touch or the keyboard. */
export function PlaceInput({ label, placeholder, value, onChange }: Props) {
  const [text, setText] = useState(value?.label ?? '')
  const [places, setPlaces] = useState<Place[]>([])
  const [message, setMessage] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const input = useRef<HTMLInputElement>(null)
  const list = useId()

  // If the place changes from outside, like with the swap button, update the text too.
  const [shown, setShown] = useState(value)
  if (value !== shown) {
    setShown(value)
    if (value) setText(value.label)
  }

  const query = text.trim()
  const searching = open && !value && query.length >= 2

  // Wait a moment after the last key, then search.
  // This way we do not send a request for every letter.
  useEffect(() => {
    if (!searching) return
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const found = await searchPlaces(query, controller.signal)
        setPlaces(found)
        setActive(0)
        setMessage(found.length ? '' : 'No places found')
      } catch (error) {
        if (controller.signal.aborted) return
        setPlaces([])
        setMessage((error as Error).message)
      }
    }, 220)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [query, searching])

  /** The user picked a place from the list. */
  function choose(place: Place) {
    onChange(place)
    setText(place.label)
    setOpen(false)
  }

  /** The user changed the text, so the old place is not chosen any more. */
  function edit(next: string) {
    setText(next)
    setOpen(true)
    if (value) onChange(null)
    if (next.trim().length < 2) {
      setPlaces([])
      setMessage('')
    }
  }

  /** Up and down keys move in the list. Enter picks a place and Escape closes the list. */
  function onKeyDown(event: React.KeyboardEvent) {
    if (event.key === 'Escape') setOpen(false)
    if (!searching || !places.length) return
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      const step = event.key === 'ArrowDown' ? 1 : -1
      setActive((active + step + places.length) % places.length)
    }
    if (event.key === 'Enter') {
      event.preventDefault()
      choose(places[active])
    }
  }

  const visible = searching && (places.length > 0 || message !== '')
  return (
    <div className="place">
      <input
        ref={input}
        role="combobox"
        aria-label={label}
        aria-expanded={visible}
        aria-controls={list}
        aria-autocomplete="list"
        aria-activedescendant={visible && places.length ? `${list}-${active}` : undefined}
        placeholder={placeholder}
        autoComplete="off"
        spellCheck={false}
        value={text}
        onChange={(event) => edit(event.target.value)}
        onFocus={(event) => {
          setOpen(true)
          event.target.select()
        }}
        onBlur={() => setOpen(false)}
        onKeyDown={onKeyDown}
      />
      {text && (
        <button
          type="button"
          className="icon-button place-clear"
          aria-label={`Clear ${label.toLowerCase()}`}
          onClick={() => {
            edit('')
            input.current?.focus()
          }}
        >
          <Icon name="close" size={16} />
        </button>
      )}
      <ul id={list} role="listbox" aria-label={`${label} suggestions`} hidden={!visible}>
        {places.map((place, index) => (
          <li
            key={place.label}
            id={`${list}-${index}`}
            role="option"
            aria-selected={index === active}
            onPointerDown={(event) => event.preventDefault()}
            onClick={() => choose(place)}
            onPointerMove={() => setActive(index)}
          >
            <strong>{place.name}</strong>
            <span>{place.detail}</span>
          </li>
        ))}
        {!places.length && message && <li className="place-message">{message}</li>}
      </ul>
    </div>
  )
}
