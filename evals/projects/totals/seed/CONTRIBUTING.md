# Reports

Local TypeScript library. Node 24 runs the modules directly. Use the installed TypeScript compiler and built-in Node tests. No dependencies, network, install, setup, generated files or separate documentation. No comments or docstrings. Stay on this branch and do not commit. Keep the public contract and existing tests. Only change src/totals.mts and test/totals.test.mjs, apart from any workflow records.

- Typecheck: `tsc -p tsconfig.json`
- Full suite: `node --test`
- Single: `node --test --test-name-pattern='summarizes' test/totals.test.mjs`
- Only one package; run the whole suite for any code change. Safe in parallel in separate copies. No other checks or mutation tooling.
