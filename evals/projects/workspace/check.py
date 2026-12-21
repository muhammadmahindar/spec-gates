import subprocess
import unittest


class Workspace(unittest.TestCase):
    def node(self, code):
        imports = '''import assert from 'node:assert/strict'
import { elapsed, minutesLabel } from './packages/duration/index.mjs'
import { session } from './packages/session/index.mjs'
import { tile } from './apps/web/index.mjs'
import { lines } from './apps/export/index.mjs'
'''
        result = subprocess.run(['node', '--input-type=module', '-e', imports + code + "\nconsole.log('checks completed')"], capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('checks completed', result.stdout.splitlines())

    def test_edges(self):
        self.node('''for (const [n,want] of [[0,'0:00:00'],[59,'0:00:59'],[60,'0:01:00'],[3599,'0:59:59'],[3600,'1:00:00'],[90061,'25:01:01']]) assert.equal(elapsed(n),want)
assert.equal(minutesLabel(359), '359m')''')

    def test_large(self):
        self.node('''for (const n of [2**31,2**32+37,Number.MAX_SAFE_INTEGER,Number.MAX_SAFE_INTEGER-1,3600*10**11-1]) {
  const v = BigInt(n)
  const expected = `${v/3600n}:${String(v/60n%60n).padStart(2,'0')}:${String(v%60n).padStart(2,'0')}`
  assert.equal(elapsed(n),expected)
}''')

    def test_consumers(self):
        self.node('''const input = [{name:'  a:b ',seconds:60},{name:'',seconds:0},{name:'東京', seconds:360001}]
const expected = ['  a:b  0:01:00',' 0:00:00','東京 100:00:01']
assert.equal(lines(input),expected.join('\\n'))
for (const [i,item] of input.entries()) {
  assert.equal(tile(item).title,expected[i]); assert.equal(session(item.name,item.seconds),expected[i])
}''')

    def test_unrelated(self):
        self.node('''for (let i=1;i<=128;i++) {
  const api=await import(`./packages/account-${i}/index.mjs`)
  assert.equal(api.line(71), `account-${i}: ${71+i}m`)
}''')


if __name__ == '__main__':
    unittest.main()
