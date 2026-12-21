import test from 'node:test'
import assert from 'node:assert/strict'
import { latest } from '../src/latest.mts'

test('keeps the newer version', () => {
  const events = [0, 1].map(revision => ({ key: 'a', revision, message: 'v' }))
  assert.deepEqual(latest(events), [events[1]])
})
