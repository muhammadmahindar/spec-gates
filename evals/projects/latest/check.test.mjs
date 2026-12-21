import assert from 'node:assert/strict'
import test from 'node:test'
import { latest } from '../src/latest.mts'

function check(pairs, indices) {
  const events = Object.freeze(pairs.map(([key, revision], i) => Object.freeze({ key, revision, message: String(i) })))
  const result = latest(events)
  assert.ok(Array.isArray(result))
  assert.notEqual(result, events)
  assert.equal(result.length, indices.length)
  indices.forEach((index, i) => assert.equal(result[i], events[index]))
}

test('empty', () => {
  check([], [])
})

test('ties', () => {
  check([['a', -20]], [0])
  check([['k', -1], ['k', 1], ['k', 1], ['k', 0]], [1])
})

test('order', () => {
  check([['b', -9], ['a', 5], ['b', -2], ['c', 0], ['a', 1]], [2, 1, 3])
})

test('exact', () => {
  check([['', 1], ['é', 0], ['e\u0301', 9], ['__proto__', 5], ['a', 1], ['A', 2], ['', 3]], [6, 1, 2, 3, 4, 5])
})
