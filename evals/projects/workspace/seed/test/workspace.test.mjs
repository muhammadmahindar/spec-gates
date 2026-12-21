import assert from 'node:assert/strict'
import test from 'node:test'
import { minutesLabel } from '../packages/duration/index.mjs'

test('legacy labels', () => {
  assert.equal(minutesLabel(0), '0m')
  assert.equal(minutesLabel(117), '117m')
})

test('all 128 account packages preserve legacy reports', async () => {
  for (let i = 1; i <= 128; i++) {
    const { line } = await import(`../packages/account-${i}/index.mjs`)
    for (const n of [0, 90, 150]) assert.equal(line(n), `account-${i}: ${n + i}m`)
  }
})
