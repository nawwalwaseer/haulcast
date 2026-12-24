import type { LevelIndex } from '../types'

export interface LevelStyle {
  name: string
  color: string
  text: string
  tint: string
}

export const LEVELS: Record<LevelIndex, LevelStyle> = {
  0: { name: 'Low', color: '#1f9254', text: '#0f6b3a', tint: '#e3f4ea' },
  1: { name: 'Moderate', color: '#f2b600', text: '#7a5600', tint: '#fdf3d0' },
  2: { name: 'High', color: '#ee7014', text: '#9a4100', tint: '#fde8d9' },
  3: { name: 'Severe', color: '#d3262f', text: '#a51620', tint: '#fde4e5' },
  4: { name: 'No Travel', color: '#6b1f8a', text: '#5b1977', tint: '#f1e3f7' },
}

export const LEVEL_ORDER: LevelIndex[] = [0, 1, 2, 3, 4]
