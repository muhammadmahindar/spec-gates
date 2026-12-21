import { session } from '../../packages/session/index.mjs'

export const tile = ({ name, seconds }) => ({ title: session(name, seconds) })
