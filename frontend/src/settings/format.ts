import type { ServerSettings, SettingItem } from '../api/types.ts'

type SettingSection = ServerSettings['sections'][number]

const MINUTE = 60
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

const UNITS = [
  { seconds: DAY, name: 'day' },
  { seconds: HOUR, name: 'hour' },
  { seconds: MINUTE, name: 'minute' },
] as const

/** Whole days, hours or minutes, e.g. "1 hour" for 3600; undefined when it is not that round. */
export function roundDuration(seconds: number): string | undefined {
  if (seconds < MINUTE) return undefined
  const unit = UNITS.find((item) => seconds % item.seconds === 0)
  if (unit === undefined) return undefined
  const count = seconds / unit.seconds
  return `${String(count)} ${unit.name}${count === 1 ? '' : 's'}`
}

export interface SettingValue {
  text: string
  /** The same value, easier to read. */
  note?: string | undefined
  /** `quiet` for what is off or left out, `problem` for what should be changed. */
  tone: 'plain' | 'quiet' | 'problem'
}

/** Not set, for this one, means signing with the default that is in the public source code. */
const SIGNING_SECRET = 'JWT_SECRET_KEY'

export function describeValue(item: SettingItem): SettingValue {
  const { name, value } = item
  if (item.secret) {
    if (value === true) return { text: 'Set', tone: 'plain' }
    if (name === SIGNING_SECRET) {
      return {
        text: 'Not set',
        note: 'Using the development default. Anyone who knows it can sign in as any user.',
        tone: 'problem',
      }
    }
    return { text: 'Not set', tone: 'quiet' }
  }
  if (value === null || value === '') return { text: 'Not set', tone: 'quiet' }
  if (typeof value === 'boolean') {
    return value ? { text: 'On', tone: 'plain' } : { text: 'Off', tone: 'quiet' }
  }
  if (Array.isArray(value)) {
    return value.length === 0
      ? { text: 'None', tone: 'quiet' }
      : { text: value.join(', '), tone: 'plain' }
  }
  const note =
    typeof value === 'number' && name.endsWith('_SECONDS') ? roundDuration(value) : undefined
  return { text: String(value), note, tone: 'plain' }
}

/** The settings with every word of the search in their name, label or section. */
export function searchSettings(sections: SettingSection[], search: string): SettingSection[] {
  const words = search.toLowerCase().split(/\s+/).filter(Boolean)
  return sections
    .map((section) => ({
      ...section,
      items: section.items.filter((item) => {
        const text = `${section.title} ${item.label} ${item.name}`.toLowerCase()
        return words.every((word) => text.includes(word))
      }),
    }))
    .filter((section) => section.items.length > 0)
}

export function countSettings(sections: SettingSection[]): number {
  return sections.reduce((total, section) => total + section.items.length, 0)
}
