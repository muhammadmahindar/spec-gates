import assert from 'node:assert/strict'
import test from 'node:test'
import { totals } from '../src/totals.mts'
import { report } from '../src/report.mts'

const rows = tuples => tuples.map(([customer, item, units]) => ({ customer, item, units }))

test('separate', () => {
  const data = [['a:b', 'c', 4], ['a', 'b:c', 5], ['a:b', 'c', -4]]
  assert.deepEqual(report(rows(data)), [['a:b', 'c', 0], ['a', 'b:c', 5]])
})

test('order', () => {
  assert.deepEqual(report(rows([['z', 'i', -3], ['l', 'i', 2], ['z', 'j', 0], ['z', 'i', 7]])), [['z', 'i', 4], ['l', 'i', 2], ['z', 'j', 0]])
  assert.deepEqual(report([]), [])
})

test('ownership', () => {
  const input = Object.freeze(rows([['', ':', 2], [':', '', -1], ['', ':', 1]]).map(Object.freeze))
  const out = totals(input)
  assert.deepEqual(out, rows([['', ':', 3], [':', '', -1]]))
  assert.notEqual(out[1], input[1])
  assert.notEqual(out, totals(input))
})

test('allPairs', () => {
  const names = ['', ':', 'x:y', 'x', 'y:z', 'z', 'x|y', 'y|z', 'x\0y', 'y\0z', '\n', '"', 'é', 'e\u0301', '汉字', '__proto__']
  const pairs = names.flatMap(a => names.map(b => [a, b]))
  const values = pairs.map(([a, b], i) => [a, b, i])
  const second = pairs.map(([a, b], i) => [a, b, -i]).reverse()
  assert.deepEqual(report(rows(values.concat(second))), pairs.map(([a, b]) => [a, b, 0]))
})
