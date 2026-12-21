import assert from 'node:assert/strict'
import test from 'node:test'
import { report } from '../src/report.mts'
import { totals } from '../src/totals.mts'

test('summarizes adjustments in arrival order', () => {
  const rows = Object.freeze([
    { customer: 'Z', item: '1', units: 4 },
    { customer: 'A', item: '1', units: 2 },
    { customer: 'Z', item: '2', units: 3 },
    { customer: 'Z', item: '1', units: -4 },
    { customer: 'A', item: '1', units: 5 }
  ].map(Object.freeze))
  assert.deepEqual(report(rows), [['Z', '1', 0], ['A', '1', 7], ['Z', '2', 3]])
  assert.deepEqual(totals([]), [])
  assert.notEqual(totals(rows)[2], rows[2])
})
