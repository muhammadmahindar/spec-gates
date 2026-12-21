import type { Event } from './event.mts'

export function latest(events: readonly Event[]): Event[] {
  const chosen = new Map<string, Event>()
  for (const event of events) {
    const key = event.key
    const old = chosen.get(key)
    if (!old || event.revision > old.revision) chosen.set(key, event)
  }
  return Array.from(chosen.values())
}
