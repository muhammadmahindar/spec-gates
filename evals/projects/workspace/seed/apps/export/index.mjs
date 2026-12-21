import { session } from '../../packages/session/index.mjs'

export const lines = rows => rows.map(row => session(row.name, row.seconds)).join('\n')
