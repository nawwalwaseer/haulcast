import { LEVELS } from '../lib/levels'
import type { LevelIndex } from '../types'

export function RiskChip({ level }: { level: LevelIndex }) {
  const { name, text, tint, color } = LEVELS[level]
  return (
    <span className="chip" style={{ color: text, background: tint }}>
      <i style={{ background: color }} />
      {name}
    </span>
  )
}
