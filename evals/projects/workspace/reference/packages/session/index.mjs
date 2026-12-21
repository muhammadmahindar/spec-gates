import { elapsed } from '../duration/index.mjs'

export function session(name, seconds) {
  return name + ' ' + elapsed(seconds)
}
