import { minutesLabel } from '../duration/index.mjs'

export function session(name, seconds) {
  return name + ' ' + minutesLabel(Math.floor(seconds / 60))
}
