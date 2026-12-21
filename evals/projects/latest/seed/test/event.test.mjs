import test from 'node:test'
import assert from 'node:assert/strict'
import { isDraft } from '../src/event.mts'

test('only negative revisions are drafts', () => {
  for (const revision of [-10, -1, 0, 1, 10]) {
    assert.equal(isDraft({ key: 'id', message: 'data', revision }), revision < 0)
  }
})
