export type Event = Readonly<{ key: string; revision: number; message: string }>

export function isDraft(event: Event): boolean {
  return event.revision < 0
}
